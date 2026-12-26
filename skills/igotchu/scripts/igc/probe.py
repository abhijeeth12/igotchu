"""Part B runtime probes. Safe by construction:
- only GET/HEAD requests, no credentials, no request bodies
- strict scheme, userinfo, IP/DNS-rebinding, and loopback/allowlist validation
- per-hop redirect guard (never blindly follows redirects across hosts/schemes)
- bounded number of requests, sequential, with a small delay
Results are recorded as `runtime` evidence in a ledger when one is given.
"""
from __future__ import annotations

import http.client
import importlib.util
import ipaddress
import json
import os
import re
import select
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse, urlunparse

from .util import evidence, now_iso, read_json, write_json

LOOPBACK = {"localhost", "127.0.0.1", "::1"}
MAX_REDIRECT_HOPS = 5
MAX_BODY_BYTES = 1024 * 1024  # 1 MiB safety cap per fetched response
WANTED_HEADERS = {
    "content-security-policy": "Content-Security-Policy",
    "x-content-type-options": "X-Content-Type-Options",
    "referrer-policy": "Referrer-Policy",
}


class ProbeRefused(ValueError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        # Never invoke urllib's eager Location urlparse() inside redirect handlers;
        # raw Location values are validated per hop inside _fetch_trace().
        return None

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(self, *a, **k):
        return None


_NAT64_NET = ipaddress.IPv6Network("64:ff9b::/96")
_NAT64_LOCAL_NET = ipaddress.IPv6Network("64:ff9b:1::/48")
_NON_GLOBAL_V4_NETS = (
    ipaddress.IPv4Network("0.0.0.0/8"),
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("100.64.0.0/10"),      # CGNAT (RFC 6598)
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("169.254.0.0/16"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.0.0.0/24"),
    ipaddress.IPv4Network("192.0.2.0/24"),
    ipaddress.IPv4Network("192.88.99.0/24"),     # 6to4 relay anycast
    ipaddress.IPv4Network("192.168.0.0/16"),
    ipaddress.IPv4Network("198.18.0.0/15"),
    ipaddress.IPv4Network("198.51.100.0/24"),
    ipaddress.IPv4Network("203.0.113.0/24"),
    ipaddress.IPv4Network("224.0.0.0/4"),
    ipaddress.IPv4Network("240.0.0.0/4"),
)
_NON_GLOBAL_V6_NETS = (
    ipaddress.IPv6Network("::/128"),
    ipaddress.IPv6Network("::1/128"),
    ipaddress.IPv6Network("100::/64"),
    ipaddress.IPv6Network("2001:db8::/32"),
    ipaddress.IPv6Network("fc00::/7"),
    ipaddress.IPv6Network("fe80::/10"),
    ipaddress.IPv6Network("ff00::/8"),
)


def _embedded_ipv4s(ip_obj: Any) -> List[Any]:
    out: List[Any] = []
    mapped = getattr(ip_obj, "ipv4_mapped", None)
    if mapped is not None:
        out.append(mapped)
    sixtofour = getattr(ip_obj, "sixtofour", None)
    if sixtofour is not None:
        out.append(sixtofour)
    teredo = getattr(ip_obj, "teredo", None)
    if teredo is not None:
        out.extend(teredo)
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj in _NAT64_NET or ip_obj in _NAT64_LOCAL_NET:
            out.append(ipaddress.IPv4Address(int(ip_obj) & 0xFFFFFFFF))
        # ISATAP embedded IPv4 (interface ID 0000:5efe:w.x.y.z or 0200:5efe:w.x.y.z)
        if ((int(ip_obj) >> 32) & 0xFDFF_FFFF) == 0x0000_5EFE:
            out.append(ipaddress.IPv4Address(int(ip_obj) & 0xFFFFFFFF))
    return out


def _is_public_global_ip(ip_obj: Any) -> bool:
    """Return True only when ip_obj is globally routable across Python 3.9-3.13."""
    if ip_obj.is_loopback or ip_obj.is_private or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_unspecified or ip_obj.is_reserved:
        return False
    if not getattr(ip_obj, "is_global", False):
        return False
    if isinstance(ip_obj, ipaddress.IPv4Address):
        return not any(ip_obj in net for net in _NON_GLOBAL_V4_NETS)
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if any(ip_obj in net for net in _NON_GLOBAL_V6_NETS):
            return False
        if ip_obj in _NAT64_NET or ip_obj in _NAT64_LOCAL_NET:
            return False
    return True


def _check_resolved_ip(ip_obj: Any, host_raw: str, explicit_ip_allowed: bool, allow_loopback: bool = False) -> None:
    embedded = _embedded_ipv4s(ip_obj)
    for item in [ip_obj] + embedded:
        if item.is_link_local or item.is_multicast or item.is_unspecified:
            raise ProbeRefused(f"Refusing to probe restricted address '{ip_obj}' resolved from '{host_raw}'.")
        if item.is_loopback:
            # Embedded loopback inside NAT64/6to4/Teredo/mapped v6 must not bypass loopback restriction unless explicitly allowed.
            if item is not ip_obj and not explicit_ip_allowed:
                raise ProbeRefused(f"Refusing to probe embedded loopback address '{ip_obj}' resolved from '{host_raw}'.")
            if not allow_loopback and not explicit_ip_allowed:
                raise ProbeRefused(f"Refusing to probe loopback address '{ip_obj}' resolved from '{host_raw}'.")
            continue
        if not _is_public_global_ip(item):
            if not explicit_ip_allowed:
                raise ProbeRefused(f"Refusing to probe non-global/internal address '{ip_obj}' resolved from '{host_raw}'.")


def _guard(target_url: str, allow_hosts: Optional[List[str]] = None, allow_loopback: bool = True) -> List[Tuple[int, int, int, Any]]:
    """Validate probe URL against SSRF rules and return pinned (family, socktype, proto, sockaddr) tuples."""
    if not target_url or not isinstance(target_url, str) or any(ord(c) < 32 or c in "\r\n\t " for c in target_url):
        raise ProbeRefused("Refusing malformed or whitespace-containing probe URL.")
    try:
        parsed = urlparse(target_url)
    except ValueError as exc:
        raise ProbeRefused(f"Malformed URL: {exc}") from exc

    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise ProbeRefused(f"Refusing unsupported URL scheme '{scheme or 'none'}'. Only http/https are permitted.")
    if parsed.username or parsed.password:
        raise ProbeRefused("Refusing URL with embedded userinfo/credentials.")

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ProbeRefused("Refusing URL without a hostname.")
    try:
        port = parsed.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise ProbeRefused(f"Invalid port in probe URL: {exc}") from exc

    allowed = {h.strip().lower().rstrip(".") for h in (allow_hosts or []) if h and isinstance(h, str)}

    # Reject integer/octal/hex obfuscated IPv4 literals (e.g. 2852039166, 0177.0.0.1, 0x7f.0.0.1)
    try:
        ip_lit = ipaddress.ip_address(host)
    except ValueError:
        ip_lit = None
    if ip_lit is None and re.match(r"^(?:0x[0-9a-f]+|0[0-7]+|\d+)(?:\.(?:0x[0-9a-f]+|0[0-7]+|\d+))*$", host, re.I):
        raise ProbeRefused(f"Refusing obfuscated numeric IP host '{host}'.")

    if ip_lit is not None:
        canon = str(ip_lit)
        explicit = canon in allowed or host in allowed
        if ip_lit.is_loopback and not allow_loopback and not explicit:
            raise ProbeRefused(f"Refusing redirect or sub-request to loopback host '{host}' from a non-loopback probe.")
        if not (ip_lit.is_loopback and canon in ("127.0.0.1", "::1")):
            if not explicit:
                raise ProbeRefused(f"Refusing to probe non-loopback host '{host}'. Pass --allow-host {host} only for an environment you are authorized to test.")
        _check_resolved_ip(ip_lit, host, explicit_ip_allowed=explicit, allow_loopback=allow_loopback)
        if ip_lit.version == 6:
            return [(socket.AF_INET6, socket.SOCK_STREAM, 0, (canon, port, 0, 0))]
        return [(socket.AF_INET, socket.SOCK_STREAM, 0, (canon, port))]

    if host in LOOPBACK and not allow_loopback and host not in allowed:
        raise ProbeRefused(f"Refusing redirect or sub-request to loopback host '{host}' from a non-loopback probe.")
    if host not in LOOPBACK and host not in allowed:
        raise ProbeRefused(f"Refusing to probe non-loopback host '{host}'. Pass --allow-host {host} only for an environment you are authorized to test.")

    # Resolve once in _guard so the actual socket connects directly to validated IPs without re-resolving DNS
    pinned_addrs: List[Tuple[int, int, int, Any]] = []
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        for fam, socktype, proto, _, sockaddr in infos:
            ip_str = sockaddr[0].split("%", 1)[0]
            ip_obj = ipaddress.ip_address(ip_str)
            mapped = getattr(ip_obj, "ipv4_mapped", None)
            if host in LOOPBACK:
                if not (ip_obj.is_loopback or (mapped and mapped.is_loopback)):
                    raise ProbeRefused(f"Refusing loopback hostname '{host}' resolving to non-loopback address '{ip_obj}'.")
            else:
                _check_resolved_ip(ip_obj, host, explicit_ip_allowed=False, allow_loopback=False)
            pinned_addrs.append((fam, socktype or socket.SOCK_STREAM, proto, sockaddr))
    except OSError:
        return []
    return pinned_addrs


def _connect_pinned(
    pinned_addrs: List[Tuple[int, int, int, Any]],
    timeout: float = 5.0,
    source_address=None,
) -> socket.socket:
    """Open a TCP socket directly to a validated IP address without performing DNS resolution."""
    if not pinned_addrs:
        raise OSError("Refusing connection without validated IP address")
    last_err: Optional[OSError] = None
    for fam, socktype, proto, sockaddr in pinned_addrs:
        sock: Optional[socket.socket] = None
        try:
            sock = socket.socket(fam, socktype or socket.SOCK_STREAM, proto)
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT and timeout is not None:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sockaddr)
            return sock
        except OSError as exc:
            last_err = exc
            if sock is not None:
                try:
                    sock.close()
                except OSError:  # intentional: best-effort socket close on connect error
                    pass
    raise last_err or OSError("Failed to connect to validated IP address")


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, pinned_addrs: List[Tuple[int, int, int, Any]]) -> None:
        super().__init__()
        self._pinned_addrs = pinned_addrs

    def http_open(self, req):
        addrs = self._pinned_addrs

        class _Conn(http.client.HTTPConnection):
            def __init__(self, host, port=None, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, blocksize=8192, **kwargs):
                super().__init__(host, port=port, timeout=timeout, source_address=source_address, blocksize=blocksize, **kwargs)
                self._create_connection = lambda _hp, to=self.timeout, sa=self.source_address: _connect_pinned(addrs, to, sa)

        return self.do_open(_Conn, req)


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, pinned_addrs: List[Tuple[int, int, int, Any]]) -> None:
        super().__init__()
        self._pinned_addrs = pinned_addrs

    def https_open(self, req):
        addrs = self._pinned_addrs

        class _Conn(http.client.HTTPSConnection):
            def __init__(self, host, port=None, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, blocksize=8192, **kwargs):
                super().__init__(host, port=port, timeout=timeout, source_address=source_address, blocksize=blocksize, **kwargs)
                self._create_connection = lambda _hp, to=self.timeout, sa=self.source_address: _connect_pinned(addrs, to, sa)

        return self.do_open(_Conn, req, context=self._context)


def _get(
    url: str,
    timeout: float = 5.0,
    headers_extra: Optional[Dict[str, str]] = None,
    read_body: bool = False,
    pinned_addrs: Optional[List[Tuple[int, int, int, Any]]] = None,
):
    addrs = _guard(url) if pinned_addrs is None else pinned_addrs
    hdrs = {"User-Agent": "igotchu-probe/0.2"}
    if headers_extra:
        hdrs.update(headers_extra)
    req = urllib.request.Request(url, method="GET", headers=hdrs)
    # Explicitly disable ProxyHandler so HTTP_PROXY/HTTPS_PROXY cannot rewrite request lines
    # or issue plaintext CONNECT tunnels over validated pinned-IP origin sockets.
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirect,
        _PinnedHTTPHandler(addrs),
        _PinnedHTTPSHandler(addrs),
    )
    try:
        with opener.open(req, timeout=timeout) as r:
            body = r.read(MAX_BODY_BYTES).decode("utf-8", errors="replace") if read_body else ""
            resp_hdrs = {k.lower(): v for k, v in r.headers.items()}
            return r.status, resp_hdrs, body
    except urllib.error.HTTPError as e:
        body = e.read(MAX_BODY_BYTES).decode("utf-8", errors="replace") if read_body and e.fp else ""
        resp_hdrs = {k.lower(): v for k, v in (e.headers or {}).items()}
        return e.code, resp_hdrs, body


def _fetch_trace(
    start_url: str,
    allow_hosts: Optional[List[str]] = None,
    max_hops: int = MAX_REDIRECT_HOPS,
    timeout: float = 5.0,
    initial_pinned: Optional[List[Tuple[int, int, int, Any]]] = None,
    same_origin_only: bool = False,
    allow_cross_port_loopback: bool = False,
) -> Dict[str, Any]:
    """Perform safe sequential GET with per-hop SSRF validation, IP pinning, and bounded redirect hops."""
    cur = start_url
    start_host = (urlparse(start_url).hostname or "").strip().lower().rstrip(".")
    start_hp = _BrowserEgressProxy._host_port(start_url)
    trace_allow_loopback = start_host in LOOPBACK
    pinned = _guard(cur, allow_hosts, allow_loopback=trace_allow_loopback or (start_host in LOOPBACK)) if initial_pinned is None else initial_pinned
    hops: List[Dict[str, Any]] = []
    visited: Set[str] = {cur}
    for _ in range(max_hops + 1):
        status, hdrs, body = _get(cur, timeout=timeout, read_body=True, pinned_addrs=pinned)
        loc = hdrs.get("location")
        if status in (301, 302, 303, 307, 308) and loc:
            raw_loc = loc.strip()
            if not raw_loc or any(ord(ch) < 32 or ch in "\r\n\t " for ch in raw_loc):
                raise ProbeRefused(f"Malformed or whitespace-containing redirect Location from '{cur}': {raw_loc!r}")
            try:
                nxt = urljoin(cur, raw_loc)
            except ValueError as exc:
                raise ProbeRefused(f"Malformed redirect Location URL '{raw_loc}' from '{cur}': {exc}") from exc
            if same_origin_only and not _browser_request_allowed(nxt, start_url):
                raise ProbeRefused(f"Refusing off-origin redirect to '{nxt}' from '{cur}'.")
            nxt_host = (urlparse(nxt).hostname or "").strip().lower().rstrip(".")
            if (trace_allow_loopback or nxt_host in LOOPBACK) and not allow_cross_port_loopback:
                nxt_hp = _BrowserEgressProxy._host_port(nxt)
                if not start_hp or not nxt_hp or nxt_hp != start_hp:
                    raise ProbeRefused(f"Refusing cross-port or cross-host loopback redirect to '{nxt}' from '{cur}'.")
            # CRITICAL: Always validate redirect destination BEFORE checking limits or following
            nxt_pinned = _guard(nxt, allow_hosts, allow_loopback=trace_allow_loopback)
            hops.append({"url": cur, "status": status, "location": nxt})
            if nxt in visited:
                return {"url": start_url, "final_url": cur, "final_pinned": pinned, "status": status, "headers": hdrs, "body": body, "hops": hops, "loop": True, "too_many_redirects": False}
            if len(hops) >= max_hops:
                return {"url": start_url, "final_url": nxt, "final_pinned": nxt_pinned, "status": status, "headers": hdrs, "body": body, "hops": hops, "loop": False, "too_many_redirects": True}
            visited.add(nxt)
            cur = nxt
            pinned = nxt_pinned
            continue
        return {"url": start_url, "final_url": cur, "final_pinned": pinned, "status": status, "headers": hdrs, "body": body, "hops": hops, "loop": False, "too_many_redirects": False}
    return {"url": start_url, "final_url": cur, "final_pinned": pinned, "status": 0, "headers": {}, "body": "", "hops": hops, "loop": False, "too_many_redirects": True}


class _RuntimeSeoParser(HTMLParser):
    """Extract live initial-HTML SEO metadata cleanly without third-party dependencies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.in_h1 = False
        self.in_ld = False
        self.title_parts: List[str] = []
        self.h1_parts: List[str] = []
        self.h1_texts: List[str] = []
        self.meta_description: Optional[str] = None
        self.meta_robots: List[str] = []
        self.canonicals: List[str] = []
        self.hreflangs: List[Dict[str, str]] = []
        self.json_ld_blocks: List[str] = []
        self.link_count = 0
        self._ld_buf: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self.in_title = True
        elif t == "h1":
            self.in_h1 = True
            self.h1_parts = []
        elif t == "a" and amap.get("href"):
            self.link_count += 1
        elif t == "meta":
            name = amap.get("name", "").lower()
            content = amap.get("content", "").strip()
            if name == "description" and content and self.meta_description is None:
                self.meta_description = content
            elif name == "robots" and content:
                self.meta_robots.append(content.lower())
        elif t == "link":
            rel = {x.lower() for x in amap.get("rel", "").split()}
            href = amap.get("href", "").strip()
            if "canonical" in rel and href:
                self.canonicals.append(href)
            if "alternate" in rel and "hreflang" in amap:
                self.hreflangs.append({"hreflang": amap["hreflang"], "href": href})
        elif t == "script" and amap.get("type", "").lower() == "application/ld+json":
            self.in_ld = True
            self._ld_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
        elif t == "h1" and self.in_h1:
            self.in_h1 = False
            txt = " ".join("".join(self.h1_parts).split())
            if txt:
                self.h1_texts.append(txt)
        elif t == "script" and self.in_ld:
            self.in_ld = False
            blob = "".join(self._ld_buf).strip()
            if blob:
                self.json_ld_blocks.append(blob)

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_h1:
            self.h1_parts.append(data)
        if self.in_ld:
            self._ld_buf.append(data)


def _same_origin(base_url: str, target_url: str) -> bool:
    pb = urlparse(base_url)
    pt = urlparse(target_url)
    if (pb.scheme or "").lower() != (pt.scheme or "").lower():
        return False
    hb = (pb.hostname or "").lower().rstrip(".")
    ht = (pt.hostname or "").lower().rstrip(".")
    def _norm_port(p):
        if p.port:
            return p.port
        return 443 if (p.scheme or "").lower() == "https" else 80
    return hb == ht and _norm_port(pb) == _norm_port(pt)


def _parse_robots_response(status: int, hdrs: Dict[str, str], body: str) -> Dict[str, Any]:
    size_bytes = len(body.encode("utf-8", errors="replace"))
    if status != 200:
        return {
            "status": status,
            "present": False,
            "missing": status in (404, 410),
            "inaccessible": status in (401, 403) or status >= 500,
            "server_error": status >= 500,
            "size_bytes": size_bytes,
            "disallow_all": False,
            "sitemaps": [],
            "ai_directives": [],
        }
    lines = body.lstrip("\ufeff").splitlines()
    cur_agents: List[str] = []
    in_rules = False
    disallow_all = False
    sitemaps: List[str] = []
    ai_bots: List[str] = []
    star_disallow = False
    star_allow = False

    def _flush():
        nonlocal disallow_all
        if "*" in cur_agents and star_disallow and not star_allow:
            disallow_all = True

    for raw in lines:
        ln = raw.lstrip("\ufeff").split("#", 1)[0].strip()
        if not ln:
            _flush()
            cur_agents, in_rules, star_disallow, star_allow = [], False, False, False
            continue
        m_sm = re.match(r"^sitemap\s*:\s*(\S+)", ln, re.I)
        if m_sm:
            sitemaps.append(m_sm.group(1))
            continue
        m_ua = re.match(r"^user-agent\s*:\s*(.+)$", ln, re.I)
        if m_ua:
            if in_rules:
                _flush()
                cur_agents, in_rules, star_disallow, star_allow = [], False, False, False
            ua = m_ua.group(1).strip()
            cur_agents.append(ua)
            if ua in ("GPTBot", "ClaudeBot", "Google-Extended", "CCBot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Claude-SearchBot") and ua not in ai_bots:
                ai_bots.append(ua)
            continue
        in_rules = True
        if re.match(r"^disallow\s*:\s*/\s*$", ln, re.I):
            star_disallow = True
        elif re.match(r"^allow\s*:\s*/\s*$", ln, re.I):
            star_allow = True
    _flush()
    return {
        "status": status,
        "present": True,
        "missing": False,
        "inaccessible": False,
        "server_error": False,
        "size_bytes": size_bytes,
        "oversized": size_bytes > 500 * 1024,
        "disallow_all": disallow_all,
        "sitemaps": sitemaps,
        "ai_directives": ai_bots,
    }


def _probe_sitemap(base_url: str, candidates: List[str], allow_hosts: Optional[List[str]], sample_limit: int = 5) -> Dict[str, Any]:
    tried = []
    refused_urls: List[str] = []
    skipped_external_sitemaps: List[str] = []
    redirect_loops: List[str] = []
    too_many_redirects: List[str] = []
    server_errors: List[str] = []
    connection_errors: List[str] = []
    chosen_trace = None
    base_is_loopback = (urlparse(base_url).hostname or "").strip().lower().rstrip(".") in LOOPBACK
    allowed_set = {h.strip().lower().rstrip(".") for h in (allow_hosts or []) if h and isinstance(h, str)}

    for sm_url in candidates:
        full_sm = urljoin(base_url, sm_url)
        sm_parsed = urlparse(full_sm)
        sm_host = (sm_parsed.hostname or "").strip().lower().rstrip(".")
        if not _same_origin(base_url, full_sm) and sm_host not in allowed_set:
            # When probing a localhost dev origin, a production Sitemap: https://prod.example/sitemap.xml in robots.txt is expected and skipped safely.
            if base_is_loopback and (sm_parsed.scheme or "").lower() in ("http", "https") and sm_host and not _is_dangerous_host_literal(sm_host):
                skipped_external_sitemaps.append(f"{full_sm} (external production sitemap skipped on localhost probe)")
            else:
                try:
                    _guard(full_sm, allow_hosts, allow_loopback=base_is_loopback)
                    skipped_external_sitemaps.append(f"{full_sm} (cross-origin sitemap URL skipped)")
                except ProbeRefused as exc:
                    refused_urls.append(f"{full_sm} ({exc})")
            continue
        try:
            sm_pinned = _guard(full_sm, allow_hosts, allow_loopback=base_is_loopback)
        except ProbeRefused as exc:
            refused_urls.append(f"{full_sm} ({exc})")
            continue
        try:
            tr = _fetch_trace(full_sm, allow_hosts=allow_hosts, initial_pinned=sm_pinned)
            tried.append((full_sm, tr["status"]))
            if tr.get("loop"):
                redirect_loops.append(full_sm)
                continue
            if tr.get("too_many_redirects"):
                too_many_redirects.append(full_sm)
                continue
            if tr["status"] >= 500:
                server_errors.append(f"{full_sm} (HTTP {tr['status']})")
                continue
            if tr["status"] == 200 and tr["body"].strip():
                chosen_trace = tr
                break
        except ProbeRefused as exc:
            refused_urls.append(f"{full_sm} ({exc})")
            continue
        except (OSError, http.client.HTTPException) as exc:
            connection_errors.append(f"{full_sm} ({type(exc).__name__})")
            continue

    if not chosen_trace:
        return {
            "url": candidates[0] if candidates else urljoin(base_url, "/sitemap.xml"),
            "present": False,
            "xml_valid": False,
            "url_count": 0,
            "empty": True,
            "lastmod_count": 0,
            "sampled": [],
            "refused_urls": refused_urls,
            "skipped_external_sitemaps": skipped_external_sitemaps,
            "redirect_loops": redirect_loops,
            "too_many_redirects": too_many_redirects,
            "server_errors": server_errors,
            "connection_errors": connection_errors,
        }

    try:
        root = ET.fromstring(chosen_trace["body"].lstrip("\ufeff"))
    except ET.ParseError as exc:
        return {
            "url": chosen_trace["final_url"],
            "present": True,
            "xml_valid": False,
            "error": str(exc),
            "url_count": 0,
            "empty": True,
            "lastmod_count": 0,
            "sampled": [],
            "refused_urls": refused_urls,
            "skipped_external_sitemaps": skipped_external_sitemaps,
            "redirect_loops": redirect_loops,
            "too_many_redirects": too_many_redirects,
            "server_errors": server_errors,
            "connection_errors": connection_errors,
        }

    tag_l = root.tag.split("}")[-1].lower()
    locs: List[str] = []
    lastmod_count = 0
    for el in root.iter():
        el_name = el.tag.split("}")[-1].lower()
        if el_name == "loc" and el.text:
            locs.append(el.text.strip())
        elif el_name == "lastmod" and el.text and el.text.strip():
            lastmod_count += 1

    sampled: List[Dict[str, Any]] = []
    host_mismatches: List[str] = []
    for raw_loc in locs:
        try:
            loc_pinned = _guard(raw_loc, allow_hosts, allow_loopback=base_is_loopback)
        except ProbeRefused as exc:
            refused_urls.append(f"{raw_loc} ({exc})")
            continue
        if not _same_origin(base_url, raw_loc):
            host_mismatches.append(raw_loc)
            refused_urls.append(f"{raw_loc} (cross-origin URL never fetched)")
            continue
        if len(sampled) < sample_limit:
            try:
                ltr = _fetch_trace(raw_loc, allow_hosts=allow_hosts, initial_pinned=loc_pinned)
                sampled.append({
                    "url": raw_loc,
                    "status": ltr["status"],
                    "final_url": ltr["final_url"],
                    "redirect_hops": len(ltr["hops"]),
                })
            except ProbeRefused as exc:
                refused_urls.append(f"{raw_loc} -> {exc}")
            except (OSError, http.client.HTTPException) as exc:
                sampled.append({"url": raw_loc, "status": None, "error": type(exc).__name__})
            time.sleep(0.05)

    return {
        "url": chosen_trace["final_url"],
        "present": True,
        "xml_valid": tag_l in ("urlset", "sitemapindex"),
        "is_sitemap_index": tag_l == "sitemapindex",
        "url_count": len(locs),
        "empty": len(locs) == 0,
        "lastmod_count": lastmod_count,
        "host_mismatches": host_mismatches,
        "sampled": sampled,
        "refused_urls": refused_urls,
        "skipped_external_sitemaps": skipped_external_sitemaps,
        "redirect_loops": redirect_loops,
        "too_many_redirects": too_many_redirects,
        "server_errors": server_errors,
        "connection_errors": connection_errors,
    }


def _is_dangerous_host_literal(host: str) -> bool:
    """Detect IP/obfuscated/loopback/non-global literals cleanly without triggering DNS lookups."""
    if host in LOOPBACK:
        return True
    try:
        ip_lit = ipaddress.ip_address(host)
        return any(
            x.is_loopback or not _is_public_global_ip(x)
            for x in [ip_lit] + _embedded_ipv4s(ip_lit)
        )
    except ValueError:
        return bool(re.match(r"^(?:0x[0-9a-f]+|0[0-7]+|\d+)(?:\.(?:0x[0-9a-f]+|0[0-7]+|\d+))*$", host, re.I))


def _parse_link_canonical(link_hdr: str) -> List[str]:
    if not link_hdr:
        return []
    out: List[str] = []
    for part in link_hdr.split(","):
        if "rel=" in part.lower() and "canonical" in part.lower():
            m = re.search(r"<([^>]+)>", part)
            if m:
                out.append(m.group(1).strip())
    return out


def probe_headers(base_url: str, paths: List[str], allow_hosts: Optional[List[str]] = None) -> Dict:
    base_pinned = _guard(base_url, allow_hosts or [])
    base_hp = _BrowserEgressProxy._host_port(base_url)
    results = []
    failed_paths: List[str] = []
    warnings: List[str] = []
    for p in paths[:10]:
        target = urljoin(base_url, p)
        t_hp = _BrowserEgressProxy._host_port(target)
        pinned = base_pinned if (base_hp and t_hp == base_hp and base_pinned) else _guard(target, allow_hosts or [])
        try:
            status, headers, _ = _get(target, pinned_addrs=pinned)
        except ProbeRefused:
            raise
        except (OSError, http.client.HTTPException) as exc:
            failed_paths.append(p)
            warnings.append(f"{p} HTTP probe failed ({type(exc).__name__})")
            results.append({"path": p, "status": None, "missing": [], "error": type(exc).__name__})
            continue
        missing = [v for k, v in WANTED_HEADERS.items() if k not in headers]
        if "x-frame-options" not in headers and "frame-ancestors" not in headers.get("content-security-policy", ""):
            missing.append("X-Frame-Options / CSP frame-ancestors")
        if base_url.startswith("https") and "strict-transport-security" not in headers:
            missing.append("Strict-Transport-Security")
        results.append({"path": p, "status": status, "missing": missing})
        time.sleep(0.1)
    reachable = [r for r in results if not r.get("error")]
    has_missing = any(r["missing"] for r in reachable)
    if has_missing:
        state = "ISSUE FOUND"
    elif failed_paths or not reachable:
        state = "UNVERIFIED"
    else:
        state = "PASS"
    return {
        "probe": "headers",
        "base_url": base_url,
        "at": now_iso(),
        "results": results,
        "failed_paths": failed_paths,
        "warnings": warnings,
        "state": state,
    }


def probe_auth(base_url: str, routes: List[Dict], allow_hosts: Optional[List[str]] = None, limit: int = 50) -> Dict:
    """Unauthenticated GET against routes believed to be protected. 2xx = exposed."""
    base_pinned = _guard(base_url, allow_hosts or [])
    base_hp = _BrowserEgressProxy._host_port(base_url)
    results = []
    candidates = [r for r in routes if r["method"] in ("GET", "ANY", "ALL") and not r.get("public_hint")
                  and not re.search(r"[:{<\[]", r["path"])][:limit]
    for r in candidates:
        target = urljoin(base_url, r["path"])
        t_hp = _BrowserEgressProxy._host_port(target)
        pinned = base_pinned if (base_hp and t_hp == base_hp and base_pinned) else _guard(target, allow_hosts or [])
        try:
            status, headers, _ = _get(target, pinned_addrs=pinned)
        except (OSError, http.client.HTTPException) as exc:
            results.append({"route": r["path"], "status": None, "verdict": "unreachable", "error": type(exc).__name__})
            continue
        loc = headers.get("location", "")
        if status in (401, 403) or (300 <= status < 400 and re.search(r"(?i)login|signin|auth", loc)):
            verdict = "protected"
        elif 200 <= status < 300:
            verdict = "EXPOSED"
        else:
            verdict = "inconclusive"
        results.append({"route": r["path"], "file": r.get("file"), "line": r.get("line"), "status": status, "verdict": verdict})
        time.sleep(0.05)
    exposed = [x for x in results if x["verdict"] == "EXPOSED"]
    conclusive = [x for x in results if x["verdict"] in ("protected", "EXPOSED")]
    state = "ISSUE FOUND" if exposed else ("PASS" if conclusive and len(conclusive) == len(results) else "UNVERIFIED")
    return {"probe": "auth", "base_url": base_url, "at": now_iso(), "tested": len(results), "results": results, "state": state,
            "note": "Only parameter-free GET routes are probed; routes with path params and mutating methods need tests."}


def probe_seo(base_url: str, paths: Optional[List[str]] = None, allow_hosts: Optional[List[str]] = None, limit: int = 10) -> Dict[str, Any]:
    """Stdlib live HTTP SEO probe: robots.txt, sitemap.xml, redirects, headers, initial HTML tags, and 404 canary."""
    base_pinned = _guard(base_url, allow_hosts or [])
    base_hp = _BrowserEgressProxy._host_port(base_url)
    req_paths = paths or ["/"]
    issues: List[str] = []
    warnings: List[str] = []
    failed_paths: List[str] = []

    # 1. robots.txt
    try:
        rob_trace = _fetch_trace(urljoin(base_url, "/robots.txt"), allow_hosts=allow_hosts, initial_pinned=base_pinned)
        robots = _parse_robots_response(rob_trace["status"], rob_trace["headers"], rob_trace["body"])
        robots["redirect_hops"] = rob_trace["hops"]
        robots["redirect_loop"] = bool(rob_trace.get("loop"))
        robots["too_many_redirects"] = bool(rob_trace.get("too_many_redirects"))
        if rob_trace.get("loop"):
            failed_paths.append("/robots.txt")
            issues.append("Redirect loop detected while fetching /robots.txt")
        elif rob_trace.get("too_many_redirects"):
            failed_paths.append("/robots.txt")
            issues.append(f"Redirect chain on /robots.txt exceeded max {MAX_REDIRECT_HOPS} hops")
        elif rob_trace["hops"]:
            warnings.append(f"/robots.txt redirected ({len(rob_trace['hops'])} hop(s) -> {rob_trace['final_url']})")
        if robots.get("server_error"):
            failed_paths.append("/robots.txt")
            warnings.append(f"/robots.txt returned HTTP {rob_trace['status']} server error (RFC 9309 treats 5xx on robots.txt as temporary crawl failure)")
        elif robots.get("inaccessible"):
            failed_paths.append("/robots.txt")
            warnings.append(f"/robots.txt returned HTTP {rob_trace['status']} (inaccessible)")
        elif robots.get("missing"):
            warnings.append(f"/robots.txt returned HTTP {rob_trace['status']} (missing)")
        if robots.get("disallow_all"):
            issues.append("Live /robots.txt blocks all crawlers (User-agent: * / Disallow: /)")
        if robots.get("oversized"):
            issues.append("Live /robots.txt exceeds 500 KiB limit")
    except (OSError, http.client.HTTPException) as exc:
        return {
            "probe": "seo",
            "base_url": base_url,
            "at": now_iso(),
            "state": "UNVERIFIED",
            "error": type(exc).__name__,
            "results": [{"path": "/robots.txt", "verdict": f"unreachable ({type(exc).__name__})"}],
            "note": "Target origin unreachable; SEO runtime probe stayed unverified.",
        }

    # 2. sitemap.xml (robots.txt declared + /sitemap.xml fallback)
    sm_candidates = list(robots.get("sitemaps") or [])
    default_sm = urljoin(base_url, "/sitemap.xml")
    if default_sm not in sm_candidates:
        sm_candidates.append("/sitemap.xml")
    sitemap = _probe_sitemap(base_url, sm_candidates, allow_hosts=allow_hosts, sample_limit=min(limit, 5))
    if sitemap.get("skipped_external_sitemaps"):
        warnings.extend(sitemap["skipped_external_sitemaps"])
    if sitemap.get("redirect_loops"):
        failed_paths.extend(sitemap["redirect_loops"])
        issues.append(f"Redirect loop detected while fetching sitemap ({', '.join(sitemap['redirect_loops'][:2])})")
    if sitemap.get("too_many_redirects"):
        failed_paths.extend(sitemap["too_many_redirects"])
        issues.append(f"Redirect chain on sitemap exceeded max {MAX_REDIRECT_HOPS} hops ({', '.join(sitemap['too_many_redirects'][:2])})")
    if sitemap.get("server_errors"):
        failed_paths.extend(sitemap["server_errors"])
        warnings.append(f"Sitemap request returned server error: {', '.join(sitemap['server_errors'][:2])}")
    if sitemap.get("connection_errors") and not sitemap["present"]:
        failed_paths.extend(sitemap["connection_errors"])
        warnings.append(f"Sitemap HTTP probe failed: {', '.join(sitemap['connection_errors'][:2])}")
    if sitemap["present"] and not sitemap["xml_valid"]:
        issues.append("Live sitemap XML failed XML parsing")
    elif sitemap["present"] and sitemap["empty"]:
        issues.append("Live sitemap XML contains zero URLs")
    if sitemap.get("refused_urls"):
        issues.append(f"Sitemap contains cross-origin or disallowed URL(s) refused by SSRF guard: {', '.join(sitemap['refused_urls'][:3])}")
    for sitem in sitemap.get("sampled", []):
        if sitem.get("error"):
            failed_paths.append(sitem["url"])
        elif sitem.get("status") and sitem["status"] >= 400:
            issues.append(f"Sitemap URL {sitem['url']} returned HTTP {sitem['status']}")

    # 3. Inspect target HTML paths (status, redirects, headers, initial HTML metadata)
    page_results: List[Dict[str, Any]] = []
    for p in req_paths[:limit]:
        target = urljoin(base_url, p)
        t_hp = _BrowserEgressProxy._host_port(target)
        p_pinned = base_pinned if (base_hp and t_hp == base_hp and base_pinned) else _guard(target, allow_hosts or [])
        try:
            tr = _fetch_trace(target, allow_hosts=allow_hosts, initial_pinned=p_pinned)
        except ProbeRefused:
            raise
        except (OSError, http.client.HTTPException) as exc:
            failed_paths.append(p)
            warnings.append(f"{p} HTTP probe failed ({type(exc).__name__})")
            page_results.append({
                "path": p,
                "status": None,
                "error": type(exc).__name__,
                "final_url": target,
                "redirect_hops": [],
                "headers": {},
                "html": {"title": "", "meta_description": None, "meta_robots": [], "canonicals": [], "hreflangs": [], "h1_count": 0, "h1": [], "json_ld_count": 0, "json_ld_errors": [], "link_count": 0},
            })
            continue

        hdrs = tr["headers"]
        x_robots = hdrs.get("x-robots-tag", "")
        link_canon = _parse_link_canonical(hdrs.get("link", ""))
        parser = _RuntimeSeoParser()
        if "html" in hdrs.get("content-type", "text/html").lower() or "<html" in tr["body"].lower():
            parser.feed(tr["body"])
        json_ld_errors: List[str] = []
        for raw_ld in parser.json_ld_blocks:
            try:
                json.loads(raw_ld)
            except ValueError as exc:
                json_ld_errors.append(str(exc))

        title = " ".join("".join(parser.title_parts).split())
        hops = tr["hops"]
        if tr.get("loop"):
            issues.append(f"{p} triggered a redirect loop")
        elif tr.get("too_many_redirects"):
            issues.append(f"{p} exceeded max {MAX_REDIRECT_HOPS} redirect hops")
        elif any(h["status"] in (302, 303, 307) for h in hops):
            warnings.append(f"{p} uses temporary redirect ({hops[0]['status']}) to {tr['final_url']}")
        elif len(hops) > 1:
            warnings.append(f"{p} redirects across {len(hops)} hops to {tr['final_url']}")

        if tr["status"] >= 400:
            issues.append(f"{p} returned HTTP {tr['status']}")
        if "noindex" in x_robots.lower() or any("noindex" in mr for mr in parser.meta_robots):
            warnings.append(f"{p} returned noindex directive ({x_robots or ', '.join(parser.meta_robots)})")
        if tr["status"] == 200 and not title:
            issues.append(f"{p} initial HTML lacks <title>")
        if json_ld_errors:
            issues.append(f"{p} emitted malformed JSON-LD ({json_ld_errors[0]})")

        page_results.append({
            "path": p,
            "status": tr["status"],
            "final_url": tr["final_url"],
            "redirect_hops": hops,
            "headers": {
                "x_robots_tag": x_robots,
                "link_canonical": link_canon,
                "content_encoding": hdrs.get("content-encoding", ""),
                "cache_control": hdrs.get("cache-control", ""),
            },
            "html": {
                "title": title,
                "meta_description": parser.meta_description,
                "meta_robots": parser.meta_robots,
                "canonicals": parser.canonicals,
                "hreflangs": parser.hreflangs,
                "h1_count": len(parser.h1_texts),
                "h1": parser.h1_texts[:3],
                "json_ld_count": len(parser.json_ld_blocks),
                "json_ld_errors": json_ld_errors,
                "link_count": parser.link_count,
            },
        })
        time.sleep(0.05)

    # 4. Error-handling & soft-404 canary
    canary_path = "/__igotchu_404_canary__"
    canary_failed = False
    try:
        canary_tr = _fetch_trace(urljoin(base_url, canary_path), allow_hosts=allow_hosts, initial_pinned=base_pinned)
        c_parser = _RuntimeSeoParser()
        c_parser.feed(canary_tr["body"])
        c_noindex = ("noindex" in canary_tr["headers"].get("x-robots-tag", "").lower()) or any(
            "noindex" in mr for mr in c_parser.meta_robots
        )
        if canary_tr.get("loop") or canary_tr.get("too_many_redirects"):
            canary_verdict = "redirect_error"
            issues.append(f"Missing canary route {canary_path} triggered redirect loop or >{MAX_REDIRECT_HOPS} hops")
        elif 300 <= canary_tr["status"] < 400 or canary_tr["hops"]:
            canary_verdict = f"http_{canary_tr['status']}_redirect"
            issues.append(f"Missing canary route {canary_path} redirected instead of returning 404/410 directly (HTTP {canary_tr['status']})")
        elif canary_tr["status"] in (404, 410):
            canary_verdict = "proper_404"
        elif 200 <= canary_tr["status"] < 300 and c_noindex:
            canary_verdict = "streaming_soft_200_noindex"
            warnings.append("Missing canary route returned HTTP 200 with meta/X-Robots-Tag noindex (streaming soft-200)")
        elif 200 <= canary_tr["status"] < 300:
            canary_verdict = "confirmed_soft_404"
            issues.append("Missing canary route returned HTTP 200 without noindex (soft-404)")
        elif canary_tr["status"] >= 500:
            canary_verdict = f"http_{canary_tr['status']}_error"
            issues.append(f"Missing canary route {canary_path} returned HTTP {canary_tr['status']} server error instead of 404/410")
        else:
            canary_verdict = f"http_{canary_tr['status']}"
            canary_failed = True
            warnings.append(f"Missing canary route {canary_path} returned unexpected status HTTP {canary_tr['status']}")
        canary_status = canary_tr["status"]
    except ProbeRefused:
        raise
    except (OSError, http.client.HTTPException) as exc:
        canary_verdict = f"error_{type(exc).__name__}"
        canary_status = None
        canary_failed = True
        c_noindex = False
        warnings.append(f"Missing canary route {canary_path} probe failed ({type(exc).__name__})")

    canary = {"path": canary_path, "status": canary_status, "noindex": c_noindex, "verdict": canary_verdict}

    # Summarize results uniformly for record_probe()
    summary_rows = [
        {
            "path": r["path"],
            "status": r["status"],
            "verdict": (
                f"error ({r['error']})" if r.get("error")
                else ("ok" if (r["status"] is not None and r["status"] < 400 and r["html"]["title"]) else "check")
            ),
        }
        for r in page_results
    ]
    summary_rows.append({"path": canary_path, "status": canary["status"], "verdict": canary_verdict})
    if issues:
        state = "ISSUE FOUND"
    elif failed_paths or canary_failed or not any(r.get("status") == 200 for r in page_results):
        state = "UNVERIFIED"
    else:
        state = "PASS"

    return {
        "probe": "seo",
        "base_url": base_url,
        "at": now_iso(),
        "state": state,
        "issues": issues,
        "warnings": warnings,
        "failed_paths": failed_paths,
        "robots": robots,
        "sitemap": sitemap,
        "pages": page_results,
        "canary_404": canary,
        "results": summary_rows,
        "capabilities": {
            "verified": [
                "Live HTTP status codes, bounded redirect hops, X-Robots-Tag/Link/Cache headers, robots.txt, XML sitemap parsing & same-origin sampling, initial raw HTML metadata/JSON-LD, and 404 canary behavior",
            ],
            "cannot_verify": [
                "Post-hydration client-rendered DOM changes, computed mobile layout, Google Search Console index coverage, CrUX field telemetry, or real crawl budget",
            ],
        },
        "note": "Stdlib HTTP/raw-HTML probe only (does not execute JavaScript or report CrUX/Search Console data).",
    }


def _browser_request_allowed(req_url: str, base_url: str) -> bool:
    """Strict origin equality for browser requests (blocks scheme, hostname-prefix, port, and userinfo bypasses)."""
    if not req_url or not isinstance(req_url, str):
        return False
    low = req_url.strip().lower()
    if low == "about:blank" or low.startswith(("data:", "blob:")):
        return True
    try:
        pr = urlparse(req_url)
        pb = urlparse(base_url)
    except ValueError:
        return False
    sr = (pr.scheme or "").lower()
    sb = (pb.scheme or "").lower()
    if sr not in ("http", "https") or sr != sb:
        return False
    if pr.username or pr.password:
        return False
    hr = (pr.hostname or "").strip().lower().rstrip(".")
    hb = (pb.hostname or "").strip().lower().rstrip(".")
    if not hr or hr != hb:
        return False
    try:
        port_r = pr.port or (443 if sr == "https" else 80)
        port_b = pb.port or (443 if sb == "https" else 80)
    except ValueError:
        return False
    return port_r == port_b


_BROWSER_LIMITATIONS = (
    "Playwright DOM parity & mobile overflow check only; requires optional Playwright + Chromium (Node or Python package). "
    "Does NOT execute Lighthouse/CWV automatically, nor establish Search Console coverage, crawl budget, backlinks, or real-user CrUX field telemetry."
)


_BROWSER_INTERNAL_CONNECT_HOSTS = (
    ".googleapis.com",
    ".gvt1.com",
    "accounts.google.com",
    "clients2.google.com",
    "edge.microsoft.com",
)


class _BrowserEgressProxy:
    """Loopback HTTP/CONNECT forward proxy enforcing Python SSRF, origin, DNS-pinning, and redirect policy for Chromium."""

    def __init__(
        self,
        allowed_origin: str,
        allow_hosts: Optional[List[str]] = None,
        pinned_cache: Optional[Dict[Tuple[str, int], List[Tuple[int, int, int, Any]]]] = None,
        max_hops: int = MAX_REDIRECT_HOPS,
        allowed_nav_url: Optional[str] = None,
        redirect_chain_ttl: float = 10.0,
    ) -> None:
        self.allowed_origin = allowed_origin
        self.allowed_nav_url = self._canon_redirect_url(allowed_nav_url or allowed_origin)
        self.allow_hosts = list(allow_hosts or [])
        self.pinned_cache: Dict[Tuple[str, int], List[Tuple[int, int, int, Any]]] = dict(pinned_cache or {})
        self.max_hops = max_hops
        self.redirect_chain_ttl = redirect_chain_ttl
        self.lock = threading.Lock()
        self.nav_violations: List[str] = []
        self.subresource_blocked: List[str] = []
        self.redirect_loop_detected = False
        self.redirect_limit_exceeded = False
        self.pending_redirect_chains: Dict[str, deque] = defaultdict(deque)
        self.server: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None

    @staticmethod
    def _canon_redirect_url(url_str: str) -> str:
        """Canonicalize a redirect URL to match browser request identity (strip fragment, normalize scheme/host case, strip default ports)."""
        if not url_str or not isinstance(url_str, str) or any(ord(c) < 32 or c in "\r\n\t " for c in url_str):
            raise ProbeRefused(f"Refusing malformed redirect URL: {url_str!r}")
        try:
            pr = urlparse(url_str)
        except ValueError as exc:
            raise ProbeRefused(f"Refusing malformed redirect URL {url_str!r}: {exc}") from exc
        scheme = (pr.scheme or "").lower()
        if scheme not in ("http", "https"):
            raise ProbeRefused(f"Refusing unsupported redirect URL scheme {scheme!r}")
        host_raw = (pr.hostname or "").strip().lower().rstrip(".")
        if not host_raw:
            raise ProbeRefused(f"Refusing redirect URL without hostname: {url_str!r}")
        try:
            port = pr.port
        except ValueError as exc:
            raise ProbeRefused(f"Refusing redirect URL with invalid port {url_str!r}: {exc}") from exc
        try:
            ip_obj = ipaddress.ip_address(host_raw)
            host_norm = f"[{ip_obj}]" if ip_obj.version == 6 else str(ip_obj)
        except ValueError:
            host_norm = host_raw
        default_port = 443 if scheme == "https" else 80
        netloc = host_norm if (port is None or port == default_port) else f"{host_norm}:{port}"
        if pr.username is not None:
            userinfo = pr.username if pr.password is None else f"{pr.username}:{pr.password}"
            netloc = f"{userinfo}@{netloc}"
        path = pr.path or "/"
        return urlunparse((scheme, netloc, path, pr.params, pr.query, ""))

    def _prune_stale_chains_locked(self, now: float) -> None:
        for k in list(self.pending_redirect_chains.keys()):
            dq = self.pending_redirect_chains[k]
            while dq and (now - dq[0]["ts"] > self.redirect_chain_ttl):
                dq.popleft()
            if not dq:
                self.pending_redirect_chains.pop(k, None)

    def clear_pending_redirects(self) -> None:
        with self.lock:
            self.pending_redirect_chains.clear()

    def _remove_pending_redirect(self, to_url: str, chain: Dict[str, Any]) -> None:
        canon_to = self._canon_redirect_url(to_url)
        with self.lock:
            dq = self.pending_redirect_chains.get(canon_to)
            if not dq:
                return
            try:
                dq.remove(chain)
            except ValueError:
                pass
            if not dq:
                self.pending_redirect_chains.pop(canon_to, None)

    def _pop_redirect_chain(self, url_str: str) -> Dict[str, Any]:
        canon_url = self._canon_redirect_url(url_str)
        now = time.monotonic()
        with self.lock:
            self._prune_stale_chains_locked(now)
            q = self.pending_redirect_chains.get(canon_url)
            while q:
                chain = q.popleft()
                if now - chain["ts"] <= self.redirect_chain_ttl:
                    if not q:
                        self.pending_redirect_chains.pop(canon_url, None)
                    return chain
            if q is not None and not q:
                self.pending_redirect_chains.pop(canon_url, None)
        return {"visited": {canon_url}, "edges": set(), "hops": 0, "ts": now}

    def _advance_redirect_chain(self, chain: Dict[str, Any], from_url: str, to_url: str) -> Optional[str]:
        canon_from = self._canon_redirect_url(from_url)
        canon_to = self._canon_redirect_url(to_url)
        now = time.monotonic()
        edge = (canon_from, canon_to)
        with self.lock:
            self._prune_stale_chains_locked(now)
            if edge in chain["edges"] or canon_to in chain["visited"]:
                self.redirect_loop_detected = True
                return f"Redirect loop detected at '{canon_to}'"
            chain["hops"] += 1
            if chain["hops"] > self.max_hops:
                self.redirect_limit_exceeded = True
                return f"Exceeded max {self.max_hops} redirect hops"
            chain["edges"].add(edge)
            chain["visited"].add(canon_to)
            chain["ts"] = now
            self.pending_redirect_chains[canon_to].append(chain)
        return None

    @staticmethod
    def _host_port(url_str: str) -> Optional[Tuple[str, int]]:
        try:
            pr = urlparse(url_str)
            host = (pr.hostname or "").strip().lower().rstrip(".")
            if not host:
                return None
            port = pr.port or (443 if (pr.scheme or "").lower() == "https" else 80)
            return host, port
        except ValueError:
            return None

    def resolve_and_authorize(self, url_str: str, is_nav: bool, is_connect: bool = False) -> List[Tuple[int, int, int, Any]]:
        if not _browser_request_allowed(url_str, self.allowed_origin):
            msg = f"Refusing off-origin browser request to '{url_str}' (allowed: '{self.allowed_origin}')."
            hp_bad = self._host_port(url_str)
            dangerous_target = bool(hp_bad and _is_dangerous_host_literal(hp_bad[0]))
            is_bg_connect = bool(
                is_connect
                and hp_bad
                and not dangerous_target
                and any(hp_bad[0] == h.lstrip(".") or hp_bad[0].endswith(h) for h in _BROWSER_INTERNAL_CONNECT_HOSTS)
            )
            with self.lock:
                if is_nav or (is_connect and dangerous_target):
                    self.nav_violations.append(msg)
                elif not is_bg_connect:
                    self.subresource_blocked.append(url_str)
            raise ProbeRefused(msg)
        hp = self._host_port(url_str)
        if not hp:
            msg = f"Refusing malformed browser request URL '{url_str}'."
            with self.lock:
                self.nav_violations.append(msg)
            raise ProbeRefused(msg)
        with self.lock:
            cached = self.pinned_cache.get(hp)
        if cached is not None:
            return cached
        origin_hp = self._host_port(self.allowed_origin)
        origin_allow_loopback = bool(origin_hp and origin_hp[0] in LOOPBACK)
        try:
            addrs = _guard(url_str, self.allow_hosts, allow_loopback=origin_allow_loopback)
        except ProbeRefused as exc:
            with self.lock:
                if is_nav or is_connect:
                    self.nav_violations.append(str(exc))
                else:
                    self.subresource_blocked.append(url_str)
            raise
        with self.lock:
            self.pinned_cache[hp] = addrs
        return addrs

    def start(self) -> int:
        proxy = self

        class _ProxyHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args) -> None:
                pass

            def _send_blocked(self, code: int, body_text: str) -> None:
                data = body_text.encode("utf-8", errors="replace")
                self.send_response(code)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
                self.close_connection = True

            def _is_nav_request(self, target_url: str = "") -> bool:
                dest = (self.headers.get("Sec-Fetch-Dest") or "").strip().lower()
                mode = (self.headers.get("Sec-Fetch-Mode") or "").strip().lower()
                if dest:
                    return dest == "document"
                if mode == "navigate":
                    return True
                # Plain HTTP non-localhost origins are non-secure contexts where Chromium omits Sec-Fetch-* headers.
                if target_url:
                    try:
                        if proxy._canon_redirect_url(target_url) == proxy.allowed_nav_url:
                            return True
                    except ProbeRefused:
                        pass
                accept = (self.headers.get("Accept") or "").lower()
                return self.headers.get("Upgrade-Insecure-Requests") == "1" and accept.startswith("text/html")

            def _handle_http(self) -> None:
                raw_path = self.path or ""
                if raw_path.lower().startswith(("http://", "https://")):
                    target_url = raw_path
                else:
                    hdr_host = (self.headers.get("Host") or "").strip()
                    if not hdr_host:
                        self._send_blocked(400, "Missing Host header")
                        return
                    target_url = f"http://{hdr_host}{raw_path if raw_path.startswith('/') else '/' + raw_path}"

                is_nav = self._is_nav_request(target_url)
                try:
                    chain = proxy._pop_redirect_chain(target_url)
                    addrs = proxy.resolve_and_authorize(target_url, is_nav=is_nav)
                except ProbeRefused as exc:
                    self._send_blocked(403, str(exc))
                    return

                parsed = urlparse(target_url)
                if (parsed.scheme or "").lower() != "http":
                    self._send_blocked(403, "Only http:// requests are permitted on plain HTTP proxy handler")
                    return
                port = parsed.port or 80
                req_path = parsed.path or "/"
                if parsed.query:
                    req_path += "?" + parsed.query

                fwd_hdrs: Dict[str, str] = {}
                hop_by_hop = {"proxy-connection", "proxy-authenticate", "proxy-authorization", "connection", "keep-alive", "te", "trailers", "transfer-encoding", "upgrade", "content-length"}
                for k, v in self.headers.items():
                    if k.lower() not in hop_by_hop:
                        fwd_hdrs[k] = v

                try:
                    conn = http.client.HTTPConnection(parsed.hostname or "", port, timeout=10.0)
                    conn._create_connection = lambda _hp, to=conn.timeout, sa=conn.source_address: _connect_pinned(addrs, to, sa)
                    conn.request(self.command, req_path, headers=fwd_hdrs)
                    resp = conn.getresponse()
                    raw_body = resp.read(MAX_BODY_BYTES) if self.command != "HEAD" else b""
                    resp_hdrs = resp.getheaders()
                    status = resp.status
                    reason = resp.reason
                    conn.close()
                except (OSError, http.client.HTTPException) as exc:
                    self._send_blocked(502, f"Upstream probe error: {type(exc).__name__}")
                    return

                pushed_redirect: Optional[str] = None
                loc = next((v for k, v in resp_hdrs if k.lower() == "location"), None)
                if status in (301, 302, 303, 307, 308) and loc:
                    raw_loc = loc.strip()
                    if not raw_loc or any(ord(ch) < 32 or ch in "\r\n\t " for ch in raw_loc):
                        msg = f"Malformed redirect Location from '{target_url}': {raw_loc!r}"
                        with proxy.lock:
                            proxy.nav_violations.append(msg)
                        self._send_blocked(403, msg)
                        return
                    try:
                        nxt = urljoin(target_url, raw_loc)
                    except ValueError as exc:
                        msg = f"Malformed redirect Location '{raw_loc}': {exc}"
                        with proxy.lock:
                            proxy.nav_violations.append(msg)
                        self._send_blocked(403, msg)
                        return
                    try:
                        proxy.resolve_and_authorize(nxt, is_nav=is_nav)
                    except ProbeRefused as exc:
                        self._send_blocked(403, str(exc))
                        return
                    err_msg = proxy._advance_redirect_chain(chain, target_url, nxt)
                    if err_msg:
                        self._send_blocked(403, err_msg)
                        return
                    pushed_redirect = nxt

                try:
                    self.send_response(status, reason)
                    skip_resp = {"transfer-encoding", "connection", "keep-alive", "proxy-connection", "content-length"}
                    for k, v in resp_hdrs:
                        if k.lower() not in skip_resp:
                            self.send_header(k, v)
                    if self.command != "HEAD":
                        self.send_header("Content-Length", str(len(raw_body)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    if self.command != "HEAD" and raw_body:
                        self.wfile.write(raw_body)
                except OSError:
                    if pushed_redirect is not None:
                        proxy._remove_pending_redirect(pushed_redirect, chain)
                self.close_connection = True

            def do_GET(self) -> None:
                self._handle_http()

            def do_HEAD(self) -> None:
                self._handle_http()

            def do_POST(self) -> None:
                self._send_blocked(405, "Method Not Allowed: browser probe permits GET/HEAD only")

            def do_PUT(self) -> None:
                self._send_blocked(405, "Method Not Allowed: browser probe permits GET/HEAD only")

            def do_DELETE(self) -> None:
                self._send_blocked(405, "Method Not Allowed: browser probe permits GET/HEAD only")

            def do_PATCH(self) -> None:
                self._send_blocked(405, "Method Not Allowed: browser probe permits GET/HEAD only")

            def do_OPTIONS(self) -> None:
                self._send_blocked(405, "Method Not Allowed: browser probe permits GET/HEAD only")

            def do_CONNECT(self) -> None:
                host_part, sep, port_part = (self.path or "").rpartition(":")
                if not sep:
                    host_part, port_s = (self.path or "").strip(), "443"
                else:
                    port_s = port_part.strip()
                host_clean = host_part.strip()
                if host_clean.startswith("[") and host_clean.endswith("]"):
                    host_clean = host_clean[1:-1]
                try:
                    port = int(port_s)
                    if port < 1 or port > 65535:
                        raise ValueError("port out of range")
                except ValueError:
                    self._send_blocked(400, f"Invalid CONNECT target: {self.path!r}")
                    return

                host_fmt = f"[{host_clean}]" if ":" in host_clean else host_clean
                connect_url = f"https://{host_fmt}:{port}/"
                try:
                    addrs = proxy.resolve_and_authorize(connect_url, is_nav=False, is_connect=True)
                except ProbeRefused as exc:
                    self._send_blocked(403, str(exc))
                    return

                upstream: Optional[socket.socket] = None
                try:
                    upstream = _connect_pinned(addrs, timeout=10.0)
                except OSError as exc:
                    self._send_blocked(502, f"Upstream connect failed: {type(exc).__name__}")
                    return

                try:
                    self.connection.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                    self.connection.setblocking(False)
                    upstream.setblocking(False)
                    sockets = [self.connection, upstream]
                    deadline = time.monotonic() + 20.0
                    while time.monotonic() < deadline:
                        rlist, _, elist = select.select(sockets, [], sockets, 1.0)
                        if elist:
                            break
                        if not rlist:
                            continue
                        closed = False
                        for s in rlist:
                            other = upstream if s is self.connection else self.connection
                            try:
                                chunk = s.recv(65536)
                            except BlockingIOError:
                                continue
                            except OSError:
                                closed = True
                                break
                            if not chunk:
                                closed = True
                                break
                            rem = deadline - time.monotonic()
                            if rem <= 0:
                                closed = True
                                break
                            other.settimeout(min(5.0, rem))
                            try:
                                other.sendall(chunk)
                            except (OSError, TimeoutError):
                                closed = True
                                break
                            finally:
                                other.setblocking(False)
                        if closed:
                            break
                finally:
                    try:
                        upstream.close()
                    except OSError:  # intentional: best-effort upstream socket cleanup on tunnel close
                        pass
                    self.close_connection = True

        class _ReuseThreadingServer(ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = True

        self.server = _ReuseThreadingServer(("127.0.0.1", 0), _ProxyHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self.server.server_port

    def close(self) -> None:
        if self.server is not None:
            try:
                self.server.shutdown()
                self.server.server_close()
            except OSError:  # intentional: best-effort local proxy shutdown
                pass
            self.server = None


def _clean_browser_env() -> Dict[str, str]:
    drop = {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"}
    return {k: v for k, v in os.environ.items() if k.upper() not in drop}


def probe_browser(
    base_url: str,
    paths: Optional[List[str]] = None,
    allow_hosts: Optional[List[str]] = None,
    executable_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Optional Playwright rendered-DOM parity check with fail-closed local egress proxy and DNS pinning.

    Stays BLOCKED when Playwright or Chromium/Chrome is unavailable.
    Note: Lighthouse / CWV lab scores are not executed automatically here; import external Lighthouse JSON via
    `igc.py record --evidence-kind runtime`.
    """
    base_pinned = _guard(base_url, allow_hosts or [])
    base_hp = _BrowserEgressProxy._host_port(base_url)
    req_paths = paths or ["/"]
    node_bin = shutil.which("node")
    lh_bin = shutil.which("lighthouse")

    has_pw_node = False
    if node_bin:
        try:
            chk = subprocess.run([node_bin, "-e", "require.resolve('playwright')"], capture_output=True, text=True, timeout=5)
            has_pw_node = (chk.returncode == 0)
        except (OSError, subprocess.SubprocessError):
            has_pw_node = False

    has_pw_python = bool(importlib.util.find_spec("playwright"))
    tools_info = {
        "playwright_node": has_pw_node,
        "playwright_python": has_pw_python,
        "lighthouse_cli_present": bool(lh_bin),
        "lighthouse_auto_executed": False,
        "cwv_measured": False,
    }

    if not (has_pw_node or has_pw_python):
        return {
            "probe": "browser",
            "base_url": base_url,
            "at": now_iso(),
            "state": "BLOCKED",
            "tools": tools_info,
            "results": [{"path": p, "verdict": "BLOCKED (optional Playwright runtime unavailable)"} for p in req_paths[:5]],
            "limitations": _BROWSER_LIMITATIONS,
            "note": "BLOCKED: optional Playwright runtime not available; missing browser tools never count as PASS.",
        }

    js_script = (
        "const { chromium } = require('playwright');\n"
        "(async () => {\n"
        "  const url = process.argv[1];\n"
        "  const proxyPort = process.argv[2];\n"
        "  const exePath = process.argv[3] || '';\n"
        "  if (!proxyPort) { console.error('Missing egress proxy port'); process.exit(3); }\n"
        "  const target = new URL(url);\n"
        "  const allowedOrigin = target.origin;\n"
        "  const allowedProto = target.protocol;\n"
        "  function okReq(raw) {\n"
        "    if (raw === 'about:blank' || raw.startsWith('data:') || raw.startsWith('blob:')) return true;\n"
        "    try {\n"
        "      const u = new URL(raw);\n"
        "      return !u.username && !u.password && u.protocol === allowedProto && u.origin === allowedOrigin;\n"
        "    } catch { return false; }\n"
        "  }\n"
        "  const launchArgs = [\n"
        "    `--proxy-server=http://127.0.0.1:${proxyPort}`,\n"
        "    '--proxy-bypass-list=<-loopback>',\n"
        "    '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1',\n"
        "    '--disable-quic',\n"
        "    '--disable-background-networking',\n"
        "    '--disable-client-side-phishing-detection',\n"
        "    '--disable-component-update',\n"
        "    '--disable-domain-reliability',\n"
        "    '--safebrowsing-disable-auto-update',\n"
        "    '--no-pings',\n"
        "    '--webrtc-ip-handling-policy=disable_non_proxied_udp',\n"
        "    '--enforce-webrtc-ip-permission-check',\n"
        "  ];\n"
        "  let browser;\n"
        "  const tries = exePath ? [{ executablePath: exePath, args: launchArgs }] : [{ args: launchArgs }, { channel: 'chrome', args: launchArgs }, { channel: 'msedge', args: launchArgs }];\n"
        "  let lastErr = null;\n"
        "  for (const opts of tries) {\n"
        "    try { browser = await chromium.launch(opts); break; } catch (e) { lastErr = e; }\n"
        "  }\n"
        "  if (!browser) { console.error(lastErr ? lastErr.message : 'Chromium unavailable'); process.exit(1); }\n"
        "  const context = await browser.newContext({ viewport: { width: 390, height: 844 } });\n"
        "  await context.addInitScript(() => {\n"
        "    function BlockedWebRTC() {\n"
        "      throw new DOMException('WebRTC disabled by probe isolation policy', 'NotAllowedError');\n"
        "    }\n"
        "    for (const k of ['RTCPeerConnection', 'webkitRTCPeerConnection', 'mozRTCPeerConnection', 'RTCDataChannel']) {\n"
        "      try { Object.defineProperty(globalThis, k, { value: BlockedWebRTC, configurable: false, writable: false }); } catch {}\n"
        "    }\n"
        "  });\n"
        "  const page = await context.newPage();\n"
        "  const blockedSub = [];\n"
        "  let navBlocked = null;\n"
        "  page.on('request', req => {\n"
        "    const ru = req.url();\n"
        "    if (req.isNavigationRequest() && req.frame() === page.mainFrame() && !okReq(ru)) {\n"
        "      navBlocked = navBlocked || ru;\n"
        "    }\n"
        "  });\n"
        "  await context.route('**/*', r => {\n"
        "    const reqUrl = r.request().url();\n"
        "    if (okReq(reqUrl)) return r.continue();\n"
        "    if (r.request().isNavigationRequest() && r.request().frame() === page.mainFrame()) {\n"
        "      navBlocked = reqUrl;\n"
        "    } else {\n"
        "      blockedSub.push(reqUrl);\n"
        "    }\n"
        "    return r.abort();\n"
        "  });\n"
        "  let resp = null;\n"
        "  try {\n"
        "    resp = await page.goto(url, { waitUntil: 'networkidle', timeout: 15000 });\n"
        "  } catch (e) {\n"
        "    await browser.close();\n"
        "    if (navBlocked) { console.error('NAV_BLOCKED:' + navBlocked); process.exit(2); }\n"
        "    console.error(e.message);\n"
        "    process.exit(4);\n"
        "  }\n"
        "  if (navBlocked) { await browser.close(); console.error('NAV_BLOCKED:' + navBlocked); process.exit(2); }\n"
        "  if (resp && !okReq(resp.url())) { await browser.close(); console.error('NAV_BLOCKED:' + resp.url()); process.exit(2); }\n"
        "  const finalUrl = page.url();\n"
        "  if (!okReq(finalUrl)) { await browser.close(); console.error('NAV_BLOCKED:' + finalUrl); process.exit(2); }\n"
        "  const data = await page.evaluate(() => {\n"
        "    const ldEls = Array.from(document.querySelectorAll(\"script[type='application/ld+json']\"));\n"
        "    let invalidLd = 0;\n"
        "    for (const el of ldEls) { try { JSON.parse(el.textContent || ''); } catch { invalidLd++; } }\n"
        "    return {\n"
        "      title: document.title,\n"
        "      canonical: (document.querySelector(\"link[rel='canonical']\") || {}).href || '',\n"
        "      robots: Array.from(document.querySelectorAll(\"meta[name='robots']\")).map(m => m.content),\n"
        "      h1: Array.from(document.querySelectorAll('h1')).map(h => h.textContent.trim()).filter(Boolean),\n"
        "      jsonLdCount: ldEls.length,\n"
        "      jsonLdInvalidCount: invalidLd,\n"
        "      overflowX: document.documentElement.scrollWidth > window.innerWidth,\n"
        "    };\n"
        "  });\n"
        "  data.blockedSubresources = blockedSub;\n"
        "  await browser.close();\n"
        "  console.log(JSON.stringify(data));\n"
        "})().catch(e => { console.error(e.message); process.exit(1); });"
    )
    py_script = (
        "import json, sys\n"
        "from urllib.parse import urlparse\n"
        "from playwright.sync_api import sync_playwright\n"
        "url = sys.argv[1]\n"
        "proxy_port = sys.argv[2] if len(sys.argv) > 2 else ''\n"
        "exe_path = sys.argv[3] if len(sys.argv) > 3 else ''\n"
        "if not proxy_port:\n"
        "    sys.stderr.write('Missing egress proxy port'); sys.exit(3)\n"
        "pb = urlparse(url)\n"
        "def ok_req(raw):\n"
        "    if raw == 'about:blank' or raw.startswith(('data:', 'blob:')):\n"
        "        return True\n"
        "    try:\n"
        "        pr = urlparse(raw)\n"
        "        if pr.username or pr.password or pr.scheme.lower() != pb.scheme.lower() or pr.scheme.lower() not in ('http', 'https'):\n"
        "            return False\n"
        "        if (pr.hostname or '').lower().rstrip('.') != (pb.hostname or '').lower().rstrip('.'):\n"
        "            return False\n"
        "        return (pr.port or (443 if pr.scheme == 'https' else 80)) == (pb.port or (443 if pb.scheme == 'https' else 80))\n"
        "    except Exception:\n"
        "        return False\n"
        "launch_args = [\n"
        "    f'--proxy-server=http://127.0.0.1:{proxy_port}',\n"
        "    '--proxy-bypass-list=<-loopback>',\n"
        "    '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1',\n"
        "    '--disable-quic',\n"
        "    '--disable-background-networking',\n"
        "    '--disable-client-side-phishing-detection',\n"
        "    '--disable-component-update',\n"
        "    '--disable-domain-reliability',\n"
        "    '--safebrowsing-disable-auto-update',\n"
        "    '--no-pings',\n"
        "    '--webrtc-ip-handling-policy=disable_non_proxied_udp',\n"
        "    '--enforce-webrtc-ip-permission-check',\n"
        "]\n"
        "with sync_playwright() as p:\n"
        "    b = None\n"
        "    tries = [{'executable_path': exe_path, 'args': launch_args}] if exe_path else [{'args': launch_args}, {'channel': 'chrome', 'args': launch_args}, {'channel': 'msedge', 'args': launch_args}]\n"
        "    last_err = None\n"
        "    for opts in tries:\n"
        "        try:\n"
        "            b = p.chromium.launch(**opts)\n"
        "            break\n"
        "        except Exception as exc:\n"
        "            last_err = exc\n"
        "    if b is None:\n"
        "        sys.stderr.write(str(last_err or 'Chromium unavailable')); sys.exit(1)\n"
        "    ctx = b.new_context(viewport={'width': 390, 'height': 844})\n"
        "    ctx.add_init_script('''(function () {\n"
        "      function BlockedWebRTC() {\n"
        "        throw new DOMException('WebRTC disabled by probe isolation policy', 'NotAllowedError');\n"
        "      }\n"
        "      for (const k of ['RTCPeerConnection', 'webkitRTCPeerConnection', 'mozRTCPeerConnection', 'RTCDataChannel']) {\n"
        "        try { Object.defineProperty(globalThis, k, { value: BlockedWebRTC, configurable: false, writable: false }); } catch {}\n"
        "      }\n"
        "    })();''')\n"
        "    page = ctx.new_page()\n"
        "    blocked_sub = []\n"
        "    nav_blocked = [None]\n"
        "    def _on_req(req):\n"
        "        if req.is_navigation_request() and req.frame == page.main_frame and not ok_req(req.url):\n"
        "            nav_blocked[0] = nav_blocked[0] or req.url\n"
        "    page.on('request', _on_req)\n"
        "    def _route_handler(r):\n"
        "        u = r.request.url\n"
        "        if ok_req(u):\n"
        "            return r.continue_()\n"
        "        if r.request.is_navigation_request() and r.request.frame == page.main_frame:\n"
        "            nav_blocked[0] = u\n"
        "        else:\n"
        "            blocked_sub.append(u)\n"
        "        return r.abort()\n"
        "    ctx.route('**/*', _route_handler)\n"
        "    resp = None\n"
        "    try:\n"
        "        resp = page.goto(url, wait_until='networkidle', timeout=15000)\n"
        "    except Exception as exc:\n"
        "        b.close()\n"
        "        if nav_blocked[0]:\n"
        "            sys.stderr.write('NAV_BLOCKED:' + nav_blocked[0]); sys.exit(2)\n"
        "        sys.stderr.write(str(exc)); sys.exit(4)\n"
        "    if nav_blocked[0]:\n"
        "        b.close(); sys.stderr.write('NAV_BLOCKED:' + nav_blocked[0]); sys.exit(2)\n"
        "    if (resp and not ok_req(resp.url)) or not ok_req(page.url):\n"
        "        b.close(); sys.stderr.write('NAV_BLOCKED:' + (resp.url if resp else page.url)); sys.exit(2)\n"
        "    data = page.evaluate('''() => {\n"
        "      const ldEls = Array.from(document.querySelectorAll(\"script[type='application/ld+json']\"));\n"
        "      let invalidLd = 0;\n"
        "      for (const el of ldEls) { try { JSON.parse(el.textContent || ''); } catch { invalidLd++; } }\n"
        "      return { title: document.title, canonical: (document.querySelector(\"link[rel='canonical']\") || {}).href || '',\n"
        "        robots: Array.from(document.querySelectorAll(\"meta[name='robots']\")).map(m => m.content),\n"
        "        h1: Array.from(document.querySelectorAll('h1')).map(h => h.textContent.trim()).filter(Boolean),\n"
        "        jsonLdCount: ldEls.length, jsonLdInvalidCount: invalidLd, overflowX: document.documentElement.scrollWidth > window.innerWidth };\n"
        "    }''')\n"
        "    data['blockedSubresources'] = blocked_sub\n"
        "    b.close()\n"
        "    print(json.dumps(data))\n"
    )

    runner = [node_bin, "-e", js_script] if (has_pw_node and node_bin) else [sys.executable, "-c", py_script]
    clean_env = _clean_browser_env()

    diffs: List[Dict[str, Any]] = []
    issues: List[str] = []
    warnings: List[str] = []
    for p in req_paths[:3]:
        target = urljoin(base_url, p)
        t_hp = _BrowserEgressProxy._host_port(target)
        initial_pinned = base_pinned if (base_hp and t_hp == base_hp and base_pinned) else _guard(target, allow_hosts or [])
        proxy: Optional[_BrowserEgressProxy] = None
        try:
            # Resolve redirects once via pinned _guard before opening Chromium
            raw_tr = _fetch_trace(target, allow_hosts=allow_hosts, initial_pinned=initial_pinned, same_origin_only=True)
            if raw_tr.get("loop") or raw_tr.get("too_many_redirects"):
                issues.append(f"{p} triggered redirect loop or exceeded max {MAX_REDIRECT_HOPS} redirect hops")
                diffs.append({"path": p, "verdict": "redirect_error", "title_js_only": False, "canonical_changed": False, "mobile_horizontal_overflow": False, "rendered_noindex": False, "rendered_json_ld_invalid": 0})
                continue
            raw_p = _RuntimeSeoParser()
            raw_p.feed(raw_tr["body"])
            nav_target = raw_tr["final_url"]
            if not _browser_request_allowed(nav_target, target):
                raise ProbeRefused(f"Refusing off-origin redirect to '{nav_target}' in browser probe.")

            hp = _BrowserEgressProxy._host_port(nav_target)
            pinned_cache = {hp: raw_tr["final_pinned"]} if (hp and raw_tr.get("final_pinned")) else {}
            proxy = _BrowserEgressProxy(
                allowed_origin=nav_target,
                allow_hosts=allow_hosts,
                pinned_cache=pinned_cache,
                max_hops=MAX_REDIRECT_HOPS,
                allowed_nav_url=nav_target,
            )
            proxy_port = proxy.start()

            proc = subprocess.run(
                runner + [nav_target, str(proxy_port), executable_path or ""],
                capture_output=True,
                text=True,
                timeout=25,
                env=clean_env,
            )

            if proxy.nav_violations:
                raise ProbeRefused(proxy.nav_violations[0])
            if proc.returncode == 2 or "NAV_BLOCKED:" in (proc.stderr or ""):
                raise ProbeRefused((proc.stderr or "Off-origin navigation refused in browser probe").strip())
            if proxy.redirect_loop_detected or proxy.redirect_limit_exceeded or "ERR_TOO_MANY_REDIRECTS" in (proc.stderr or ""):
                issues.append(f"{p} triggered redirect loop or exceeded max {MAX_REDIRECT_HOPS} redirect hops in browser")
                diffs.append({"path": p, "verdict": "redirect_error", "title_js_only": False, "canonical_changed": False, "mobile_horizontal_overflow": False, "rendered_noindex": False, "rendered_json_ld_invalid": 0})
                continue
            if proc.returncode == 4 and any(tok in (proc.stderr or "") for tok in ("ERR_CERT_", "SSL_ERROR", "ERR_SSL_", "CERTIFICATE_VERIFY_FAILED")):
                err_msg = (proc.stderr or "").strip().splitlines()[0][:160]
                issues.append(f"{p} TLS certificate verification failed in browser: {err_msg}")
                diffs.append({"path": p, "verdict": f"tls_error ({err_msg})", "title_js_only": False, "canonical_changed": False, "mobile_horizontal_overflow": False, "rendered_noindex": False, "rendered_json_ld_invalid": 0})
                continue
            if proc.returncode != 0:
                err_msg = (proc.stderr or "").strip().splitlines()[0][:160] if (proc.stderr or "").strip() else "Chromium launch/navigation failed"
                return {
                    "probe": "browser",
                    "base_url": base_url,
                    "at": now_iso(),
                    "state": "BLOCKED",
                    "tools": tools_info,
                    "results": [{"path": p, "verdict": f"BLOCKED ({err_msg})"}],
                    "limitations": _BROWSER_LIMITATIONS,
                    "note": "Playwright failed to render target page; reported as BLOCKED rather than PASS.",
                }

            rend = json.loads(proc.stdout.strip())
            blocked_all = sorted(set((rend.get("blockedSubresources") or []) + proxy.subresource_blocked))
            if blocked_all:
                warnings.append(f"{p} blocked {len(blocked_all)} off-origin subresource/iframe request(s): {', '.join(blocked_all[:3])}")
            raw_title = " ".join("".join(raw_p.title_parts).split())
            diffs.append({
                "path": p,
                "raw_title": raw_title,
                "rendered_title": rend.get("title", ""),
                "title_js_only": bool(rend.get("title") and not raw_title),
                "canonical_changed": bool(rend.get("canonical") and rend["canonical"] not in raw_p.canonicals),
                "rendered_noindex": any("noindex" in str(r).lower() for r in (rend.get("robots") or [])),
                "rendered_h1_count": len(rend.get("h1") or []),
                "raw_h1_count": len(raw_p.h1_texts),
                "rendered_json_ld_count": rend.get("jsonLdCount", 0),
                "rendered_json_ld_invalid": rend.get("jsonLdInvalidCount", 0),
                "mobile_horizontal_overflow": bool(rend.get("overflowX")),
                "blocked_subresources": blocked_all,
            })
        except ProbeRefused:
            raise
        except Exception as exc:
            err_str = str(exc)
            if "CERTIFICATE_VERIFY_FAILED" in err_str or "SSLCertVerificationError" in repr(exc) or "SSL:" in err_str:
                issues.append(f"{p} TLS certificate verification failed: {err_str[:160]}")
                diffs.append({"path": p, "verdict": f"tls_error ({err_str[:120]})", "title_js_only": False, "canonical_changed": False, "mobile_horizontal_overflow": False, "rendered_noindex": False, "rendered_json_ld_invalid": 0})
                continue
            return {
                "probe": "browser",
                "base_url": base_url,
                "at": now_iso(),
                "state": "BLOCKED",
                "tools": tools_info,
                "results": [{"path": p, "verdict": f"BLOCKED ({type(exc).__name__})"}],
                "limitations": _BROWSER_LIMITATIONS,
                "note": "Browser probe execution blocked cleanly.",
            }
        finally:
            if proxy is not None:
                proxy.close()

    bad = [
        d for d in diffs
        if d.get("verdict") in ("redirect_error",) or str(d.get("verdict", "")).startswith("tls_error")
        or d["title_js_only"] or d["canonical_changed"] or d["mobile_horizontal_overflow"]
        or d["rendered_noindex"] or d["rendered_json_ld_invalid"] > 0
    ]
    return {
        "probe": "browser",
        "base_url": base_url,
        "at": now_iso(),
        "data_type": "synthetic_dom_parity",
        "state": "ISSUE FOUND" if (bad or issues) else "PASS",
        "tools": tools_info,
        "issues": issues,
        "warnings": warnings,
        "diffs": diffs,
        "results": [
            {"path": d["path"], "verdict": d.get("verdict") or ("diff_or_defect_detected" if d in bad else "parity_ok")}
            for d in diffs
        ],
        "limitations": _BROWSER_LIMITATIONS,
        "note": "Compared raw HTTP HTML against Chromium-rendered DOM via fail-closed pinned egress proxy (Lighthouse/CWV not executed automatically).",
    }


def record_probe(ledger_path: str, check_id: str, result: Dict) -> None:
    ledger = read_json(ledger_path)
    c = next((x for x in ledger["checks"] if x["id"] == check_id), None)
    if not c:
        raise ValueError(f"{check_id} not in ledger")
    issues = result.get("issues") or []
    failed = result.get("failed_paths") or []
    warnings = result.get("warnings") or []
    canary_verdict = (result.get("canary_404") or {}).get("verdict") or ("streaming_soft_200_noindex" if result.get("streaming_soft_200_noindex") else "")
    summary = "; ".join(
        f"{r.get('route') or r.get('path')}: {r.get('verdict') or r.get('status')}"
        + (f" missing {', '.join(r['missing'])}" if r.get("missing") else "")
        for r in result.get("results", [])[:20]
    )
    diag_bits = []
    if issues:
        diag_bits.append(f"issues: {'; '.join(issues[:5])}")
    if failed:
        diag_bits.append(f"failed paths: {', '.join(failed[:5])}")
    if warnings:
        diag_bits.append(f"warnings: {'; '.join(warnings[:5])}")
    if canary_verdict and canary_verdict not in summary:
        diag_bits.append(f"canary: {canary_verdict}")
    if summary:
        diag_bits.append(summary)
    ev_note = f"probe {result['probe']} ({result['state']}) - " + (" | ".join(diag_bits) if diag_bits else "completed")
    c["evidence"].append(evidence("runtime", result["base_url"], note=ev_note, source="probe"))

    st = result["state"]
    sev = c["catalog_severity"] if st == "ISSUE FOUND" else None
    conf = "high" if st in ("PASS", "ISSUE FOUND") else None
    base_note = (result.get("note") or f"Runtime probe against {result['base_url']} at {result['at']}.").rstrip(".")
    reason_parts = [f"{base_note}. Target: {result['base_url']} ({result['at']})."]
    if issues:
        reason_parts.append(f"Issues: {'; '.join(issues[:5])}.")
    if failed:
        reason_parts.append(f"Failed paths: {', '.join(failed[:5])}.")
    if canary_verdict:
        reason_parts.append(f"Canary 404: {canary_verdict}.")
    if warnings:
        reason_parts.append(f"Warnings: {'; '.join(warnings[:5])}.")
    c["provisional"] = {
        "state": st,
        "severity": sev,
        "confidence": conf,
        "reasoning": " ".join(reason_parts),
        "by": "probe",
    }
    c["needs_review"] = False
    c["final"] = None
    c["history"].append({"at": now_iso(), "by": "probe", "action": "record", "state": st, "evidence_added": 1, "dismissed": []})
    write_json(ledger_path, ledger)
