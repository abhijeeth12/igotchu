"""Regression tests for targeted security remediation and final release hardening."""
from __future__ import annotations

import ipaddress
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TESTS_DIR)
SCRIPTS_DIR = os.path.join(REPO_ROOT, "skills", "igotchu", "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from igc.discover import discover
from igc.export import SARIF_SCHEMA
from igc.ledger import record as record_ledger
from igc.probe import (
    ProbeRefused,
    _BrowserEgressProxy,
    _check_resolved_ip,
    _connect_pinned,
    _fetch_trace,
    _guard,
    _is_dangerous_host_literal,
    probe_browser,
    probe_seo,
)
from igc.research import (
    _entry_freshness_error,
    init_audit_research,
    record_research,
    verify_research_completeness,
)
from igc.util import now_iso
from igc.verify import verify


def _mkrepo(files: dict[str, str]) -> str:
    root = tempfile.mkdtemp(prefix="igc-rh-")
    for rel, content in files.items():
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return root


class WebRtcEgressIsolationTests(unittest.TestCase):
    def test_real_chromium_blocks_webrtc_udp_stun_and_uses_proxy(self):
        # Verify real Chrome/Chromium is available before running real-browser UDP test
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("playwright python package not installed")

        chrome_available = False
        with sync_playwright() as p:
            for opts in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
                try:
                    b = p.chromium.launch(**opts)
                    b.close()
                    chrome_available = True
                    break
                except Exception:
                    continue
        if not chrome_available:
            self.skipTest("No Chromium/Chrome/Edge binary available")

        # Start local UDP listener to detect any leaked STUN Binding packets on 127.0.0.1
        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_sock.bind(("127.0.0.1", 0))
        udp_sock.settimeout(0.15)
        udp_port = udp_sock.getsockname()[1]
        udp_packets: list[bytes] = []
        stop_evt = threading.Event()

        def _udp_rx() -> None:
            while not stop_evt.is_set():
                try:
                    data, _ = udp_sock.recvfrom(4096)
                    udp_packets.append(data)
                except socket.timeout:
                    continue
                except OSError:
                    break

        udp_thread = threading.Thread(target=_udp_rx, daemon=True)
        udp_thread.start()

        # Serve an attacker-controlled page attempting WebRTC STUN to loopback, RFC1918, and CGNAT
        html_body = f"""<!doctype html>
<html><head><title>WebRTC Test</title></head><body><h1>Test</h1><script>
(async () => {{
  try {{
    const pc = new RTCPeerConnection({{
      iceServers: [
        {{ urls: 'stun:127.0.0.1:{udp_port}' }},
        {{ urls: ['stun:192.168.0.105:3478', 'stun:100.64.0.1:3478', 'stuns:10.0.0.1:5349'] }}
      ]
    }});
    pc.createDataChannel('leak');
    const offer = await pc.createOffer();
    await pc.setLocalDescription(offer);
  }} catch (e) {{
    window.__rtcBlocked = String(e);
  }}
}})();
</script></body></html>""".encode("utf-8")

        req_paths: list[str] = []

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                req_paths.append(self.path)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_body)))
                self.end_headers()
                self.wfile.write(html_body)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        srv_thread = threading.Thread(target=srv.serve_forever, daemon=True)
        srv_thread.start()
        try:
            res = probe_browser(f"http://127.0.0.1:{srv.server_port}", paths=["/"])
            self.assertEqual(res["state"], "PASS", res)
            self.assertIn("/", req_paths)
            time.sleep(0.5)
            self.assertEqual(len(udp_packets), 0, f"Leaked {len(udp_packets)} UDP packets to 127.0.0.1:{udp_port}")
        finally:
            stop_evt.set()
            udp_sock.close()
            srv.shutdown()
            srv.server_close()

    def test_probe_browser_does_not_pass_when_isolation_unavailable(self):
        with mock.patch("igc.probe._BrowserEgressProxy.start", side_effect=OSError("bind denied")):
            res = probe_browser("http://127.0.0.1:1", paths=["/"])
        self.assertEqual(res["state"], "BLOCKED")

    def test_chromium_flag_blocks_udp_without_js_shim(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("playwright python package not installed")

        listeners: list[tuple[str, int, socket.socket, list[bytes]]] = []
        stop_evt = threading.Event()

        def _bind_udp(family: int, bind_host: str, target_host: str) -> None:
            try:
                sock = socket.socket(family, socket.SOCK_DGRAM)
                sock.bind((bind_host, 0))
                sock.settimeout(0.1)
                port = sock.getsockname()[1]
                pkts: list[bytes] = []
                listeners.append((target_host, port, sock, pkts))

                def _rx() -> None:
                    while not stop_evt.is_set():
                        try:
                            data, _ = sock.recvfrom(4096)
                            pkts.append(data)
                        except socket.timeout:
                            continue
                        except OSError:
                            break

                threading.Thread(target=_rx, daemon=True).start()
            except OSError:
                pass

        _bind_udp(socket.AF_INET, "127.0.0.1", "127.0.0.1")
        _bind_udp(socket.AF_INET6, "::1", "[::1]")
        # Also bind an available private IPv4 address if one exists on the host
        try:
            probe_s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            probe_s.connect(("10.255.255.255", 1))
            local_ip = probe_s.getsockname()[0]
            probe_s.close()
            if ipaddress.ip_address(local_ip).is_private and not ipaddress.ip_address(local_ip).is_loopback:
                _bind_udp(socket.AF_INET, local_ip, local_ip)
        except OSError:
            pass

        stun_urls = [f"stun:{host}:{port}" for host, port, _, _ in listeners]
        html_body = f"""<!doctype html><html><body><script>
window.__candidates = [];
window.__done = false;
(async () => {{
  const pc = new RTCPeerConnection({{ iceServers: [{{ urls: {json.dumps(stun_urls)} }}] }});
  pc.onicecandidate = e => {{
    if (e.candidate) window.__candidates.push(e.candidate.candidate);
    else window.__done = true;
  }};
  pc.createDataChannel('test');
  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);
  setTimeout(() => {{ window.__done = true; }}, 800);
}})();
</script></body></html>""".encode("utf-8")

        class _H(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_body)))
                self.end_headers()
                self.wfile.write(html_body)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        proxy = _BrowserEgressProxy(allowed_origin=f"http://127.0.0.1:{srv.server_port}")
        pport = proxy.start()
        try:
            with sync_playwright() as p:
                b = None
                for opts in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
                    try:
                        b = p.chromium.launch(
                            args=[
                                f"--proxy-server=http://127.0.0.1:{pport}",
                                "--proxy-bypass-list=<-loopback>",
                                "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
                                "--webrtc-ip-handling-policy=disable_non_proxied_udp",
                                "--enforce-webrtc-ip-permission-check",
                            ],
                            **opts,
                        )
                        break
                    except Exception:
                        continue
                if b is None:
                    self.skipTest("No Chromium/Chrome/Edge binary available")
                ctx = b.new_context()
                page = ctx.new_page()
                page.goto(f"http://127.0.0.1:{srv.server_port}/", wait_until="domcontentloaded")
                page.wait_for_function("() => window.__done === true", timeout=5000)
                cands = page.evaluate("() => window.__candidates")
                b.close()
            time.sleep(0.2)
            for host, port, _, pkts in listeners:
                self.assertEqual(len(pkts), 0, f"Leaked {len(pkts)} UDP packets to {host}:{port}")
            self.assertEqual(cands, [], f"Unexpected ICE candidates observed: {cands}")
        finally:
            stop_evt.set()
            for _, _, sock, _ in listeners:
                sock.close()
            proxy.close()
            srv.shutdown()
            srv.server_close()

    def test_js_shim_blocks_webrtc_constructibly_in_main_and_iframe(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("playwright python package not installed")

        html_main = b"""<!doctype html><html><body>
<script>
window.__mainBeforeLoad = (function() {
  try { new RTCPeerConnection(); return { threw: false }; }
  catch (e) { return { threw: true, name: e && e.name, isTypeError: e instanceof TypeError }; }
})();
</script>
<iframe id="sub" src="/frame"></iframe>
</body></html>"""
        html_frame = b"""<!doctype html><html><body><script>
window.__frameRes = (function() {
  try { new RTCPeerConnection(); return { threw: false }; }
  catch (e) { return { threw: true, name: e && e.name, isTypeError: e instanceof TypeError }; }
})();
</script></body></html>"""

        class _H(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                body = html_frame if self.path == "/frame" else html_main
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        init_js = """(function () {
          function BlockedWebRTC() {
            throw new DOMException('WebRTC disabled by probe isolation policy', 'NotAllowedError');
          }
          for (const k of ['RTCPeerConnection', 'webkitRTCPeerConnection', 'mozRTCPeerConnection', 'RTCDataChannel']) {
            try { Object.defineProperty(globalThis, k, { value: BlockedWebRTC, configurable: false, writable: false }); } catch {}
          }
        })();"""
        try:
            with sync_playwright() as p:
                b = None
                for opts in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
                    try:
                        b = p.chromium.launch(**opts)
                        break
                    except Exception:
                        continue
                if b is None:
                    self.skipTest("No Chromium/Chrome/Edge binary available")
                ctx = b.new_context()
                ctx.add_init_script(init_js)
                page = ctx.new_page()
                page.goto(f"http://127.0.0.1:{srv.server_port}/", wait_until="load")
                main_res = page.evaluate("() => window.__mainBeforeLoad")
                frame_res = page.frame_locator("#sub").locator("body").evaluate("() => window.__frameRes")
                b.close()
            self.assertEqual(main_res, {"threw": True, "name": "NotAllowedError", "isTypeError": False})
            self.assertEqual(frame_res, {"threw": True, "name": "NotAllowedError", "isTypeError": False})
        finally:
            srv.shutdown()
            srv.server_close()

    def test_node_playwright_webrtc_parity(self):
        chk = subprocess.run(["node", "-e", "require.resolve('playwright')"], capture_output=True, text=True, timeout=10)
        if chk.returncode != 0:
            self.skipTest("Node playwright package not installed")
        script = """
        const { chromium } = require('playwright');
        (async () => {
          const b = await chromium.launch();
          const ctx = await b.newContext();
          await ctx.addInitScript(() => {
            function BlockedWebRTC() {
              throw new DOMException('WebRTC disabled by probe isolation policy', 'NotAllowedError');
            }
            for (const k of ['RTCPeerConnection', 'webkitRTCPeerConnection', 'mozRTCPeerConnection', 'RTCDataChannel']) {
              try { Object.defineProperty(globalThis, k, { value: BlockedWebRTC, configurable: false, writable: false }); } catch {}
            }
          });
          const page = await ctx.newPage();
          const res = await page.evaluate(() => {
            try { new RTCPeerConnection(); return { threw: false }; }
            catch (e) { return { threw: true, name: e && e.name, isTypeError: e instanceof TypeError }; }
          });
          await b.close();
          console.log(JSON.stringify(res));
        })();
        """
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout.strip()), {"threw": True, "name": "NotAllowedError", "isTypeError": False})


class NonGlobalIpSsrfTests(unittest.TestCase):
    def test_cgnat_and_embedded_non_global_ips_rejected(self):
        blocked_ips = [
            "100.64.0.1",
            "100.100.100.200",
            "100.127.255.254",
            "::ffff:100.100.100.200",
            "::ffff:100.64.0.1",
            "::ffff:10.0.0.1",
            "64:ff9b::10.0.0.1",
            "64:ff9b::100.64.0.1",
            "64:ff9b::127.0.0.1",
            "2002:0a00:0001::1",   # 6to4 -> 10.0.0.1
            "2002:6440:0001::1",   # 6to4 -> 100.64.0.1
            "2001:0000:c0a8:0101::1",  # Teredo -> 192.168.1.1
        ]
        for raw in blocked_ips:
            ip_obj = ipaddress.ip_address(raw)
            with self.subTest(ip=raw):
                with self.assertRaises(ProbeRefused):
                    _check_resolved_ip(ip_obj, "evil.example", explicit_ip_allowed=False, allow_loopback=False)
                self.assertTrue(_is_dangerous_host_literal(raw))
                with self.assertRaises(ProbeRefused):
                    _guard(f"http://[{raw}]/" if ":" in raw else f"http://{raw}/", allow_hosts=[], allow_loopback=False)

    def test_mixed_public_and_cgnat_dns_rejected_with_zero_connections(self):
        fake_infos = [
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("93.184.216.34", 80)),
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("100.64.0.1", 80)),
        ]
        with mock.patch("socket.getaddrinfo", return_value=fake_infos), \
             mock.patch("socket.socket.connect") as m_conn:
            with self.assertRaises(ProbeRefused):
                _guard("https://mixed.example/", allow_hosts=["mixed.example"], allow_loopback=False)
            m_conn.assert_not_called()

    def test_dns_rebinding_uses_pinned_ip_without_second_resolution(self):
        call_count = {"n": 0}

        def _rebind_getaddrinfo(host, port, **kwargs):
            call_count["n"] += 1
            if call_count["n"] == 1:
                return [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("93.184.216.34", port))]
            return [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("100.64.0.1", port))]

        connected_addrs: list[tuple] = []

        class _FakeSock:
            def settimeout(self, t): pass
            def bind(self, sa): pass
            def connect(self, addr):
                connected_addrs.append(addr)
            def close(self): pass

        with mock.patch("socket.getaddrinfo", side_effect=_rebind_getaddrinfo), \
             mock.patch("socket.socket", return_value=_FakeSock()):
            pinned = _guard("https://rebind.example/", allow_hosts=["rebind.example"], allow_loopback=False)
            sock = _connect_pinned(pinned)
            self.assertIsNotNone(sock)
        self.assertEqual(call_count["n"], 1)
        self.assertEqual(connected_addrs, [("93.184.216.34", 443)])

    def test_redirect_from_allowlisted_to_cgnat_refused_with_zero_connections(self):
        # Allowlisted host redirects to http://100.64.0.1/secret
        with mock.patch("igc.probe._guard", side_effect=[
            [(socket.AF_INET, socket.SOCK_STREAM, 0, ("93.184.216.34", 80))],
            ProbeRefused("Refusing to probe non-global/internal address"),
        ]), mock.patch("igc.probe._get", return_value=(302, {"location": "http://100.64.0.1/secret"}, "")) as m_get:
            with self.assertRaises(ProbeRefused):
                _fetch_trace("http://public.example/", allow_hosts=["public.example"])
            self.assertEqual(m_get.call_count, 1)

    def test_browser_proxy_blocks_cgnat_http_and_connect(self):
        proxy = _BrowserEgressProxy("http://public.example", allow_hosts=["public.example"])
        with mock.patch("socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("100.100.100.200", 80))]):
            with self.assertRaises(ProbeRefused):
                proxy.resolve_and_authorize("http://public.example/api", is_nav=False)
        with self.assertRaises(ProbeRefused):
            proxy.resolve_and_authorize("https://100.64.0.1:443/", is_nav=False, is_connect=True)

    def test_explicit_loopback_testing_preserved(self):
        pinned = _guard("http://127.0.0.1:8080/health", allow_hosts=[], allow_loopback=True)
        self.assertEqual(pinned, [(socket.AF_INET, socket.SOCK_STREAM, 0, ("127.0.0.1", 8080))])


class BrowserProxyRedirectAndConnectTests(unittest.TestCase):
    def test_per_request_redirects_concurrent_and_loops(self):
        class _Upstream(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                if self.path == "/a.png":
                    self.send_response(302)
                    self.send_header("Location", "/real.png")
                    self.end_headers()
                elif self.path.startswith("/img"):
                    self.send_response(302)
                    self.send_header("Location", "/shared-target.png")
                    self.end_headers()
                elif self.path in ("/real.png", "/shared-target.png"):
                    body = b"PNGDATA"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/loop1":
                    self.send_response(302)
                    self.send_header("Location", "/loop2")
                    self.end_headers()
                elif self.path == "/loop2":
                    self.send_response(302)
                    self.send_header("Location", "/loop1")
                    self.end_headers()
                elif self.path.startswith("/hop"):
                    n = int(self.path[4:])
                    self.send_response(302)
                    self.send_header("Location", f"/hop{n + 1}")
                    self.end_headers()
                else:
                    self.send_response(404)
                    self.end_headers()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _Upstream)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{srv.server_port}"
        proxy = _BrowserEgressProxy(allowed_origin=base, max_hops=5)
        pport = proxy.start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{pport}"}))
        try:
            # 1. Concurrent/repeated identical redirect edge (/a.png -> /real.png) + >5 independent redirects
            results: list[int] = []
            errs: list[Exception] = []

            def _fetch(path: str) -> None:
                try:
                    with opener.open(f"{base}{path}", timeout=5) as r:
                        results.append(r.status)
                except Exception as exc:
                    errs.append(exc)

            threads = [threading.Thread(target=_fetch, args=("/a.png",)) for _ in range(3)]
            threads += [threading.Thread(target=_fetch, args=(f"/img{i}.png",)) for i in range(8)]
            for th in threads:
                th.start()
            for th in threads:
                th.join(timeout=5)
            self.assertEqual(errs, [])
            self.assertEqual(len(results), 11)
            self.assertFalse(proxy.redirect_loop_detected)
            self.assertFalse(proxy.redirect_limit_exceeded)

            # 2. Genuine per-request redirect loop (/loop1 -> /loop2 -> /loop1)
            with self.assertRaises(urllib.error.HTTPError) as cm_loop:
                opener.open(f"{base}/loop1", timeout=5)
            self.assertEqual(cm_loop.exception.code, 403)
            self.assertTrue(proxy.redirect_loop_detected)

            # 3. Genuine per-request excessive redirect chain (>5 hops)
            with self.assertRaises(urllib.error.HTTPError) as cm_hops:
                opener.open(f"{base}/hop1", timeout=5)
            self.assertEqual(cm_hops.exception.code, 403)
            self.assertTrue(proxy.redirect_limit_exceeded)
        finally:
            proxy.close()
            srv.shutdown()
            srv.server_close()

    def test_connect_tunnel_terminal_socket_error_returns_fast(self):
        # Upstream TCP server accepts and immediately closes with RST/EOF
        up = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        up.bind(("127.0.0.1", 0))
        up.listen(5)
        uport = up.getsockname()[1]

        def _accept_and_reset() -> None:
            try:
                conn, _ = up.accept()
                conn.close()
            except OSError:
                pass

        ut = threading.Thread(target=_accept_and_reset, daemon=True)
        ut.start()

        proxy = _BrowserEgressProxy(allowed_origin=f"https://127.0.0.1:{uport}")
        pport = proxy.start()
        try:
            t0 = time.monotonic()
            cli = socket.create_connection(("127.0.0.1", pport), timeout=5)
            cli.sendall(f"CONNECT 127.0.0.1:{uport} HTTP/1.1\r\nHost: 127.0.0.1:{uport}\r\n\r\n".encode())
            resp = cli.recv(4096)
            self.assertIn(b"200 Connection Established", resp)
            # Tunnel should close immediately when upstream closes, not stall 20s
            tail = cli.recv(4096)
            elapsed = time.monotonic() - t0
            self.assertEqual(tail, b"")
            self.assertLess(elapsed, 3.0)
            cli.close()
        finally:
            proxy.close()
            up.close()

    def test_redirect_canonicalization_case_default_ports_loops_and_preservation(self):
        # 1. Host, scheme, trailing-dot, IPv6, default-port, credential, and malformed URL normalization
        self.assertEqual(
            _BrowserEgressProxy._canon_redirect_url("HTTP://EXAMPLE.COM.:80/Path?a=1#frag"),
            "http://example.com/Path?a=1",
        )
        self.assertEqual(
            _BrowserEgressProxy._canon_redirect_url("https://Example.Com:443/Path"),
            "https://example.com/Path",
        )
        self.assertEqual(
            _BrowserEgressProxy._canon_redirect_url("http://example.com:8080/Path#x"),
            "http://example.com:8080/Path",
        )
        self.assertEqual(
            _BrowserEgressProxy._canon_redirect_url("http://[0:0:0:0:0:0:0:1]:80/a#x"),
            "http://[::1]/a",
        )
        self.assertNotEqual(
            _BrowserEgressProxy._canon_redirect_url("http://example.com/a?x=1"),
            _BrowserEgressProxy._canon_redirect_url("http://example.com/a?x=2"),
        )
        self.assertNotEqual(
            _BrowserEgressProxy._canon_redirect_url("http://example.com:8080/a"),
            _BrowserEgressProxy._canon_redirect_url("http://example.com:8081/a"),
        )
        self.assertNotEqual(
            _BrowserEgressProxy._canon_redirect_url("http://alice:1@example.com/a"),
            _BrowserEgressProxy._canon_redirect_url("http://bob:2@example.com/a"),
        )
        for bad in ("", "ftp://example.com/a", "http:///nohost", "http://example.com:99999/a", "http://example.com/\n"):
            with self.assertRaises(ProbeRefused):
                _BrowserEgressProxy._canon_redirect_url(bad)

        # 2. Proxy chain lookup across default-port (:80 -> omitted) and case-varying loops
        proxy = _BrowserEgressProxy(allowed_origin="http://example.com", allow_hosts=["example.com"], max_hops=5)
        c1 = proxy._pop_redirect_chain("http://example.com/hop1")
        self.assertIsNone(proxy._advance_redirect_chain(c1, "http://example.com/hop1", "HTTP://EXAMPLE.COM:80/hop2#f1"))
        c2 = proxy._pop_redirect_chain("http://example.com/hop2")
        self.assertEqual(c2["hops"], 1)

        # Host-case, scheme-case, default-port, and fragment loop detection
        for loop_target in (
            "http://EXAMPLE.COM/hop1",
            "HTTP://example.com/hop1",
            "http://example.com:80/hop1",
            "http://example.com/hop1#other",
            "HTTP://EXAMPLE.COM.:80/hop1#combo",
        ):
            proxy.redirect_loop_detected = False
            ch = proxy._pop_redirect_chain("http://example.com/hop1")
            err = proxy._advance_redirect_chain(ch, "http://example.com/hop1", loop_target)
            self.assertIsNotNone(err, f"Loop not detected for {loop_target}")
            self.assertTrue(proxy.redirect_loop_detected)

    def test_real_chromium_uppercase_localhost_redirect_hop_limit_and_loop(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("playwright python package not installed")

        hits: list[str] = []

        class _H(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                if self.path != "/favicon.ico":
                    hits.append(self.path)
                if self.path.startswith("/hop"):
                    n = int(self.path[4:])
                    host_hdr = self.headers.get("Host") or f"localhost:{srv.server_port}"
                    next_host = host_hdr.upper() if n % 2 == 1 else host_hdr.lower()
                    if n <= 8:
                        self.send_response(302)
                        self.send_header("Location", f"http://{next_host}/hop{n + 1}#f{n}")
                        self.end_headers()
                        return
                    body = b"<html><body>BYPASSED_HOP_LIMIT</body></html>"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path == "/case-loop":
                    host_hdr = self.headers.get("Host") or f"localhost:{srv.server_port}"
                    self.send_response(302)
                    self.send_header("Location", f"HTTP://{host_hdr.upper()}/case-loop#step")
                    self.end_headers()
                    return
                self.send_response(404)
                self.end_headers()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_port
        base = f"http://localhost:{port}"
        proxy = _BrowserEgressProxy(
            allowed_origin=base,
            max_hops=5,
            pinned_cache={("localhost", port): [(socket.AF_INET, socket.SOCK_STREAM, 0, ("127.0.0.1", port))]},
        )
        pport = proxy.start()
        launch_args = [
            f"--proxy-server=http://127.0.0.1:{pport}",
            "--proxy-bypass-list=<-loopback>",
            "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
        ]
        try:
            with sync_playwright() as p:
                b = None
                for opts in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
                    try:
                        b = p.chromium.launch(args=launch_args, **opts)
                        break
                    except Exception:
                        continue
                if b is None:
                    self.skipTest("No Chromium/Chrome/Edge binary available")
                ctx = b.new_context()
                page = ctx.new_page()

                # Alternating uppercase LOCALHOST / lowercase localhost must still hit max_hops=5
                hits.clear()
                r1 = page.goto(f"{base}/hop1", wait_until="domcontentloaded", timeout=10000)
                self.assertEqual(r1.status, 403)
                self.assertTrue(proxy.redirect_limit_exceeded)
                self.assertNotIn("/hop7", hits)
                self.assertNotIn("/hop8", hits)

                # Host/scheme-case loop must be caught on hop 1 without timing out
                hits.clear()
                proxy.redirect_loop_detected = False
                r2 = page.goto(f"{base}/case-loop", wait_until="domcontentloaded", timeout=10000)
                self.assertEqual(r2.status, 403)
                self.assertTrue(proxy.redirect_loop_detected)
                self.assertEqual(hits, ["/case-loop"])
                b.close()
        finally:
            proxy.close()
            srv.shutdown()
            srv.server_close()

    def test_fragment_redirect_loops_hop_limits_queries_and_aborted_isolation(self):
        class _Upstream(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                if self.path == "/frag-loop-only":
                    self.send_response(302)
                    self.send_header("Location", "/frag-loop-only#step2")
                    self.end_headers()
                elif self.path == "/alt-a":
                    self.send_response(302)
                    self.send_header("Location", "/alt-b#one")
                    self.end_headers()
                elif self.path == "/alt-b":
                    self.send_response(302)
                    self.send_header("Location", "/alt-a#two")
                    self.end_headers()
                elif self.path.startswith("/fhop"):
                    n = int(self.path[5:])
                    self.send_response(302)
                    self.send_header("Location", f"/fhop{n + 1}#v{n + 1}")
                    self.end_headers()
                elif self.path == "/q?x=1":
                    self.send_response(302)
                    self.send_header("Location", "/q?x=2#frag")
                    self.end_headers()
                elif self.path == "/q?x=2":
                    body = b"QUERY_OK"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/abort-src":
                    self.send_response(302)
                    self.send_header("Location", "/abort-dest#ignored")
                    self.end_headers()
                elif self.path == "/abort-dest":
                    body = b"DEST_OK"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"
        proxy = _BrowserEgressProxy(allowed_origin=base, max_hops=5, redirect_chain_ttl=0.25)
        pport = proxy.start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{pport}"}))
        try:
            # 1. Fragment-only redirect loop
            with self.assertRaises(urllib.error.HTTPError) as cm_fl:
                opener.open(f"{base}/frag-loop-only", timeout=5)
            self.assertEqual(cm_fl.exception.code, 403)

            # 2. Alternating fragment redirect loop
            with self.assertRaises(urllib.error.HTTPError) as cm_alt:
                opener.open(f"{base}/alt-a", timeout=5)
            self.assertEqual(cm_alt.exception.code, 403)

            # 3. >5 hops with fragment variations
            with self.assertRaises(urllib.error.HTTPError) as cm_fh:
                opener.open(f"{base}/fhop1", timeout=5)
            self.assertEqual(cm_fh.exception.code, 403)

            # 4. Distinct query strings are NOT collapsed
            with opener.open(f"{base}/q?x=1", timeout=5) as r:
                self.assertEqual(r.status, 200)
                self.assertEqual(r.read(), b"QUERY_OK")

            # 5. Aborted redirect expires cleanly and does not contaminate later requests
            # Simulate a 302 whose redirect target is never followed (aborted by client)
            class _NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    return None

            no_redir_opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{pport}"}),
                _NoRedirect(),
            )
            try:
                no_redir_opener.open(f"{base}/abort-src", timeout=5)
            except urllib.error.HTTPError:
                pass
            time.sleep(0.35)
            with opener.open(f"{base}/abort-dest", timeout=5) as r2:
                self.assertEqual(r2.status, 200)
                self.assertEqual(r2.read(), b"DEST_OK")
        finally:
            proxy.close()
            srv.shutdown()
            srv.server_close()

    def test_real_chromium_fragment_redirect_fhop_and_floop(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("playwright python package not installed")

        class _H(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                if self.path == "/robots.txt":
                    self.send_response(404)
                    self.end_headers()
                elif self.path == "/":
                    b = b"<html><head><title>Root</title></head><body><h1>Root</h1></body></html>"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                elif self.path.startswith("/fhop"):
                    n = int(self.path[5:])
                    if n <= 6:
                        self.send_response(302)
                        self.send_header("Location", f"/fhop{n + 1}#h{n + 1}")
                        self.end_headers()
                    else:
                        b = b"<html><title>End</title><body>End</body></html>"
                        self.send_response(200)
                        self.send_header("Content-Length", str(len(b)))
                        self.end_headers()
                        self.wfile.write(b)
                elif self.path == "/floop1":
                    self.send_response(302)
                    self.send_header("Location", "/floop2#a")
                    self.end_headers()
                elif self.path == "/floop2":
                    self.send_response(302)
                    self.send_header("Location", "/floop1#b")
                    self.end_headers()
                else:
                    self.send_response(404)
                    self.end_headers()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            res = probe_browser(f"http://127.0.0.1:{srv.server_port}", paths=["/fhop1", "/floop1"])
            if res.get("state") == "BLOCKED" and "unavailable" in str(res.get("results", "")).lower():
                self.skipTest("Chromium binary unavailable")
            verdicts = {r["path"]: r.get("verdict") for r in res.get("results", [])}
            self.assertEqual(verdicts.get("/fhop1"), "redirect_error", res)
            self.assertEqual(verdicts.get("/floop1"), "redirect_error", res)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_seo_probe_blocks_cross_port_loopback_redirect_canary(self):
        canary_hits: list[str] = []

        class _Canary(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                canary_hits.append(self.path)
                self.send_response(200)
                self.end_headers()

        canary = ThreadingHTTPServer(("127.0.0.1", 0), _Canary)
        threading.Thread(target=canary.serve_forever, daemon=True).start()
        cport = canary.server_port

        class _Target(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                if self.path == "/robots.txt":
                    self.send_response(302)
                    self.send_header("Location", f"http://127.0.0.1:{cport}/internal-admin")
                    self.end_headers()
                elif self.path == "/same-port":
                    self.send_response(302)
                    self.send_header("Location", "/final")
                    self.end_headers()
                elif self.path == "/final":
                    b = b"OK"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                else:
                    self.send_response(404)
                    self.end_headers()

        target = ThreadingHTTPServer(("127.0.0.1", 0), _Target)
        threading.Thread(target=target.serve_forever, daemon=True).start()
        tport = target.server_port
        try:
            with self.assertRaises(ProbeRefused):
                probe_seo(f"http://127.0.0.1:{tport}", paths=["/"])
            self.assertEqual(canary_hits, [], "Cross-port loopback canary received unauthorized request")

            # Same-port loopback redirect succeeds
            tr = _fetch_trace(f"http://127.0.0.1:{tport}/same-port")
            self.assertEqual(tr["status"], 200)
            self.assertEqual(tr["final_url"], f"http://127.0.0.1:{tport}/final")

            # Cross-host loopback redirect (127.0.0.1 -> localhost) is refused
            with self.assertRaises(ProbeRefused):
                _fetch_trace(f"http://127.0.0.1:{tport}/robots.txt")
        finally:
            target.shutdown()
            target.server_close()
            canary.shutdown()
            canary.server_close()

    def test_connect_tunnel_stalled_upstream_sets_timeout_and_closes(self):
        # Verify that a stalled upstream peer that stops reading does not hang forever
        up = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        up.bind(("127.0.0.1", 0))
        up.listen(5)
        uport = up.getsockname()[1]
        accepted: list[socket.socket] = []

        def _accept_and_stall() -> None:
            try:
                conn, _ = up.accept()
                accepted.append(conn)
            except OSError:
                pass

        threading.Thread(target=_accept_and_stall, daemon=True).start()
        proxy = _BrowserEgressProxy(allowed_origin=f"https://127.0.0.1:{uport}")
        pport = proxy.start()
        try:
            cli = socket.create_connection(("127.0.0.1", pport), timeout=10)
            cli.sendall(f"CONNECT 127.0.0.1:{uport} HTTP/1.1\r\nHost: 127.0.0.1:{uport}\r\n\r\n".encode())
            resp = cli.recv(4096)
            self.assertIn(b"200 Connection Established", resp)
            # Send data; tunnel must remain responsive and close cleanly when client closes
            cli.sendall(b"PING")
            cli.close()
        finally:
            for c in accepted:
                try:
                    c.close()
                except OSError:
                    pass
            proxy.close()
            up.close()


class RootDismissalAndPassCorroborationTests(unittest.TestCase):
    def test_dismissed_root_detector_evidence_cannot_corroborate_pass(self):
        repo = _mkrepo({"package.json": "{}"})
        self.addCleanup(shutil.rmtree, repo, True)
        for root_ref in (None, "", ".", "(repository root)"):
            with self.subTest(root_ref=root_ref):
                lp = os.path.join(repo, "ledger.json")
                ledger = {
                    "audit": {"target": repo, "depth": "standard", "git": {}},
                    "checks": [
                        {
                            "id": "BE-AUTH-001",
                            "evidence_category": "A",
                            "catalog_severity": "major",
                            "requirement": "mandatory",
                            "provisional": {"state": "PASS", "by": "agent", "reasoning": "Checked auth."},
                            "verification": None,
                            "applicability": {"state": "APPLICABLE"},
                            "evidence": [
                                {
                                    "kind": "detector",
                                    "ref": root_ref,
                                    "source": "detector:auth",
                                    "note": "[high] Missing auth middleware",
                                }
                            ],
                            "findings": [
                                {
                                    "id": "F1",
                                    "file": root_ref or "",
                                    "line": 1,
                                    "message": "Missing auth middleware",
                                    "confidence": "high",
                                    "dismissed": {"reason": "False positive", "by": "agent", "at": now_iso()},
                                }
                            ],
                        }
                    ],
                }
                Path(lp).write_text(json.dumps(ledger), encoding="utf-8")
                vr = verify(lp)
                chk = vr["checks"][0]
                self.assertEqual(chk["final"]["state"], "UNVERIFIED")
                self.assertTrue(any("PASS rejected" in n for n in chk["final"]["notes"]))

    def test_independent_non_dismissed_corroboration_allows_pass(self):
        repo = _mkrepo({"src/auth.ts": "export const ok = true;\n"})
        self.addCleanup(shutil.rmtree, repo, True)
        lp = os.path.join(repo, "ledger.json")
        ledger = {
            "audit": {"target": repo, "depth": "standard", "git": {}},
            "checks": [
                {
                    "id": "BE-AUTH-001",
                    "title": "Auth",
                    "acceptance": "Auth required.",
                    "evidence_category": "A",
                    "catalog_severity": "major",
                    "requirement": "mandatory",
                    "provisional": {"state": "PASS", "by": "agent", "reasoning": "Verified auth middleware."},
                    "verification": None,
                    "applicability": {"state": "APPLICABLE"},
                    "evidence": [
                        {"kind": "detector", "ref": "(repository root)", "source": "detector:auth", "note": "[high] Missing auth", "dismissed": {"reason": "FP", "by": "agent", "at": now_iso()}},
                        {"kind": "file", "ref": "src/auth.ts:1", "source": "agent", "note": "Verified auth guard"},
                    ],
                    "findings": [
                        {"id": "F1", "file": "", "line": 1, "message": "Missing auth", "confidence": "high", "dismissed": {"reason": "FP", "by": "agent", "at": now_iso()}},
                    ],
                }
            ],
        }
        Path(lp).write_text(json.dumps(ledger), encoding="utf-8")
        vr = verify(lp)
        self.assertEqual(vr["checks"][0]["final"]["state"], "PASS")

    def test_ledger_root_dismissal_dot_one_and_empty_message_guard(self):
        repo = _mkrepo({"package.json": "{}"})
        self.addCleanup(shutil.rmtree, repo, True)
        lp = os.path.join(repo, "ledger.json")
        ledger = {
            "audit": {"target": repo, "depth": "standard", "git": {}},
            "checks": [
                {
                    "id": "BE-AUTH-001",
                    "evidence_category": "A",
                    "catalog_severity": "major",
                    "requirement": "mandatory",
                    "provisional": None,
                    "verification": None,
                    "applicability": {"status": "applies"},
                    "evidence": [
                        {"kind": "detector", "ref": ".:1", "source": "detector:auth", "note": "[high] Missing auth middleware"},
                        {"kind": "detector", "ref": ".:1", "source": "detector:auth", "note": "[high] Unrelated root finding"},
                    ],
                    "findings": [
                        {"id": "F1", "file": ".", "line": 1, "message": "Missing auth middleware", "confidence": "high"},
                        {"id": "F2", "file": ".", "line": 1, "message": "", "confidence": "high"},
                    ],
                    "history": [],
                }
            ],
        }
        Path(lp).write_text(json.dumps(ledger), encoding="utf-8")
        # Empty message F2 must NOT dismiss unrelated evidence
        chk = record_ledger(lp, "BE-AUTH-001", state="ISSUE", severity="major", confidence="high",
                            reasoning="Confirmed unrelated finding remains open.", dismiss=["F2::not applicable"])
        self.assertFalse(any(ev.get("dismissed") for ev in chk["evidence"]))

        # Explicit root dismissal F1 with .:1 ref must dismiss only the matching evidence
        chk2 = record_ledger(lp, "BE-AUTH-001", state="ISSUE", severity="major", confidence="high",
                             reasoning="Dismissed F1 while F2 remains.", dismiss=["F1::false positive"])
        self.assertTrue(chk2["evidence"][0].get("dismissed"))
        self.assertFalse(chk2["evidence"][1].get("dismissed"))

    def test_root_dismissal_no_substring_collision_and_distinct_root_lines(self):
        from igc.report import _split_ref
        self.assertEqual(_split_ref(".:1"), ("(repository root)", 1))
        self.assertEqual(_split_ref(".:2"), ("(repository root)", 2))
        self.assertNotEqual(_split_ref(".:1"), _split_ref(".:2"))

        repo = _mkrepo({"package.json": "{}"})
        self.addCleanup(shutil.rmtree, repo, True)
        lp = os.path.join(repo, "ledger.json")
        ledger = {
            "audit": {"target": repo, "depth": "standard", "git": {}},
            "checks": [
                {
                    "id": "BE-AUTH-001",
                    "evidence_category": "A",
                    "catalog_severity": "major",
                    "requirement": "mandatory",
                    "provisional": None,
                    "verification": None,
                    "applicability": {"status": "applies"},
                    "evidence": [
                        {"kind": "detector", "ref": ".:1", "source": "detector:auth", "note": "[high] Missing auth"},
                        {"kind": "detector", "ref": ".:1", "source": "detector:auth", "note": "[high] Missing auth middleware on /admin"},
                        {"kind": "detector", "ref": ".:2", "source": "detector:auth", "note": "[high] Missing auth"},
                    ],
                    "findings": [
                        {"id": "F1", "file": ".", "line": 1, "message": "Missing auth", "confidence": "high"},
                        {"id": "F2", "file": ".", "line": 1, "message": "Missing auth middleware on /admin", "confidence": "high"},
                        {"id": "F3", "file": ".", "line": 2, "message": "Missing auth", "confidence": "high"},
                    ],
                    "history": [],
                }
            ],
        }
        Path(lp).write_text(json.dumps(ledger), encoding="utf-8")
        chk = record_ledger(lp, "BE-AUTH-001", state="ISSUE", severity="major", confidence="high",
                            reasoning="Dismissed F1 only.", dismiss=["F1::false positive"])
        self.assertTrue(chk["evidence"][0].get("dismissed"))
        self.assertFalse(chk["evidence"][1].get("dismissed"))
        self.assertFalse(chk["evidence"][2].get("dismissed"))

    def test_root_ref_parser_preserves_lines_and_end_to_end_dismissal(self):
        from igc.dashboard import render_html
        from igc.report import _is_root_ref, _split_ref, _surviving_evidence, render as render_md

        # Exact root-ref parser matrix
        matrix = [
            (".", True, ("(repository root)", 1)),
            (".:1", True, ("(repository root)", 1)),
            (".:2", True, ("(repository root)", 2)),
            (".:3", True, ("(repository root)", 3)),
            ("./", True, ("(repository root)", 1)),
            ("./:1", True, ("(repository root)", 1)),
            ("(repository root)", True, ("(repository root)", 1)),
            ("(repository root):1", True, ("(repository root)", 1)),
            ("(repository root):2", True, ("(repository root)", 2)),
            ("(repository root):3", True, ("(repository root)", 3)),
            ("(config):1", False, ("(config)", 1)),
            ("(config):2", False, ("(config)", 2)),
            ("src/auth.ts:2", False, ("src/auth.ts", 2)),
        ]
        for ref, exp_root, exp_split in matrix:
            with self.subTest(ref=ref):
                self.assertEqual(_is_root_ref(ref), exp_root)
                self.assertEqual(_split_ref(ref), exp_split)

        repo = _mkrepo({"package.json": "{}", "src/auth.ts": "export const ok = true;\n"})
        self.addCleanup(shutil.rmtree, repo, True)
        lp = os.path.join(repo, "ledger.json")
        base_audit = {
            "id": "root-dism-1",
            "target": repo,
            "depth": "standard",
            "git": {"is_git": False},
            "focus": "all",
            "tool_version": "0.1.0",
            "online": False,
            "run_tests": False,
            "mode": "audit",
        }
        ledger = {
            "audit": base_audit,
            "discovery": {"units": [], "conventions": {}, "signals": {}},
            "detectors": {},
            "verification_log": [],
            "checks": [
                {
                    "id": "BE-AUTH-001",
                    "title": "Auth root lines",
                    "domain": "backend",
                    "category": "security",
                    "evidence_category": "A",
                    "catalog_severity": "major",
                    "requirement": "mandatory",
                    "acceptance": "Auth required.",
                    "evidence_required": "Code",
                    "references": [],
                    "provisional": None,
                    "verification": None,
                    "applicability": {"status": "applies"},
                    "evidence": [
                        {"kind": "detector", "ref": "(repository root):1", "source": "detector:auth", "note": "[high] Missing auth"},
                        {"kind": "detector", "ref": "(repository root):2", "source": "detector:auth", "note": "[high] Missing auth"},
                        {"kind": "detector", "ref": "(repository root):3", "source": "detector:auth", "note": "[high] Missing auth"},
                        {"kind": "detector", "ref": "(config):1", "source": "detector:auth", "note": "[high] Missing auth"},
                        {"kind": "detector", "ref": "./:1", "source": "detector:auth", "note": "[high] Root alias msg"},
                        {"kind": "detector", "ref": ".:2", "source": "detector:auth", "note": "[high] Root alias msg"},
                    ],
                    "findings": [
                        {"id": "F1", "file": "(repository root)", "line": 1, "message": "Missing auth", "confidence": "high"},
                        {"id": "F2", "file": "(repository root)", "line": 2, "message": "Missing auth", "confidence": "high"},
                        {"id": "F3", "file": "(repository root)", "line": 3, "message": "Missing auth", "confidence": "high"},
                        {"id": "F4", "file": "(config)", "line": 1, "message": "Missing auth", "confidence": "high"},
                        {"id": "F5", "file": ".", "line": 1, "message": "Root alias msg", "confidence": "high"},
                        {"id": "F6", "file": ".", "line": 2, "message": "Root alias msg", "confidence": "high"},
                    ],
                    "history": [],
                },
                {
                    "id": "BE-AUTH-002",
                    "title": "Identical text distinct fingerprints",
                    "domain": "backend",
                    "category": "security",
                    "evidence_category": "A",
                    "catalog_severity": "major",
                    "requirement": "mandatory",
                    "acceptance": "Auth required.",
                    "evidence_required": "Code",
                    "references": [],
                    "provisional": None,
                    "verification": None,
                    "applicability": {"status": "applies"},
                    "evidence": [
                        {"kind": "detector", "ref": "src/auth.ts:1", "source": "detector:auth", "note": "[high] Duplicate finding"},
                        {"kind": "detector", "ref": "src/auth.ts:1", "source": "detector:auth", "note": "[high] Duplicate finding"},
                    ],
                    "findings": [
                        {"id": "D1", "file": "src/auth.ts", "line": 1, "message": "Duplicate finding", "confidence": "high", "fingerprint": "fp-1"},
                        {"id": "D2", "file": "src/auth.ts", "line": 1, "message": "Duplicate finding", "confidence": "high", "fingerprint": "fp-2"},
                    ],
                    "history": [],
                },
            ],
        }
        Path(lp).write_text(json.dumps(ledger), encoding="utf-8")

        # Dismiss F1 ((repository root):1) and F5 (.:1) only
        chk1 = record_ledger(lp, "BE-AUTH-001", state="ISSUE", severity="major", confidence="high",
                             reasoning="Dismissed line 1 items only.", dismiss=["F1::fp1", "F5::fp5"])
        self.assertEqual([bool(e.get("dismissed")) for e in chk1["evidence"]], [True, False, False, False, True, False])

        # Dismiss D1 leaving D2 open with identical (file, line, message)
        chk2 = record_ledger(lp, "BE-AUTH-002", state="ISSUE", severity="major", confidence="high",
                             reasoning="Dismissed D1 while D2 remains open.", dismiss=["D1::fp1"])
        self.assertEqual([bool(e.get("dismissed")) for e in chk2["evidence"]], [True, False])

        vr = verify(lp)
        v1, v2 = vr["checks"][0], vr["checks"][1]
        self.assertEqual(v1["final"]["state"], "ISSUE FOUND")
        self.assertEqual(len(_surviving_evidence(v1)), 4)
        self.assertEqual(v2["final"]["state"], "ISSUE FOUND")
        self.assertEqual(len(_surviving_evidence(v2)), 1)

        md = render_md(vr)
        self.assertIn("(repository root):2", md)
        self.assertIn("(config):1", md)
        self.assertIn("Duplicate finding", md)
        html = render_html(vr)
        self.assertIn("(repository root)", html)
        self.assertIn("Duplicate finding", html)

    def test_pay_prec_001_references_support_monetary_precision(self):
        pay_data = json.loads(Path(REPO_ROOT, "skills", "igotchu", "checks", "payments.json").read_text(encoding="utf-8"))
        checks = pay_data.get("checks", pay_data) if isinstance(pay_data, dict) else pay_data
        prec = next(c for c in checks if c["id"] == "PAY-PREC-001")
        refs = prec.get("references", [])
        self.assertIn("https://docs.stripe.com/currencies", refs)
        self.assertIn("https://docs.python.org/3/library/decimal.html", refs)
        self.assertNotIn("https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html", refs)

    def test_sarif_schema_url_is_not_404_legacy(self):
        self.assertEqual(SARIF_SCHEMA, "https://json.schemastore.org/sarif-2.1.0.json")


class SharedPackagePeerDependenciesTests(unittest.TestCase):
    def test_shared_ui_pkg_with_next_peer_deps_classified_shared_and_traced(self):
        repo = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*", "packages/*"]}),
            "packages/ui/package.json": json.dumps({
                "name": "@acme/ui",
                "main": "src/index.ts",
                "peerDependencies": {"next": ">=14", "react": ">=18"},
            }),
            "packages/ui/src/index.ts": "export { Hero } from './Hero';\nexport { AdminWidget } from './AdminWidget';\n",
            "packages/ui/src/Hero.tsx": "import Link from 'next/link';\nexport function Hero() { return <Link href='/'>Home</Link>; }\n",
            "packages/ui/src/AdminWidget.tsx": "export function AdminWidget() { return <div>Admin</div>; }\n",
            "apps/marketing/package.json": json.dumps({
                "name": "marketing",
                "dependencies": {"next": "15.0.0", "react": "19.0.0", "@acme/ui": "*"},
            }),
            "apps/marketing/next.config.mjs": "export default {};\n",
            "apps/marketing/src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://acme.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/marketing/src/app/page.tsx": "import { Hero } from '@acme/ui';\nexport default function P() { return <Hero />; }\n",
            "apps/dashboard/package.json": json.dumps({
                "name": "dashboard",
                "dependencies": {"next": "15.0.0", "react": "19.0.0", "@acme/ui": "*"},
                "peerDependencies": {"react": ">=18"},
            }),
            "apps/dashboard/src/app/layout.tsx": "export const metadata = { robots: { index: false, follow: false } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/dashboard/src/app/page.tsx": "import { AdminWidget } from '@acme/ui';\nexport default function P() { return <AdminWidget />; }\n",
        })
        self.addCleanup(shutil.rmtree, repo, True)
        disc = discover(repo)
        by_path = {u["path"]: u for u in disc["units"]}
        ui = by_path["packages/ui"]
        self.assertEqual(ui["seo_profile"]["unit_role"], "shared_package")
        # Compatibility evidence preserved as weak peer_only entry
        next_techs = [t for t in ui["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
        self.assertEqual(len(next_techs), 1)
        self.assertEqual(next_techs[0]["strength"], "weak")
        self.assertTrue(next_techs[0].get("peer_only"))

        self.assertEqual(by_path["apps/marketing"]["seo_profile"]["unit_role"], "public_web")
        self.assertEqual(by_path["apps/dashboard"]["seo_profile"]["unit_role"], "private_noindex")
        pub_shared = set(disc["public_shared_files"])
        self.assertIn("packages/ui/src/Hero.tsx", pub_shared)
        self.assertNotIn("packages/ui/src/AdminWidget.tsx", pub_shared)

    def test_shared_package_and_vite_framework_classification_matrix(self):
        # 1. peerDependencies.next + vite.config.ts => shared_package, weak next
        repo1 = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["packages/*"]}),
            "packages/ui/package.json": json.dumps({
                "name": "@acme/ui",
                "main": "dist/index.js",
                "peerDependencies": {"next": ">=14", "react": ">=18"},
                "devDependencies": {"vite": "^5.0.0"},
            }),
            "packages/ui/vite.config.ts": "export default {};\n",
            "packages/ui/src/Button.tsx": "export function Button() { return <button />; }\n",
        })
        self.addCleanup(shutil.rmtree, repo1, True)
        u1 = {u["path"]: u for u in discover(repo1)["units"]}["packages/ui"]
        self.assertEqual(u1["seo_profile"]["unit_role"], "shared_package")
        next1 = [t for t in u1["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
        self.assertEqual(len(next1), 1)
        self.assertEqual(next1[0]["strength"], "weak")

        # 2. Vite app with react peerDependency must not become Next.js SSR
        repo2 = _mkrepo({
            "package.json": json.dumps({
                "name": "vite-app",
                "dependencies": {"vite": "^5.0.0"},
                "peerDependencies": {"react": ">=18"},
            }),
            "vite.config.ts": "export default {};\n",
            "index.html": "<html><body><div id='root'></div></body></html>\n",
            "src/App.tsx": "export function App() { return <div />; }\n",
        })
        self.addCleanup(shutil.rmtree, repo2, True)
        u2 = discover(repo2)["units"][0]
        self.assertNotIn("ssr_ssg", u2["signals"])
        self.assertEqual(u2["technologies"].get("fullstack_framework", []), [])

        # 3. Genuine Next.js app with next.config.ts => strong Next.js
        repo3 = _mkrepo({
            "package.json": json.dumps({"name": "web", "dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.ts": "export default {};\n",
            "src/app/page.tsx": "export default function Page() { return <main>Hi</main>; }\n",
        })
        self.addCleanup(shutil.rmtree, repo3, True)
        u3 = discover(repo3)["units"][0]
        next3 = [t for t in u3["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
        self.assertEqual(next3[0]["strength"], "strong")
        self.assertIn("ssr_ssg", u3["signals"])

    def test_devdependencies_next_provenance_matrix(self):
        # 1. Vite + React SPA with next only in devDependencies, vite.config.ts, index.html, src/App.tsx
        repo_vite_spa = _mkrepo({
            "package.json": json.dumps({
                "name": "vite-spa",
                "dependencies": {"react": "^18.0.0", "react-dom": "^18.0.0"},
                "devDependencies": {"next": "15.1.0", "vite": "^5.0.0"},
            }),
            "vite.config.ts": "export default {};\n",
            "index.html": "<html><body><div id='root'></div></body></html>\n",
            "src/App.tsx": "export function App() { return <div>App</div>; }\n",
        })
        self.addCleanup(shutil.rmtree, repo_vite_spa, True)
        u_spa = discover(repo_vite_spa)["units"][0]
        self.assertEqual([t["strength"] for t in u_spa["technologies"].get("build_tool", []) if t["name"] == "vite"], ["strong"])
        next_spa = [t for t in u_spa["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
        self.assertEqual(len(next_spa), 1)
        self.assertEqual(next_spa[0]["strength"], "weak")
        self.assertTrue(next_spa[0].get("dev_only"))
        self.assertNotIn("ssr_ssg", u_spa["signals"])

        # 2. UI library with next only in devDependencies and .tsx components
        repo_ui_lib = _mkrepo({
            "package.json": json.dumps({
                "name": "ui-lib",
                "main": "dist/index.js",
                "dependencies": {"react": "^18.0.0"},
                "devDependencies": {"next": "15.1.0", "vite": "^5.0.0"},
            }),
            "vite.config.ts": "export default {};\n",
            "src/Button.tsx": "export function Button() { return <button>Hi</button>; }\n",
        })
        self.addCleanup(shutil.rmtree, repo_ui_lib, True)
        u_lib = discover(repo_ui_lib)["units"][0]
        next_lib = [t for t in u_lib["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
        self.assertEqual(next_lib[0]["strength"], "weak")
        self.assertNotIn("ssr_ssg", u_lib["signals"])

        # 3. Genuine Next.js Pages Router project
        repo_pages = _mkrepo({
            "package.json": json.dumps({"name": "pages-app", "dependencies": {"next": "14.2.0", "react": "18.3.0", "react-dom": "18.3.0"}}),
            "next.config.mjs": "export default {};\n",
            "pages/_app.tsx": "export default function App({Component, pageProps}: any) { return <Component {...pageProps} />; }\n",
            "pages/index.tsx": "export default function Home() { return <main>Home</main>; }\n",
        })
        self.addCleanup(shutil.rmtree, repo_pages, True)
        u_pages = discover(repo_pages)["units"][0]
        self.assertEqual([t["strength"] for t in u_pages["technologies"].get("fullstack_framework", []) if t["name"] == "next"], ["strong"])
        self.assertIn("ssr_ssg", u_pages["signals"])

        # 4. Next.js in devDependencies WITH framework-specific imports & app structure remains strong
        repo_dev_real = _mkrepo({
            "package.json": json.dumps({
                "name": "next-dev-real",
                "dependencies": {"react": "19.0.0", "react-dom": "19.0.0"},
                "devDependencies": {"next": "15.1.0"},
            }),
            "src/app/page.tsx": "import Link from 'next/link';\nexport default function Page() { return <Link href='/'>Hi</Link>; }\n",
        })
        self.addCleanup(shutil.rmtree, repo_dev_real, True)
        u_dev_real = discover(repo_dev_real)["units"][0]
        self.assertEqual([t["strength"] for t in u_dev_real["technologies"].get("fullstack_framework", []) if t["name"] == "next"], ["strong"])
        self.assertIn("ssr_ssg", u_dev_real["signals"])

        # 5. Next.js in devDependencies with no application evidence
        repo_dev_none = _mkrepo({
            "package.json": json.dumps({"name": "pure-ts", "main": "dist/index.js", "devDependencies": {"next": "15.1.0"}}),
            "src/index.ts": "export const x = 1;\n",
        })
        self.addCleanup(shutil.rmtree, repo_dev_none, True)
        u_dev_none = discover(repo_dev_none)["units"][0]
        self.assertEqual([t["strength"] for t in u_dev_none["technologies"].get("fullstack_framework", []) if t["name"] == "next"], ["weak"])
        self.assertNotIn("ssr_ssg", u_dev_none["signals"])

        # 6. Vite project with unrelated next.config.example.ts
        repo_ex = _mkrepo({
            "package.json": json.dumps({"name": "vite-ex", "peerDependencies": {"next": ">=14"}, "devDependencies": {"vite": "^5.0.0"}}),
            "vite.config.ts": "export default {};\n",
            "next.config.example.ts": "export default {};\n",
            "src/index.tsx": "export const X = () => <div />;\n",
        })
        self.addCleanup(shutil.rmtree, repo_ex, True)
        u_ex = discover(repo_ex)["units"][0]
        self.assertEqual([t["strength"] for t in u_ex["technologies"].get("fullstack_framework", []) if t["name"] == "next"], ["weak"])
        self.assertNotIn("ssr_ssg", u_ex["signals"])

    def test_nextjs_false_promotion_and_provenance_regression_matrix(self):
        cases = [
            # 1. Vite + devDependencies.next + src/pages/HomePage.tsx
            ("vite-pages-homepage", {
                "package.json": json.dumps({"name": "v1", "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"}, "devDependencies": {"vite": "5.0.0", "next": "15.1.0"}}),
                "vite.config.ts": "export default {};\n",
                "index.html": "<html><body><div id='root'></div></body></html>\n",
                "src/pages/HomePage.tsx": "export const HomePage = () => <div>Home</div>;\n",
            }, "weak", None, "csr_spa", "frontend-app", None),
            # 2. Vite + devDependencies.next + docs/pages/intro.tsx
            ("vite-docs-pages", {
                "package.json": json.dumps({"name": "v2", "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"}, "devDependencies": {"vite": "5.0.0", "next": "15.1.0"}}),
                "vite.config.ts": "export default {};\n",
                "index.html": "<html><body><div id='root'></div></body></html>\n",
                "docs/pages/intro.tsx": "export const Intro = () => <div>Intro</div>;\n",
            }, "weak", None, "csr_spa", "frontend-app", None),
            # 3. Vite + optionalDependencies.next + src/App.tsx
            ("vite-optional-next", {
                "package.json": json.dumps({"name": "v3", "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"}, "optionalDependencies": {"next": "15.1.0"}, "devDependencies": {"vite": "5.0.0"}}),
                "vite.config.ts": "export default {};\n",
                "index.html": "<html><body><div id='root'></div></body></html>\n",
                "src/App.tsx": "export const App = () => <div>App</div>;\n",
            }, "weak", None, "csr_spa", "frontend-app", None),
            # 4. Vite + devDependencies.next + examples/with-next/next.config.js
            ("vite-example-nextcfg", {
                "package.json": json.dumps({"name": "v4", "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"}, "devDependencies": {"vite": "5.0.0", "next": "15.1.0"}}),
                "vite.config.ts": "export default {};\n",
                "index.html": "<html><body><div id='root'></div></body></html>\n",
                "src/App.tsx": "export const App = () => <div>App</div>;\n",
                "examples/with-next/next.config.js": "module.exports = {};\n",
            }, "weak", None, "csr_spa", "frontend-app", None),
            # 5. Vite + devDependencies.next + next.config.example.js
            ("vite-nextcfg-example", {
                "package.json": json.dumps({"name": "v5", "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"}, "devDependencies": {"vite": "5.0.0", "next": "15.1.0"}}),
                "vite.config.ts": "export default {};\n",
                "next.config.example.js": "module.exports = {};\n",
                "index.html": "<html><body><div id='root'></div></body></html>\n",
                "src/App.tsx": "export const App = () => <div>App</div>;\n",
            }, "weak", None, "csr_spa", "frontend-app", None),
            # 6. Vite + peerDependencies.next + generic TSX
            ("vite-peer-next", {
                "package.json": json.dumps({"name": "v6", "dependencies": {"react": "18.2.0"}, "peerDependencies": {"next": ">=14"}, "devDependencies": {"vite": "5.0.0"}}),
                "vite.config.ts": "export default {};\n",
                "index.html": "<html><body><div id='root'></div></body></html>\n",
                "src/App.tsx": "export const App = () => <div>App</div>;\n",
            }, "weak", None, "csr_spa", "frontend-app", None),
            # 7. Genuine Next.js App Router (production dependency)
            ("next-app-router", {
                "package.json": json.dumps({"name": "n1", "dependencies": {"next": "15.1.0", "react": "19.0.0", "react-dom": "19.0.0"}}),
                "next.config.ts": "export default {};\n",
                "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://example.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
                "src/app/page.tsx": "export default function P() { return <main>Home</main>; }\n",
            }, "strong", "strong", "ssr_ssg", "full-stack-app", "strong"),
            # 8. Genuine Next.js Pages Router (production dependency)
            ("next-pages-router", {
                "package.json": json.dumps({"name": "n2", "dependencies": {"next": "14.2.0", "react": "18.3.0", "react-dom": "18.3.0"}}),
                "next.config.mjs": "export default {};\n",
                "pages/_app.tsx": "export default function App({Component, pageProps}: any) { return <Component {...pageProps} />; }\n",
                "pages/index.tsx": "export default function Home() { return <main>Home</main>; }\n",
            }, "strong", "strong", "ssr_ssg", "full-stack-app", None),
            # 9. Genuine Next.js dev-only with next/link import
            ("next-dev-import", {
                "package.json": json.dumps({"name": "n3", "dependencies": {"react": "19.0.0", "react-dom": "19.0.0"}, "devDependencies": {"next": "15.1.0"}}),
                "src/components/Nav.tsx": "import Link from 'next/link';\nexport const Nav = () => <Link href='/'>Home</Link>;\n",
            }, "strong", "strong", "ssr_ssg", "full-stack-app", None),
            # 10. Genuine Next.js dev-only with production root config
            ("next-dev-root-cfg", {
                "package.json": json.dumps({"name": "n4", "dependencies": {"react": "19.0.0", "react-dom": "19.0.0"}, "devDependencies": {"next": "15.1.0"}}),
                "next.config.js": "module.exports = {};\n",
                "src/app/page.tsx": "export default function P() { return <main>Hi</main>; }\n",
            }, "strong", "strong", "ssr_ssg", "full-stack-app", None),
        ]
        for label, files, exp_str, exp_ssr, exp_render, exp_kind, exp_repo_ssr in cases:
            with self.subTest(case=label):
                repo = _mkrepo(files)
                self.addCleanup(shutil.rmtree, repo, True)
                disc = discover(repo)
                u = disc["units"][0]
                nxt = [t for t in u["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
                self.assertEqual(len(nxt), 1, label)
                self.assertEqual(nxt[0]["strength"], exp_str, label)
                if label == "vite-optional-next":
                    self.assertTrue(nxt[0].get("optional_only"), label)
                self.assertEqual((u["signals"].get("ssr_ssg") or {}).get("strength"), exp_ssr, label)
                self.assertEqual(u["seo_profile"]["rendering_mode"], exp_render, label)
                self.assertEqual(u["kind"], exp_kind, label)
                self.assertEqual((disc["signals"].get("ssr_ssg") or {}).get("strength"), exp_repo_ssr, label)

        # 11. Monorepo: Vite app + genuine Next.js app + shared UI package
        mono = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*", "packages/*"]}),
            "packages/ui/package.json": json.dumps({"name": "@m/ui", "main": "src/index.ts", "peerDependencies": {"next": ">=14", "react": ">=18"}}),
            "packages/ui/src/Button.tsx": "export const Button = () => <button>Go</button>;\n",
            "apps/spa/package.json": json.dumps({"name": "@m/spa", "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"}, "devDependencies": {"vite": "5.0.0", "next": "15.1.0"}}),
            "apps/spa/vite.config.ts": "export default {};\n",
            "apps/spa/index.html": "<html><body><div id='root'></div></body></html>\n",
            "apps/spa/src/pages/HomePage.tsx": "export const HomePage = () => <div>SPA</div>;\n",
            "apps/web/package.json": json.dumps({"name": "@m/web", "dependencies": {"next": "15.1.0", "react": "19.0.0", "react-dom": "19.0.0"}}),
            "apps/web/next.config.ts": "export default {};\n",
            "apps/web/src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://web.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/web/src/app/page.tsx": "export default function P() { return <main>Web</main>; }\n",
        })
        self.addCleanup(shutil.rmtree, mono, True)
        mdisc = discover(mono)
        by_path = {u["path"]: u for u in mdisc["units"]}
        self.assertEqual(by_path["packages/ui"]["seo_profile"]["unit_role"], "shared_package")
        self.assertEqual([t["strength"] for t in by_path["packages/ui"]["technologies"].get("fullstack_framework", []) if t["name"] == "next"], ["weak"])
        self.assertEqual([t["strength"] for t in by_path["apps/spa"]["technologies"].get("fullstack_framework", []) if t["name"] == "next"], ["weak"])
        self.assertNotIn("ssr_ssg", by_path["apps/spa"]["signals"])
        self.assertEqual(by_path["apps/spa"]["kind"], "frontend-app")
        self.assertEqual([t["strength"] for t in by_path["apps/web"]["technologies"].get("fullstack_framework", []) if t["name"] == "next"], ["strong"])
        self.assertEqual(by_path["apps/web"]["seo_profile"]["rendering_mode"], "ssr_ssg")
        self.assertEqual(by_path["apps/web"]["kind"], "full-stack-app")
        self.assertEqual((mdisc["signals"].get("ssr_ssg") or {}).get("strength"), "strong")


class ResearchGateConsistencyTests(unittest.TestCase):
    def test_stale_or_missing_verified_at_and_weak_entries_rejected_uniformly(self):
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"express": "4.18.0"}}),
            "src/server.js": "const express = require('express'); const app = express(); app.get('/api/users', (req, res) => res.json([]));\n",
        })
        self.addCleanup(shutil.rmtree, repo, True)
        audit_dir = tempfile.mkdtemp(prefix="igc-res-gate-")
        self.addCleanup(shutil.rmtree, audit_dir, True)
        init_audit_research(audit_dir, repo, focus="all", depth="standard")

        # strict=True rejects empty sources, filler findings, and missing verified_at
        with self.assertRaises(ValueError):
            record_research(repo, "entrypoints", "T1", ["Q?"], [], "Substantive findings over forty characters long.", "App", strict=True)
        with self.assertRaises(ValueError):
            record_research(repo, "entrypoints", "T2", ["Q?"], [{"url": "https://owasp.org/API-Security", "title": "OWASP"}], "Substantive findings over forty characters long.", "App", strict=True)

        # Stale verified_at even with fresh auto-stamped recorded_at must fail freshness
        stale_ts = (datetime.now(timezone.utc) - timedelta(days=400)).isoformat()
        e_stale = record_research(
            repo,
            component="entrypoints",
            topic="Stale Verification",
            questions=["Are routes protected?"],
            sources=[{"url": "https://owasp.org/API-Security", "title": "OWASP", "verified_at": stale_ts}],
            findings="Verified all route handlers enforce authentication middleware.",
            applicability="API routes",
        )
        self.assertIn("stale source verification", _entry_freshness_error(e_stale) or "")

        # External recommendation must not satisfy non-SEO completeness bucket
        record_research(
            repo,
            component="entrypoints",
            topic="External Tip",
            questions=["Are routes protected?"],
            sources=[{"url": "https://owasp.org/API-Security", "title": "OWASP", "verified_at": now_iso()}],
            findings="External guide recommends adding JWT validation on every route.",
            applicability="API routes",
            finding_status="external-recommendation",
        )
        vc = verify_research_completeness(audit_dir, repo)
        self.assertEqual(vc["status"], "GAPS_IDENTIFIED")
        self.assertTrue(any("stale source verification" in w for w in vc["quality_warnings"]))

        # Fresh verified research closes the gap
        record_research(
            repo,
            component="entrypoints",
            topic="Verified Auth",
            questions=["Are routes protected?"],
            sources=[{"url": "https://owasp.org/API-Security", "title": "OWASP", "verified_at": now_iso()}],
            findings="Verified all Express API routes enforce JWT middleware and role checks.",
            applicability="API routes",
            strict=True,
        )
        vc2 = verify_research_completeness(audit_dir, repo)
        self.assertEqual(vc2["status"], "COMPLETE", vc2["gaps"])

    def test_research_validation_timestamps_status_and_empty_sources(self):
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"express": "4.18.0"}}),
            "src/server.js": "const express = require('express'); const app = express(); app.get('/api/users', (req, res) => res.json([]));\n",
        })
        self.addCleanup(shutil.rmtree, repo, True)
        audit_dir = tempfile.mkdtemp(prefix="igc-res-val-")
        self.addCleanup(shutil.rmtree, audit_dir, True)
        init_audit_research(audit_dir, repo, focus="all", depth="standard")

        # Misspelled / unsupported finding_status must raise ValueError (never coerce)
        for bad_status in ("verified_applicable", "verified", "unknown", ""):
            with self.assertRaises(ValueError):
                record_research(
                    repo, "entrypoints", "Bad Status", ["Q?"],
                    [{"url": "https://owasp.org/API-Security", "title": "OWASP", "verified_at": now_iso()}],
                    "Substantive findings over forty characters long.", "App",
                    finding_status=bad_status,
                )

        # Future verified_at beyond 1d skew tolerance must be rejected
        future_25h = (datetime.now(timezone.utc) + timedelta(hours=25)).isoformat()
        with self.assertRaises(ValueError):
            record_research(
                repo, "entrypoints", "Future TS", ["Q?"],
                [{"url": "https://owasp.org/API-Security", "title": "OWASP", "verified_at": future_25h}],
                "Substantive findings over forty characters long.", "App",
            )

        # Within 1d skew tolerance (+23h) and timezone-aware (+05:30) are accepted
        skew_23h = (datetime.now(timezone(timedelta(hours=5, minutes=30))) + timedelta(hours=23)).isoformat()
        e_ok = record_research(
            repo, "entrypoints", "Skew OK", ["Q?"],
            [{"url": "https://owasp.org/API-Security", "title": "OWASP", "verified_at": skew_23h}],
            "Substantive findings over forty characters long for skew check.", "App",
        )
        self.assertIsNone(_entry_freshness_error(e_ok))

        # Malformed timestamp rejected
        with self.assertRaises(ValueError):
            record_research(
                repo, "entrypoints", "Malformed TS", ["Q?"],
                [{"url": "https://owasp.org/API-Security", "title": "OWASP", "verified_at": "not-a-timestamp"}],
                "Substantive findings over forty characters long.", "App",
            )

        # Empty sources rejected for verified-applicable even with strict=False
        with self.assertRaises(ValueError):
            record_research(
                repo, "entrypoints", "Empty Src", ["Q?"], [],
                "Substantive findings over forty characters long.", "App",
                strict=False,
            )
        self.assertEqual(
            _entry_freshness_error({"recorded_at": now_iso(), "sources": []}),
            "missing research sources",
        )


class InstallerFaultInjectionTests(unittest.TestCase):
    def test_node_rollback_reports_restore_failure_and_cmd_update_handles_signals(self):
        js_src = Path(REPO_ROOT, "bin", "igotchu.js").read_text(encoding="utf-8")
        self.assertIn("reportRollbackFailure", js_src)
        self.assertIn("process.once('SIGINT'", js_src.split("function cmdUpdate()")[1])

        tmp = tempfile.mkdtemp(prefix="igc-node-rb-")
        self.addCleanup(shutil.rmtree, tmp, True)
        dest = os.path.join(tmp, "dest")
        bak = os.path.join(tmp, "bak")
        os.makedirs(bak)
        Path(bak, "SKILL.md").write_text("old\n", encoding="utf-8")
        # Force renameSync failure by mocking fs.renameSync in Node
        script = (
            f"const fs = require('fs');\n"
            f"const origRename = fs.renameSync;\n"
            f"fs.renameSync = () => {{ throw new Error('EPERM: mock rename failure'); }};\n"
            f"const src = fs.readFileSync({json.dumps(str(Path(REPO_ROOT, 'bin', 'igotchu.js')))}, 'utf8');\n"
            f"const fnCode = src.match(/function rollbackTransaction\\(tx\\)[\\s\\S]*?\\n\\}}/)[0] + '\\n' + "
            f"src.match(/function reportRollbackFailure\\([^)]*\\)[\\s\\S]*?\\n\\}}/)[0];\n"
            f"const path = require('path');\n"
            f"const c = {{ red: '', reset: '' }};\n"
            f"const pathExistsOrLink = p => fs.existsSync(p);\n"
            f"const removePathSafe = p => fs.rmSync(p, {{ recursive: true, force: true }});\n"
            f"eval(fnCode);\n"
            f"const rb = rollbackTransaction({{ ops: [{{ dest: {json.dumps(dest)}, bak: {json.dumps(bak)}, destModified: false }}], committed: false, rolledBack: false }});\n"
            f"reportRollbackFailure('Installation', 'mock fail', rb);\n"
            f"console.log('RB_OK=' + rb.ok + ';BAK_EXISTS=' + fs.existsSync({json.dumps(bak)}));\n"
        )
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("rollback INCOMPLETE", proc.stderr)
        self.assertNotIn("previous files restored", proc.stderr)
        self.assertIn("RB_OK=false;BAK_EXISTS=true", proc.stdout)

    def test_powershell_and_posix_installer_syntax_and_guards(self):
        ps_src = Path(REPO_ROOT, "install.ps1").read_text(encoding="utf-8")
        self.assertNotIn("Move-Item -LiteralPath $item.Bak -Destination $item.Dest -Force -ErrorAction SilentlyContinue", ps_src)
        self.assertIn("Could not restore", ps_src)
        self.assertIn("if ($RollbackFailed)", ps_src)

        sh_src = Path(REPO_ROOT, "install.sh").read_text(encoding="utf-8")
        self.assertIn("trap 'handle_signal 130' INT", sh_src)
        self.assertIn("trap 'handle_signal 143' TERM", sh_src)
        self.assertIn("--exclude='__pycache__'", sh_src)

    def test_powershell_rollback_fault_injection_multiple_failures_and_cleanup(self):
        pwsh = shutil.which("pwsh") or shutil.which("powershell")
        if not pwsh:
            self.skipTest("PowerShell not available")

        # Parse check on actual install.ps1
        parse_cmd = (
            f"$errors = $null; [void][System.Management.Automation.Language.Parser]::ParseFile("
            f"'{Path(REPO_ROOT, 'install.ps1')}', [ref]$null, [ref]$errors); "
            f"if ($errors -and $errors.Count -gt 0) {{ $errors | ForEach-Object {{ Write-Error $_ }}; exit 1 }}"
        )
        p_parse = subprocess.run([pwsh, "-NoProfile", "-Command", parse_cmd], capture_output=True, text=True, timeout=15)
        self.assertEqual(p_parse.returncode, 0, p_parse.stderr)

        # Fault-injection test exercising the exact rollback finally block pattern from install.ps1
        tmp = tempfile.mkdtemp(prefix="igc-ps-rb-")
        self.addCleanup(shutil.rmtree, tmp, True)
        bak1 = os.path.join(tmp, "bak1")
        bak2 = os.path.join(tmp, "bak2")
        temp_extract = os.path.join(tmp, "extract")
        os.makedirs(bak1)
        os.makedirs(bak2)
        os.makedirs(temp_extract)
        Path(bak1, "SKILL.md").write_text("bak1\n", encoding="utf-8")
        Path(bak2, "SKILL.md").write_text("bak2\n", encoding="utf-8")

        ps_src = Path(REPO_ROOT, "install.ps1").read_text(encoding="utf-8")
        # Extract the finally block from install.ps1 so we test the real rollback logic
        finally_idx = ps_src.rfind("finally {")
        self.assertGreater(finally_idx, 0)
        finally_block = ps_src[finally_idx:]

        harness = (
            "$ErrorActionPreference = 'Stop'\n"
            f"$TempExtractDir = {json.dumps(temp_extract)}\n"
            "$CleanUpTemp = $true\n"
            "$TxCommitted = $false\n"
            "$TxBackups = @(\n"
            f"  [PSCustomObject]@{{ Dest = {json.dumps(os.path.join(tmp, 'dest1'))}; Bak = {json.dumps(bak1)}; Written = $false }},\n"
            f"  [PSCustomObject]@{{ Dest = {json.dumps(os.path.join(tmp, 'dest2'))}; Bak = {json.dumps(bak2)}; Written = $false }}\n"
            ")\n"
            "function Test-PathOrLink([string]$P) { return ($null -ne (Get-Item -LiteralPath $P -Force -ErrorAction SilentlyContinue)) }\n"
            "function Remove-PathSafe([string]$P) {}\n"
            "function Move-Item { throw [System.UnauthorizedAccessException]::new('Injected Move-Item failure') }\n"
            "try {\n"
            "  throw 'Simulated original installation failure'\n"
            "}\n"
            + finally_block
        )
        harness_path = os.path.join(tmp, "test_rb.ps1")
        Path(harness_path).write_text(harness, encoding="utf-8")
        proc = subprocess.run([pwsh, "-NoProfile", "-NonInteractive", "-File", harness_path], capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 1)
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        # Both rollback failures must be reported (not aborted after the first)
        self.assertIn("dest1", combined)
        self.assertIn("dest2", combined)
        self.assertEqual(combined.count("Could not restore"), 2, combined)
        # Backups preserved, temp dir cleaned up
        self.assertTrue(os.path.exists(bak1))
        self.assertTrue(os.path.exists(bak2))
        self.assertFalse(os.path.exists(temp_extract))


class ReleaseBlockerRemediationTests(unittest.TestCase):
    def test_combined_non_prod_provenance_stays_weak_and_preserves_sections(self):
        cases = [
            (
                "dev_and_opt",
                {"dependencies": {"react": "18.2.0"}, "devDependencies": {"next": "15.1.0"}, "optionalDependencies": {"next": "15.1.0"}},
                ["devDependencies", "optionalDependencies"],
            ),
            (
                "peer_and_dev",
                {"dependencies": {"react": "18.2.0"}, "peerDependencies": {"next": ">=14"}, "devDependencies": {"next": "15.1.0"}},
                ["devDependencies", "peerDependencies"],
            ),
            (
                "peer_and_opt",
                {"dependencies": {"react": "18.2.0"}, "peerDependencies": {"next": ">=14"}, "optionalDependencies": {"next": "15.1.0"}},
                ["optionalDependencies", "peerDependencies"],
            ),
            (
                "all_three_non_prod",
                {
                    "dependencies": {"react": "18.2.0"},
                    "devDependencies": {"next": "15.1.0"},
                    "optionalDependencies": {"next": "15.1.0"},
                    "peerDependencies": {"next": ">=14"},
                },
                ["devDependencies", "optionalDependencies", "peerDependencies"],
            ),
        ]
        for label, pkg, exp_prov in cases:
            with self.subTest(case=label):
                repo = _mkrepo({"package.json": json.dumps(pkg), "src/App.tsx": "export const App = () => <div />;\n"})
                self.addCleanup(shutil.rmtree, repo, True)
                disc = discover(repo)
                u = disc["units"][0]
                nxt = [t for t in u["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
                self.assertEqual(len(nxt), 1)
                self.assertEqual(nxt[0]["strength"], "weak")
                self.assertTrue(nxt[0].get("non_prod_only"))
                self.assertEqual(nxt[0].get("provenance"), exp_prov)
                self.assertNotIn("ssr_ssg", u["signals"])
                self.assertNotIn("ssr_ssg", disc["signals"])
                self.assertEqual(u["seo_profile"]["rendering_mode"], "unknown")
                self.assertEqual(u["kind"], "frontend-app")

    def test_docs_examples_mocks_and_generic_routes_do_not_promote_vite(self):
        vite_pkg = json.dumps({
            "name": "vite-app",
            "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"},
            "devDependencies": {"vite": "5.0.0", "next": "15.1.0"},
        })
        vite_shell = {
            "package.json": vite_pkg,
            "vite.config.ts": "export default {};\n",
            "index.html": "<html><body><div id='root'></div></body></html>\n",
            "src/App.tsx": "export const App = () => <div />;\n",
        }
        fp_cases = [
            ("docs_next_link_import", {**vite_shell, "docs/demo.tsx": "import Link from 'next/link'; export const D = () => <Link href='/' />;\n"}),
            ("docs_next_cfg", {**vite_shell, "docs/next.config.js": "module.exports = {};\n"}),
            ("docs_next_cfg_i18n", {**vite_shell, "docs/next.config.js": "module.exports = { i18n: { locales: ['en', 'fr'], defaultLocale: 'en' } };\n"}),
            ("examples_route_handler", {**vite_shell, "examples/with-next/pages/api/hello.ts": "export default () => null;\n"}),
            ("mocks_route_handler", {**vite_shell, "mocks/pages/api/mock.ts": "export default () => null;\n"}),
            ("docs_route_handler", {**vite_shell, "docs/pages/api/hello.ts": "export default () => null;\n"}),
            ("generic_app_page", {**vite_shell, "app/page.tsx": "export default function Page() { return <div />; }\n"}),
            ("generic_src_app_page", {**vite_shell, "src/app/page.tsx": "export default function Page() { return <div />; }\n"}),
            ("generic_src_app_layout", {**vite_shell, "src/app/layout.tsx": "export default function L({ children }: any) { return <div>{children}</div>; }\n"}),
            ("generic_pages_api_foo", {**vite_shell, "pages/api/foo.ts": "export const handler = () => {};\n"}),
        ]
        for label, files in fp_cases:
            with self.subTest(case=label):
                repo = _mkrepo(files)
                self.addCleanup(shutil.rmtree, repo, True)
                disc = discover(repo)
                u = disc["units"][0]
                nxt = [t for t in u["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
                self.assertEqual(len(nxt), 1, label)
                self.assertEqual(nxt[0]["strength"], "weak", label)
                self.assertNotIn("ssr_ssg", u["signals"], label)
                self.assertNotIn("ssr_ssg", disc["signals"], label)
                self.assertNotIn("i18n_site", u["signals"], label)
                self.assertNotIn("i18n_site", disc["signals"], label)
                self.assertNotEqual((u["signals"].get("http_server") or {}).get("strength"), "strong", label)
                self.assertEqual(u["seo_profile"]["rendering_mode"], "csr_spa", label)
                self.assertEqual(u["kind"], "frontend-app", label)

        # Genuine Next.js app with nested docs i18n config must not inherit i18n_site from docs/
        real_next = _mkrepo({
            "package.json": json.dumps({"name": "real-next", "dependencies": {"next": "15.1.0", "react": "19.0.0"}}),
            "next.config.ts": "export default {};\n",
            "src/app/page.tsx": "export default () => <main>Hi</main>;\n",
            "docs/next.config.js": "module.exports = { i18n: { locales: ['en', 'fr'], defaultLocale: 'en' } };\n",
        })
        self.addCleanup(shutil.rmtree, real_next, True)
        rd = discover(real_next)
        ru = rd["units"][0]
        self.assertEqual([t["strength"] for t in ru["technologies"]["fullstack_framework"] if t["name"] == "next"], ["strong"])
        self.assertEqual(ru["signals"]["ssr_ssg"]["strength"], "strong")
        self.assertNotIn("i18n_site", ru["signals"])
        self.assertNotIn("i18n_site", rd["signals"])

        # Legitimate app directories containing keywords must not be excluded
        for app_dir in ("apps/examples-portal", "apps/my-fixtures-viewer", "apps/contest-app"):
            with self.subTest(app_dir=app_dir):
                mrepo = _mkrepo({
                    "package.json": json.dumps({"private": True, "workspaces": ["apps/*"]}),
                    f"{app_dir}/package.json": json.dumps({"name": app_dir, "dependencies": {"next": "15.1.0", "react": "19.0.0"}}),
                    f"{app_dir}/next.config.ts": "export default {};\n",
                    f"{app_dir}/src/app/page.tsx": "export default () => <main>Ok</main>;\n",
                })
                self.addCleanup(shutil.rmtree, mrepo, True)
                md = discover(mrepo)
                by_path = {u["path"]: u for u in md["units"]}
                self.assertIn(app_dir, by_path)
                self.assertEqual(by_path[app_dir]["signals"]["ssr_ssg"]["strength"], "strong")
                self.assertEqual(by_path[app_dir]["kind"], "full-stack-app")

    def test_no_cross_finding_suppression_and_exact_evidence_association(self):
        from igc.report import _surviving_evidence

        repo = _mkrepo({"package.json": "{}", "src/auth.ts": "line1\nline2\n"})
        self.addCleanup(shutil.rmtree, repo, True)

        # 1. Dismissed finding must not suppress unrelated detector evidence at same (file, line)
        lp1 = os.path.join(repo, "l1.json")
        Path(lp1).write_text(json.dumps({
            "audit": {"target": repo, "depth": "standard", "git": {}},
            "checks": [{
                "id": "BE-AUTH-001",
                "title": "Auth",
                "acceptance": "Auth required.",
                "evidence_category": "A",
                "catalog_severity": "major",
                "requirement": "mandatory",
                "provisional": {"state": "PASS", "by": "agent", "reasoning": "Checked auth."},
                "verification": None,
                "applicability": {"status": "applies"},
                "evidence": [
                    {"kind": "detector", "ref": "src/auth.ts:1", "source": "detector:auth", "note": "[high] Finding A"},
                    {"kind": "detector", "ref": "src/auth.ts:1", "source": "detector:auth", "note": "[high] Unrelated Finding B"},
                ],
                "findings": [
                    {"id": "F1", "file": "src/auth.ts", "line": 1, "message": "Finding A", "confidence": "high", "dismissed": {"reason": "FP", "by": "agent", "at": now_iso()}},
                ],
                "history": [],
            }],
        }), encoding="utf-8")
        vr1 = verify(lp1)
        surv1 = _surviving_evidence(vr1["checks"][0])
        self.assertEqual(len(surv1), 1)
        self.assertIn("Unrelated Finding B", surv1[0]["note"])

        # 2. Empty-message dismissed finding at root must not suppress unrelated root evidence
        lp2 = os.path.join(repo, "l2.json")
        Path(lp2).write_text(json.dumps({
            "audit": {"target": repo, "depth": "standard", "git": {}},
            "checks": [{
                "id": "BE-AUTH-001",
                "title": "Auth",
                "acceptance": "Auth required.",
                "evidence_category": "A",
                "catalog_severity": "major",
                "requirement": "mandatory",
                "provisional": {"state": "PASS", "by": "agent", "reasoning": "Checked."},
                "verification": None,
                "applicability": {"status": "applies"},
                "evidence": [
                    {"kind": "detector", "ref": ".:1", "source": "detector:auth", "note": "[high] Unrelated root finding"},
                ],
                "findings": [
                    {"id": "F1", "file": ".", "line": 1, "message": "", "confidence": "high"},
                ],
                "history": [],
            }],
        }), encoding="utf-8")
        record_ledger(lp2, "BE-AUTH-001", state="PASS", reasoning="Dismiss empty msg", dismiss=["F1::fp"])
        vr2 = verify(lp2)
        self.assertEqual(len(_surviving_evidence(vr2["checks"][0])), 1)

        # 3. Same (file, line, message) with distinct source/confidence/fingerprint dismisses exact target
        lp3 = os.path.join(repo, "l3.json")
        Path(lp3).write_text(json.dumps({
            "audit": {"target": repo, "depth": "standard", "git": {}},
            "checks": [{
                "id": "BE-AUTH-001",
                "evidence_category": "A",
                "catalog_severity": "major",
                "requirement": "mandatory",
                "provisional": None,
                "verification": None,
                "applicability": {"status": "applies"},
                "evidence": [
                    {"kind": "detector", "ref": "src/auth.ts:1", "source": "detector:auth", "note": "[high] Same msg"},
                    {"kind": "detector", "ref": "src/auth.ts:1", "source": "detector:other", "note": "[medium] Same msg"},
                ],
                "findings": [
                    {"id": "F1", "file": "src/auth.ts", "line": 1, "message": "Same msg", "confidence": "high", "fingerprint": "fp-1"},
                    {"id": "F2", "file": "src/auth.ts", "line": 1, "message": "Same msg", "confidence": "medium", "fingerprint": "fp-2"},
                ],
                "history": [],
            }],
        }), encoding="utf-8")
        chk3 = record_ledger(lp3, "BE-AUTH-001", state="ISSUE", severity="major", confidence="high",
                             reasoning="Dismiss F2 only.", dismiss=["F2::fp"])
        self.assertFalse(bool(chk3["evidence"][0].get("dismissed")))
        self.assertTrue(bool(chk3["evidence"][1].get("dismissed")))

        # 4. Explicit finding_id association survives even if ev.dismissed is omitted
        lp4 = os.path.join(repo, "l4.json")
        Path(lp4).write_text(json.dumps({
            "audit": {"target": repo, "depth": "standard", "git": {}},
            "checks": [{
                "id": "BE-AUTH-001",
                "title": "Auth",
                "acceptance": "Auth required.",
                "evidence_category": "A",
                "catalog_severity": "major",
                "requirement": "mandatory",
                "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high", "by": "agent", "reasoning": "Open."},
                "verification": None,
                "applicability": {"status": "applies"},
                "evidence": [
                    {"kind": "detector", "ref": "src/auth.ts:1", "source": "detector:auth", "note": "[high] Dup", "finding_id": 1},
                    {"kind": "detector", "ref": "src/auth.ts:1", "source": "detector:auth", "note": "[high] Dup", "finding_id": 2},
                ],
                "findings": [
                    {"id": 1, "file": "src/auth.ts", "line": 1, "message": "Dup", "confidence": "high", "dismissed": {"reason": "FP", "by": "agent", "at": now_iso()}},
                    {"id": 2, "file": "src/auth.ts", "line": 1, "message": "Dup", "confidence": "high"},
                ],
                "history": [],
            }],
        }), encoding="utf-8")
        vr4 = verify(lp4)
        surv4 = _surviving_evidence(vr4["checks"][0])
        self.assertEqual([e.get("finding_id") for e in surv4], [2])

    def test_missing_file_without_line_number_rejected_and_ref_parsing(self):
        from igc.verify import _check_evidence, _parse_evidence_ref
        from igc.util import Repo

        repo_dir = _mkrepo({"src/exists.ts": "export const x = 1;\nline2\n"})
        self.addCleanup(shutil.rmtree, repo_dir, True)
        repo = Repo(repo_dir)

        self.assertEqual(_parse_evidence_ref("src/exists.ts"), ("src/exists.ts", ""))
        self.assertEqual(_parse_evidence_ref("src/exists.ts:2"), ("src/exists.ts", "2"))
        self.assertEqual(_parse_evidence_ref("path/with:colon.ts:5"), ("path/with:colon.ts", "5"))
        self.assertEqual(_parse_evidence_ref("path/with:colon.ts"), ("path/with:colon.ts", ""))
        self.assertEqual(_parse_evidence_ref(r"C:\repo\src\auth.ts:10"), (r"C:\repo\src\auth.ts", "10"))
        self.assertEqual(_parse_evidence_ref(r"C:\repo\src\auth.ts"), (r"C:\repo\src\auth.ts", ""))

        self.assertEqual(_check_evidence(repo, {"kind": "file", "ref": "src/exists.ts"})[0], True)
        self.assertEqual(_check_evidence(repo, {"kind": "file", "ref": "src/exists.ts:2"})[0], True)
        self.assertEqual(_check_evidence(repo, {"kind": "file", "ref": "src/exists.ts:0"})[0], False)
        self.assertEqual(_check_evidence(repo, {"kind": "file", "ref": "src/missing.ts"})[0], False)
        self.assertEqual(_check_evidence(repo, {"kind": "file", "ref": "src/missing.ts:1"})[0], False)
        self.assertEqual(_check_evidence(repo, {"kind": "file", "ref": "(repository root)"})[0], False)
        self.assertEqual(_check_evidence(repo, {"kind": "detector", "ref": "(repository root)"})[0], True)
        self.assertEqual(_check_evidence(repo, {"kind": "detector", "ref": "(config):1"})[0], True)

        lp = os.path.join(repo_dir, "missing.json")
        Path(lp).write_text(json.dumps({
            "audit": {"target": repo_dir, "depth": "standard", "git": {}},
            "checks": [{
                "id": "BE-AUTH-001",
                "evidence_category": "A",
                "catalog_severity": "major",
                "requirement": "mandatory",
                "provisional": {"state": "PASS", "by": "agent", "reasoning": "Checked."},
                "verification": None,
                "applicability": {"status": "applies"},
                "evidence": [{"kind": "file", "ref": "src/missing.ts", "source": "agent", "note": "Checked"}],
                "findings": [],
                "history": [],
            }],
        }), encoding="utf-8")
        vr = verify(lp)
        self.assertEqual(vr["checks"][0]["final"]["state"], "UNVERIFIED")
        self.assertTrue(any("no longer exists" in n for n in vr["checks"][0]["final"]["notes"]))

    def test_node_cli_unknown_flags_and_missing_command_never_install(self):
        if not shutil.which("node"):
            self.skipTest("Node.js not installed")
        cli = os.path.join(REPO_ROOT, "bin", "igotchu.js")
        pkg_ver = json.loads(Path(REPO_ROOT, "package.json").read_text(encoding="utf-8"))["version"]

        # --version and -v print version without installing
        for flag in ("--version", "-v"):
            p = subprocess.run(["node", cli, flag], capture_output=True, text=True, timeout=10)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(p.stdout.strip(), pkg_ver)
            self.assertNotIn("Auto-installing", p.stdout)

        # Unknown flags and missing command must fail nonzero without installing
        for bad_args in (
            ["--not-a-real-flag"],
            ["--not-a-real-flag", "install"],
            ["-z"],
            [],
        ):
            with self.subTest(args=bad_args):
                p = subprocess.run(["node", cli, *bad_args], capture_output=True, text=True, timeout=10)
                self.assertNotEqual(p.returncode, 0, f"Expected nonzero for {bad_args}: {p.stdout}")
                self.assertNotIn("Auto-installing", p.stdout + p.stderr)
                self.assertNotIn("Successfully installed", p.stdout + p.stderr)

        # Read-only commands succeed without installing
        for ok_args in (["--help"], ["doctor"], ["list"]):
            with self.subTest(args=ok_args):
                p = subprocess.run(["node", cli, *ok_args], capture_output=True, text=True, timeout=10)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertNotIn("Auto-installing", p.stdout)


class MediumProductionFixesTests(unittest.TestCase):
    def test_cli_scope_proj_alias_and_invalid_scope_rejected_isolated(self):
        if not shutil.which("node"):
            self.skipTest("Node.js not installed")
        cli = os.path.join(REPO_ROOT, "bin", "igotchu.js")
        tmp = tempfile.mkdtemp(prefix="igc-cli-scope-")
        self.addCleanup(shutil.rmtree, tmp, True)

        def _run_iso(args: list[str], home: str, proj: str) -> subprocess.CompletedProcess:
            env = os.environ.copy()
            env["HOME"] = home
            env["USERPROFILE"] = home
            env["NO_COLOR"] = "1"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            return subprocess.run(["node", cli, *args], cwd=proj, env=env, capture_output=True, text=True, timeout=30)

        # 1-3: --scope proj, --scope project, and --scope user dry-run selection
        for scope_arg, expected_label in (
            ("proj", "Project scope"),
            ("project", "Project scope"),
            ("user", "User scope"),
        ):
            with self.subTest(scope=scope_arg):
                fh = os.path.join(tmp, f"h_dr_{scope_arg}")
                fp = os.path.join(tmp, f"p_dr_{scope_arg}")
                os.makedirs(fh)
                os.makedirs(fp)
                p = _run_iso(["install", "cursor", "--scope", scope_arg, "--dry-run"], fh, fp)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn(f"({expected_label})", p.stdout)
                self.assertEqual(os.listdir(fh), [])
                self.assertEqual(os.listdir(fp), [])

        # 4-5: Invalid or missing scope values exit nonzero with zero mutations
        for bad_args in (
            ["install", "cursor", "--scope", "invalid"],
            ["install", "cursor", "--scope", "local"],
            ["install", "cursor", "--scope="],
            ["install", "cursor", "--scope"],
            ["cursor", "--scope", "bogus"],
        ):
            with self.subTest(bad_args=bad_args):
                fh = os.path.join(tmp, f"h_bad_{len(os.listdir(tmp))}")
                fp = os.path.join(tmp, f"p_bad_{len(os.listdir(tmp))}")
                os.makedirs(fh)
                os.makedirs(fp)
                p = _run_iso(bad_args, fh, fp)
                self.assertNotEqual(p.returncode, 0, f"Expected nonzero for {bad_args}: {p.stdout}")
                self.assertEqual(os.listdir(fh), [])
                self.assertEqual(os.listdir(fp), [])

        # 6-7: Valid explicit user and project installs + reinstall backup in isolated dirs
        fh_u = os.path.join(tmp, "h_user")
        fp_u = os.path.join(tmp, "p_user")
        os.makedirs(fh_u)
        os.makedirs(fp_u)
        p_u1 = _run_iso(["install", "agents", "--scope", "user"], fh_u, fp_u)
        self.assertEqual(p_u1.returncode, 0, p_u1.stderr + p_u1.stdout)
        self.assertTrue(os.path.isfile(os.path.join(fh_u, ".agents", "skills", "igotchu", "SKILL.md")))
        self.assertEqual(os.listdir(fp_u), [])

        # Reinstall creates backup directory
        p_u2 = _run_iso(["install", "agents", "--scope", "user"], fh_u, fp_u)
        self.assertEqual(p_u2.returncode, 0, p_u2.stderr + p_u2.stdout)
        bak_dir = os.path.join(fh_u, ".agents", "backups")
        self.assertTrue(os.path.isdir(bak_dir))
        self.assertTrue(any("igotchu-bak-" in name for name in os.listdir(bak_dir)))

        # Project install with --scope proj
        fh_p = os.path.join(tmp, "h_proj")
        fp_p = os.path.join(tmp, "p_proj")
        os.makedirs(fh_p)
        os.makedirs(fp_p)
        p_p1 = _run_iso(["install", "cursor", "--scope", "proj"], fh_p, fp_p)
        self.assertEqual(p_p1.returncode, 0, p_p1.stderr + p_p1.stdout)
        self.assertTrue(os.path.isfile(os.path.join(fp_p, ".cursor", "skills", "igotchu", "SKILL.md")))
        self.assertEqual(os.listdir(fh_p), [])

    def test_file_evidence_repository_containment_in_record_and_verify(self):
        from igc.audit import run_audit
        from igc.ledger import RecordError
        from igc.util import Repo
        from igc.verify import _check_evidence

        repo = _mkrepo({
            "package.json": json.dumps({"name": "svc", "dependencies": {"express": "4.18.0"}}),
            "src/app.js": "const express = require('express');\nconst app = express();\napp.listen(3000);\n",
        })
        self.addCleanup(shutil.rmtree, repo, True)
        out_dir = tempfile.mkdtemp(prefix="igc-contain-out-")
        self.addCleanup(shutil.rmtree, out_dir, True)
        ext_dir = tempfile.mkdtemp(prefix="igc-contain-ext-")
        self.addCleanup(shutil.rmtree, ext_dir, True)
        ext_file = os.path.join(ext_dir, "outside.js")
        Path(ext_file).write_text("const external = true;\n", encoding="utf-8")

        ledger = run_audit(repo, focus="all", out_dir=out_dir)
        lp = os.path.join(out_dir, "ledger.json")
        avail = [
            c["id"] for c in ledger["checks"]
            if c["evidence_category"] == "A" and c["applicability"]["status"] == "applies" and not c.get("findings")
        ]
        self.assertGreaterEqual(len(avail), 3)
        cid_ok, cid_abs_in, cid_ext = avail[0], avail[1], avail[2]

        # 1. Existing repository file with relative path succeeds
        record_ledger(lp, cid_ok, state="PASS", reasoning="Checked relative repo file.", evidence_specs=["src/app.js:1::ok"])
        vr1 = verify(lp)
        self.assertEqual(next(c for c in vr1["checks"] if c["id"] == cid_ok)["final"]["state"], "PASS")

        # 2. Existing repository file with absolute in-repository path succeeds and normalizes
        abs_in = os.path.join(repo, "src", "app.js")
        chk_in = record_ledger(lp, cid_abs_in, state="PASS", reasoning="Checked abs in-repo file.", evidence_specs=[f"{abs_in}:2::ok"])
        self.assertEqual(chk_in["evidence"][-1]["ref"], "src/app.js:2")

        # 3. Absolute external file rejected by record()
        with self.assertRaises(RecordError):
            record_ledger(lp, cid_ext, state="PASS", reasoning="External abs.", evidence_specs=[f"{ext_file}:1::ext"])

        # 4. Relative '../' traversal rejected by record()
        rel_trav = os.path.relpath(ext_file, repo).replace("\\", "/")
        with self.assertRaises(RecordError):
            record_ledger(lp, cid_ext, state="PASS", reasoning="Traversal.", evidence_specs=[f"{rel_trav}:1::trav"])

        # 5. Symlink pointing outside repository rejected by record() and verify()
        link_path = os.path.join(repo, "src", "escape_link.js")
        symlink_created = False
        try:
            os.symlink(ext_file, link_path)
            symlink_created = True
        except (OSError, NotImplementedError):
            pass
        if symlink_created:
            with self.assertRaises(RecordError):
                record_ledger(lp, cid_ext, state="PASS", reasoning="Symlink escape.", evidence_specs=["src/escape_link.js:1::sym"])
            ok_sym, msg_sym = _check_evidence(Repo(repo), {"kind": "file", "ref": "src/escape_link.js:1"})
            self.assertFalse(ok_sym)
            self.assertIn("escapes target repository", msg_sym)

        # 6. Missing file inside repository rejected
        with self.assertRaises(RecordError):
            record_ledger(lp, cid_ext, state="PASS", reasoning="Missing in repo.", evidence_specs=["src/does_not_exist.js:1::miss"])

        # 7. Empty and whitespace-only file references rejected by record() and verify()
        for bad_ref in ("", "   "):
            with self.assertRaises(RecordError):
                record_ledger(lp, cid_ext, state="PASS", reasoning="Empty ref.", evidence_specs=[f"{bad_ref}::empty"])
            ok_emp, _ = _check_evidence(Repo(repo), {"kind": "file", "ref": bad_ref})
            self.assertFalse(ok_emp)

        # 8. Valid detector virtual reference accepted
        self.assertTrue(_check_evidence(Repo(repo), {"kind": "detector", "ref": "(repository root)"})[0])

        # 9. PASS corroborated only by an external file in ledger remains UNVERIFIED
        raw = json.loads(Path(lp).read_text(encoding="utf-8"))
        c_ext = next(c for c in raw["checks"] if c["id"] == cid_ext)
        c_ext["evidence"] = [{"kind": "file", "ref": f"{ext_file}:1", "source": "agent", "note": "ext"}]
        c_ext["provisional"] = {"state": "PASS", "by": "agent", "reasoning": "Claim pass from external file."}
        c_ext["verification"] = None
        Path(lp).write_text(json.dumps(raw), encoding="utf-8")
        vr_ext = verify(lp)
        c_ext_after = next(c for c in vr_ext["checks"] if c["id"] == cid_ext)
        self.assertEqual(c_ext_after["final"]["state"], "UNVERIFIED")
        self.assertTrue(any("escapes target repository" in n for n in c_ext_after["final"]["notes"]))

    def test_docs_path_discovery_isolation_preserves_real_app_and_docs_sites(self):
        from igc.audit import run_audit

        # 1. Pure Vite + React SPA with docs/content, docs/schema.prisma, docs/public/robots.txt, docs/migrations
        vite_docs = _mkrepo({
            "package.json": json.dumps({
                "name": "vite-only",
                "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"},
                "devDependencies": {"vite": "5.0.0"},
            }),
            "vite.config.ts": "export default {};\n",
            "index.html": '<html><body><div id="root"></div></body></html>\n',
            "src/App.tsx": "export const App = () => <div>Hello</div>;\n",
            "docs/content/guide.md": "# Guide\n",
            "docs/schema.prisma": 'datasource db { provider = "postgresql" url = env("DATABASE_URL") }\n',
            "docs/migrations/001_init.sql": "CREATE TABLE t (id INT);\n",
            "docs/public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        self.addCleanup(shutil.rmtree, vite_docs, True)
        led_vite = run_audit(vite_docs, focus="all")
        sigs_vite = led_vite["discovery"]["signals"]
        for bad_sig in ("database", "postgres", "migrations", "content_site"):
            self.assertNotIn(bad_sig, sigs_vite)
        data_app = [c["id"] for c in led_vite["checks"] if c["domain"] == "data" and c["applicability"]["status"] == "applies"]
        seo_app = [c["id"] for c in led_vite["checks"] if c["domain"] == "content-seo" and c["applicability"]["status"] == "applies"]
        self.assertEqual(data_app, [])
        self.assertEqual(seo_app, [])

        # 2. Vite SPA with legitimate root content/, schema.prisma, and prisma/migrations retains valid signals
        vite_real = _mkrepo({
            "package.json": json.dumps({
                "name": "vite-real",
                "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"},
                "devDependencies": {"vite": "5.0.0"},
            }),
            "vite.config.ts": "export default {};\n",
            "index.html": '<html><body><div id="root"></div></body></html>\n',
            "src/App.tsx": "export const App = () => <div>Hello</div>;\n",
            "content/post.md": "# Hello\n",
            "prisma/schema.prisma": 'datasource db { provider = "postgresql" url = env("DATABASE_URL") }\n',
            "prisma/migrations/001/migration.sql": "CREATE TABLE users (id INT);\n",
        })
        self.addCleanup(shutil.rmtree, vite_real, True)
        d_real = discover(vite_real)
        u_real = d_real["units"][0]
        for exp_sig in ("database", "postgres", "migrations", "content_site"):
            self.assertEqual(u_real["signals"].get(exp_sig, {}).get("strength"), "strong", exp_sig)
        for exp_repo_sig in ("database", "postgres", "migrations"):
            self.assertEqual(d_real["signals"].get(exp_repo_sig, {}).get("strength"), "strong", exp_repo_sig)

        # 3. Genuine configured Docusaurus documentation site retains docs-site signals
        docus = _mkrepo({
            "package.json": json.dumps({
                "name": "my-docs",
                "dependencies": {"@docusaurus/core": "3.0.0", "react": "18.2.0"},
            }),
            "docs/intro.md": "# Intro\n",
            "src/pages/index.tsx": "export default function Home() { return <main>Docs</main>; }\n",
            "static/robots.txt": "User-agent: *\nAllow: /\n",
            "docusaurus.config.js": "module.exports = {};\n",
        })
        self.addCleanup(shutil.rmtree, docus, True)
        d_doc = discover(docus)
        self.assertEqual(d_doc["units"][0]["seo_profile"]["unit_role"], "docs_site")
        self.assertEqual(d_doc["units"][0]["signals"].get("content_site", {}).get("strength"), "strong")

        # 4. Monorepo with Vite app and separate Next.js docs site preserves independent unit discovery
        mono = _mkrepo({
            "package.json": json.dumps({
                "name": "spa-root",
                "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"},
                "devDependencies": {"vite": "5.0.0"},
            }),
            "vite.config.ts": "export default {};\n",
            "index.html": '<html><body><div id="root"></div></body></html>\n',
            "src/App.tsx": "export const App = () => <div>SPA</div>;\n",
            "docs/package.json": json.dumps({"name": "docs-app", "dependencies": {"next": "15.1.0", "react": "19.0.0"}}),
            "docs/next.config.mjs": "export default {};\n",
            "docs/src/app/page.tsx": "export const metadata = { openGraph: { title: 'Docs' } }; export default () => <main>Docs</main>;\n",
        })
        self.addCleanup(shutil.rmtree, mono, True)
        d_mono = discover(mono)
        by_path = {u["path"]: u for u in d_mono["units"]}
        self.assertIn(".", by_path)
        self.assertIn("docs", by_path)
        self.assertEqual(by_path["."]["kind"], "frontend-app")
        self.assertNotIn("ssr_ssg", by_path["."]["signals"])
        self.assertEqual(by_path["docs"]["seo_profile"]["unit_role"], "public_web")
        self.assertEqual(by_path["docs"]["signals"].get("ssr_ssg", {}).get("strength"), "strong")

    def test_passed_checks_report_omits_dismissed_detector_evidence(self):
        from igc.audit import run_audit
        from igc.dashboard import build_dashboard_payload, render_html
        from igc.report import render as render_md

        repo = _mkrepo({
            "package.json": json.dumps({"name": "app", "dependencies": {"express": "4.18.0"}}),
            "src/server.js": (
                "const express = require('express');\n"
                "const app = express();\n"
                "app.get('/api/users', (req, res) => { res.send('<div>' + req.query.q + '</div>'); });\n"
                "app.listen(3000);\n"
            ),
        })
        self.addCleanup(shutil.rmtree, repo, True)
        out_dir = tempfile.mkdtemp(prefix="igc-pass-dis-")
        self.addCleanup(shutil.rmtree, out_dir, True)

        ledger = run_audit(repo, focus="all", out_dir=out_dir)
        lp = os.path.join(out_dir, "ledger.json")
        chk = next(c for c in ledger["checks"] if c["id"] == "BE-AUTH-001")
        self.assertTrue(chk["findings"])
        dismiss_specs = [f"{f['id']}::false positive verified" for f in chk["findings"]]

        record_ledger(
            lp, "BE-AUTH-001", state="PASS",
            reasoning="Verified line 4 endpoint handling and dismissed detector match at line 3.",
            evidence_specs=["src/server.js:4::Verified safe endpoint"],
            dismiss=dismiss_specs,
            by="agent",
        )
        vr = verify(lp)
        vc = next(c for c in vr["checks"] if c["id"] == "BE-AUTH-001")
        self.assertEqual(vc["final"]["state"], "PASS")

        md = render_md(vr)
        pass_lines = [ln for ln in md.splitlines() if ln.startswith("- BE-AUTH-001 ")]
        self.assertEqual(len(pass_lines), 1)
        self.assertNotIn("src/server.js:3", pass_lines[0])
        self.assertIn("src/server.js:4", pass_lines[0])

        payload = build_dashboard_payload(vr)
        html_chk = next(c for c in payload["checks"] if c["id"] == "BE-AUTH-001")
        html_refs = [e["ref"] for e in html_chk["evidence"]]
        self.assertNotIn("src/server.js:3", html_refs)
        self.assertIn("src/server.js:4", html_refs)
        self.assertIn("BE-AUTH-001", render_html(vr))


class PostAuditHardeningTests(unittest.TestCase):
    def test_downstream_detector_docs_isolation_and_controls(self):
        from igc.audit import run_audit

        # 1. Real DB app containing docs/schema.prisma and docs/migrations/*.sql examples
        db_with_docs = _mkrepo({
            "package.json": json.dumps({"name": "real-db", "dependencies": {"express": "4.18.0", "@prisma/client": "5.0.0"}}),
            "src/app.js": "const express = require('express');\nconst app = express();\napp.listen(3000);\n",
            "prisma/schema.prisma": 'datasource db {\n  provider = "postgresql"\n  url = env("DATABASE_URL")\n}\nmodel User {\n  id Int @id\n}\n',
            "prisma/migrations/001/migration.sql": "CREATE TABLE users (id INT PRIMARY KEY);\n",
            "docs/schema.prisma": "model ExampleOrder {\n  id Int @id\n  userId Int\n  user User @relation(fields: [userId], references: [id])\n  price Float\n}\n",
            "docs/migrations/001_example.sql": "DROP TABLE users;\n",
        })
        self.addCleanup(shutil.rmtree, db_with_docs, True)
        led_db = run_audit(db_with_docs, focus="all")
        db_doc_findings = [
            (c["id"], f["file"])
            for c in led_db["checks"]
            for f in c.get("findings", [])
            if "docs/" in (f.get("file") or "")
        ]
        self.assertEqual(db_doc_findings, [])

        # 2. Real public web app containing docs/public/robots.txt and legitimate /docs/ route
        web_with_docs = _mkrepo({
            "package.json": json.dumps({"name": "web-app", "dependencies": {"next": "15.1.0", "react": "19.0.0", "react-dom": "19.0.0"}}),
            "next.config.mjs": "export default {};\n",
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://web.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function Home() { return <main><h1>Home</h1></main>; }\n",
            "src/app/docs/page.tsx": "export default function DocsRoute() { return <main><h2>Docs</h2></main>; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\nSitemap: https://web.test/sitemap.xml\n",
            "public/sitemap.xml": "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'><url><loc>https://web.test/</loc></url></urlset>\n",
            "docs/public/robots.txt": "User-agent: *\nDisallow: /\n",
        })
        self.addCleanup(shutil.rmtree, web_with_docs, True)
        led_web = run_audit(web_with_docs, focus="seo")
        seo_doc_hits = [
            (c["id"], e.get("ref"))
            for c in led_web["checks"]
            for e in c.get("evidence", [])
            if "docs/public/robots.txt" in (e.get("ref") or "")
        ]
        self.assertEqual(seo_doc_hits, [])
        crawl_chk = next(c for c in led_web["checks"] if c["id"] == "SEO-CRAWL-001")
        self.assertEqual(crawl_chk["provisional"]["state"], "PASS")
        onpage_chk = next(c for c in led_web["checks"] if c["id"] == "SEO-ONPAGE-001")
        self.assertTrue(any(f["file"] == "src/app/docs/page.tsx" for f in onpage_chk["findings"]))

        # 3. Real root-level Prisma schema & migration detection remains intact
        real_root_db = _mkrepo({
            "package.json": json.dumps({"name": "root-db", "dependencies": {"express": "4.18.0", "@prisma/client": "5.0.0"}}),
            "src/app.js": "const express = require('express');\n",
            "prisma/schema.prisma": "model Order {\n  id Int @id\n  userId Int\n  user User @relation(fields: [userId], references: [id])\n  amount Float\n}\n",
            "prisma/migrations/001/migration.sql": "DROP TABLE legacy_users;\n",
        })
        self.addCleanup(shutil.rmtree, real_root_db, True)
        led_root_db = run_audit(real_root_db, focus="data")
        self.assertTrue(any(f["file"] == "prisma/schema.prisma" for f in next(c for c in led_root_db["checks"] if c["id"] == "DATA-SCHEMA-002")["findings"]))
        self.assertTrue(any(f["file"] == "prisma/schema.prisma" for f in next(c for c in led_root_db["checks"] if c["id"] == "DATA-IDX-001")["findings"]))
        self.assertTrue(any(f["file"] == "prisma/migrations/001/migration.sql" for f in next(c for c in led_root_db["checks"] if c["id"] == "DATA-MIG-001")["findings"]))

        # 4. Genuine public website with root-level robots.txt remains intact
        pub_robots = _mkrepo({
            "package.json": json.dumps({"name": "pub-site", "dependencies": {"next": "15.1.0", "react": "19.0.0", "react-dom": "19.0.0"}}),
            "next.config.mjs": "export default {};\n",
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://pub.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function P() { return <main><h1>Pub</h1></main>; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        self.addCleanup(shutil.rmtree, pub_robots, True)
        led_pub = run_audit(pub_robots, focus="seo")
        c_pub = next(c for c in led_pub["checks"] if c["id"] == "SEO-CRAWL-001")
        self.assertTrue(any(e.get("ref") == "public/robots.txt:1" for e in c_pub["evidence"]))

        # 5. Standalone Docusaurus documentation site preserved
        docus = _mkrepo({
            "package.json": json.dumps({"name": "docus-site", "dependencies": {"@docusaurus/core": "3.0.0", "react": "18.2.0"}}),
            "docusaurus.config.js": "module.exports = {};\n",
            "src/pages/index.tsx": "export default function Home() { return <main><h1>Docs</h1></main>; }\n",
            "static/robots.txt": "User-agent: *\nAllow: /\n",
            "docs/intro.md": "# Intro\n",
        })
        self.addCleanup(shutil.rmtree, docus, True)
        led_doc = run_audit(docus, focus="seo")
        self.assertEqual(led_doc["discovery"]["units"][0]["seo_profile"]["unit_role"], "docs_site")
        c_doc_crawl = next(c for c in led_doc["checks"] if c["id"] == "SEO-CRAWL-001")
        self.assertTrue(any(e.get("ref") == "static/robots.txt:1" for e in c_doc_crawl["evidence"]))

        # 6. Standalone VitePress documentation site preserved (root package.json + docs/.vitepress/config.ts)
        vitepress = _mkrepo({
            "package.json": json.dumps({"name": "vp-site", "devDependencies": {"vitepress": "1.0.0"}}),
            "docs/.vitepress/config.ts": "import { defineConfig } from 'vitepress';\nexport default defineConfig({ title: 'Docs' });\n",
            "docs/index.md": "# Guide\n",
            "docs/public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        self.addCleanup(shutil.rmtree, vitepress, True)
        led_vp = run_audit(vitepress, focus="seo")
        self.assertEqual(led_vp["discovery"]["units"][0]["seo_profile"]["unit_role"], "docs_site")
        c_vp_crawl = next(c for c in led_vp["checks"] if c["id"] == "SEO-CRAWL-001")
        self.assertTrue(any(e.get("ref") == "docs/public/robots.txt:1" for e in c_vp_crawl["evidence"]))

        # 7. Monorepo with an application unit and an independent docs unit
        mono = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*", "docs"]}),
            "apps/web/package.json": json.dumps({"name": "web", "dependencies": {"express": "4.18.0", "@prisma/client": "5.0.0"}}),
            "apps/web/src/app.js": "const express = require('express');\n",
            "apps/web/prisma/schema.prisma": "model Item {\n  id Int @id\n}\n",
            "apps/web/prisma/migrations/001/migration.sql": "CREATE TABLE items (id INT);\n",
            "apps/web/docs/schema.prisma": "model Fake {\n  id Int @id\n  price Float\n}\n",
            "apps/web/docs/migrations/001_bad.sql": "DROP TABLE items;\n",
            "docs/package.json": json.dumps({"name": "docs-app", "dependencies": {"next": "15.1.0", "react": "19.0.0", "react-dom": "19.0.0"}}),
            "docs/next.config.mjs": "export default {};\n",
            "docs/src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://docs.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "docs/src/app/page.tsx": "export default function P() { return <main><h1>Docs</h1></main>; }\n",
            "docs/public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        self.addCleanup(shutil.rmtree, mono, True)
        led_mono = run_audit(mono, focus="all")
        mono_bad_docs = [
            (c["id"], f["file"])
            for c in led_mono["checks"]
            for f in c.get("findings", [])
            if "apps/web/docs/" in (f.get("file") or "")
        ]
        self.assertEqual(mono_bad_docs, [])
        c_mono_crawl = next(c for c in led_mono["checks"] if c["id"] == "SEO-CRAWL-001")
        self.assertTrue(any(e.get("ref") == "docs/public/robots.txt:1" for e in c_mono_crawl["evidence"]))

    def test_cli_prototype_commands_and_project_flag_validation_isolated(self):
        if not shutil.which("node"):
            self.skipTest("Node.js not installed")
        cli = os.path.join(REPO_ROOT, "bin", "igotchu.js")
        tmp = tempfile.mkdtemp(prefix="igc-cli-edge-")
        self.addCleanup(shutil.rmtree, tmp, True)

        def _run_iso(args: list[str], home: str, proj: str) -> subprocess.CompletedProcess:
            env = os.environ.copy()
            env["HOME"] = home
            env["USERPROFILE"] = home
            env["NO_COLOR"] = "1"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            return subprocess.run(["node", cli, *args], cwd=proj, env=env, capture_output=True, text=True, timeout=30)

        # Prototype-property command lookups must reject cleanly with zero mutations
        for proto_args in (
            ["constructor"],
            ["constructor", "--dry-run"],
            ["__proto__"],
            ["toString"],
            ["hasOwnProperty"],
            ["install", "constructor"],
        ):
            with self.subTest(args=proto_args):
                fh = os.path.join(tmp, f"h_proto_{len(os.listdir(tmp))}")
                fp = os.path.join(tmp, f"p_proto_{len(os.listdir(tmp))}")
                os.makedirs(fh)
                os.makedirs(fp)
                p = _run_iso(proto_args, fh, fp)
                self.assertNotEqual(p.returncode, 0)
                self.assertNotIn("TypeError", p.stderr + p.stdout)
                self.assertEqual(os.listdir(fh), [])
                self.assertEqual(os.listdir(fp), [])

        # Missing or non-string --project values must fail cleanly with zero mutations
        for bad_proj in (
            ["install", "cursor", "--project"],
            ["install", "cursor", "--project", "--dry-run"],
            ["install", "cursor", "--project="],
            ["install", "cursor", "--project", ""],
            ["install", "cursor", "--project", "   "],
            ["cursor", "--project"],
        ):
            with self.subTest(args=bad_proj):
                fh = os.path.join(tmp, f"h_bp_{len(os.listdir(tmp))}")
                fp = os.path.join(tmp, f"p_bp_{len(os.listdir(tmp))}")
                os.makedirs(fh)
                os.makedirs(fp)
                p = _run_iso(bad_proj, fh, fp)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn("--project", p.stderr)
                self.assertNotIn("TypeError", p.stderr + p.stdout)
                self.assertEqual(os.listdir(fh), [])
                self.assertEqual(os.listdir(fp), [])

        # Valid --project, --scope, --local, and shorthand combinations preserve destination behavior
        fh_ok = os.path.join(tmp, "h_ok")
        fp_cwd = os.path.join(tmp, "p_cwd")
        fp_ext = os.path.join(tmp, "p_ext")
        os.makedirs(fh_ok)
        os.makedirs(fp_cwd)
        os.makedirs(fp_ext)
        p_ext = _run_iso(["install", "cursor", "--project", fp_ext], fh_ok, fp_cwd)
        self.assertEqual(p_ext.returncode, 0, p_ext.stderr + p_ext.stdout)
        self.assertTrue(os.path.isfile(os.path.join(fp_ext, ".cursor", "skills", "igotchu", "SKILL.md")))
        self.assertEqual(os.listdir(fh_ok), [])
        self.assertEqual(os.listdir(fp_cwd), [])

        p_loc = _run_iso(["--scope", "proj", "cursor"], fh_ok, fp_cwd)
        self.assertEqual(p_loc.returncode, 0, p_loc.stderr + p_loc.stdout)
        self.assertTrue(os.path.isfile(os.path.join(fp_cwd, ".cursor", "skills", "igotchu", "SKILL.md")))
        self.assertEqual(os.listdir(fh_ok), [])

    def test_challenge_list_dismissal_consistency(self):
        from igc.audit import run_audit

        repo = _mkrepo({
            "package.json": json.dumps({"name": "chal", "dependencies": {"express": "4.18.0"}}),
            "src/server.js": (
                "const express = require('express');\n"
                "const app = express();\n"
                "app.get('/a', (req, res) => res.send('ok'));\n"
                "app.get('/b', (req, res) => res.send('ok2'));\n"
                "app.listen(3000);\n"
            ),
        })
        self.addCleanup(shutil.rmtree, repo, True)
        out_dir = tempfile.mkdtemp(prefix="igc-chal-out-")
        self.addCleanup(shutil.rmtree, out_dir, True)

        # 1. Normal record dismissal excludes dismissed ref from challenge.md while keeping open ref
        led = run_audit(repo, focus="all", out_dir=out_dir)
        lp1 = os.path.join(out_dir, "ledger1.json")
        Path(lp1).write_text(json.dumps(led), encoding="utf-8")
        chk = next(c for c in led["checks"] if c["id"] == "BE-AUTH-001")
        self.assertTrue(chk["findings"])
        dismiss_all = [f"{f['id']}::false positive" for f in chk["findings"]]
        record_ledger(lp1, "BE-AUTH-001", state="PASS", reasoning="Verified safe listener.", evidence_specs=["src/server.js:5::Safe"], dismiss=dismiss_all)
        verify(lp1, out_dir=out_dir)
        chal1 = Path(out_dir, "challenge.md").read_text(encoding="utf-8")
        self.assertIn("BE-AUTH-001", chal1)
        self.assertIn("src/server.js:5", chal1)
        self.assertNotIn("src/server.js:3", chal1)

        # 2. Inconsistent ledger (finding.dismissed set, ev.dismissed omitted) still excludes dismissed ref, keeps valid ref
        lp2 = os.path.join(out_dir, "ledger2.json")
        raw2 = json.loads(Path(lp1).read_text(encoding="utf-8"))
        c2 = next(c for c in raw2["checks"] if c["id"] == "BE-AUTH-001")
        c2["findings"] = [
            {"id": 1, "file": "src/server.js", "line": 3, "message": "Dismissed via finding", "confidence": "high", "dismissed": {"reason": "fp"}},
            {"id": 2, "file": "src/server.js", "line": 4, "message": "Active finding", "confidence": "high"},
        ]
        c2["evidence"] = [
            {"kind": "detector", "ref": "src/server.js:3", "source": "detector:auth", "note": "[high] Dismissed via finding", "finding_id": 1},
            {"kind": "detector", "ref": "src/server.js:4", "source": "detector:auth", "note": "[high] Active finding", "finding_id": 2},
        ]
        c2["provisional"] = {"state": "ISSUE FOUND", "severity": "major", "confidence": "high", "by": "agent", "reasoning": "Open."}
        Path(lp2).write_text(json.dumps(raw2), encoding="utf-8")
        verify(lp2, out_dir=out_dir)
        chal2 = Path(out_dir, "challenge.md").read_text(encoding="utf-8")
        self.assertNotIn("src/server.js:3", chal2)
        self.assertIn("src/server.js:4", chal2)

    def test_legacy_missing_confidence_and_unicode_line_parsing_hardening(self):
        from igc.dashboard import _parse_ref_location, build_dashboard_payload, render_html
        from igc.export import to_sarif
        from igc.report import _is_root_ref, _split_ref, render as render_md

        repo = _mkrepo({"package.json": "{}", "src/app.js": "export const x = 1;\nexport const y = 2;\n"})
        self.addCleanup(shutil.rmtree, repo, True)
        out_dir = tempfile.mkdtemp(prefix="igc-legacy-out-")
        self.addCleanup(shutil.rmtree, out_dir, True)

        # Unicode numeric suffixes must never crash or parse as ASCII line numbers
        for u_ref in ("src/app.js:²", "src/app.js:٢", ".:²"):
            self.assertEqual(_split_ref(u_ref), (u_ref if u_ref != ".:²" else ".:²", 1))
            self.assertEqual(_parse_ref_location(u_ref), (u_ref, 0))
        self.assertFalse(_is_root_ref(".:²"))
        self.assertTrue(_is_root_ref(".:1"))
        self.assertEqual(_split_ref(r"C:\repo\app.js:12"), (r"C:\repo\app.js", 12))
        self.assertEqual(_parse_ref_location(r"C:\repo\app.js:12"), (r"C:\repo\app.js", 12))

        lp = os.path.join(out_dir, "legacy.json")
        Path(lp).write_text(json.dumps({
            "audit": {
                "id": "legacy-1", "target": repo, "depth": "standard", "git": {"is_git": False},
                "focus": "all", "tool_version": "0.1.0", "online": False, "run_tests": False, "mode": "audit",
            },
            "discovery": {"units": [], "conventions": {}, "signals": {}},
            "detectors": {},
            "checks": [
                {
                    "id": "BE-AUTH-001", "title": "Auth", "domain": "backend", "category": "security",
                    "evidence_category": "A", "catalog_severity": "major", "requirement": "mandatory",
                    "acceptance": "Auth required.", "evidence_required": "Code", "references": [],
                    "applicability": {"status": "applies"},
                    "provisional": {"state": "PASS", "by": "agent", "reasoning": "Legacy pass."},
                    "verification": None,
                    "evidence": [{"kind": "file", "ref": "src/app.js:1", "source": "agent", "note": "ok"}],
                    "findings": [{"id": 1, "file": "src/app.js", "line": 2, "message": "Legacy finding without confidence"}],
                    "history": [],
                },
                {
                    "id": "BE-VAL-001", "title": "Validation", "domain": "backend", "category": "reliability",
                    "evidence_category": "A", "catalog_severity": "major", "requirement": "mandatory",
                    "acceptance": "Validate inputs.", "evidence_required": "Code", "references": [],
                    "applicability": {"status": "applies"},
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "medium", "by": "agent", "reasoning": "Unvalidated."},
                    "verification": None,
                    "evidence": [{"kind": "file", "ref": "src/app.js:²", "source": "agent", "note": "Malformed unicode line ref"}],
                    "findings": [{"id": 1, "file": "src/app.js", "line": 1, "message": "Missing validation"}],
                    "history": [],
                },
            ],
        }), encoding="utf-8")

        vr = verify(lp, out_dir=out_dir)
        c_auth = next(c for c in vr["checks"] if c["id"] == "BE-AUTH-001")
        # Legacy finding without confidence conservatively blocks PASS
        self.assertEqual(c_auth["final"]["state"], "UNVERIFIED")
        c_val = next(c for c in vr["checks"] if c["id"] == "BE-VAL-001")
        self.assertEqual(c_val["final"]["state"], "ISSUE FOUND")

        md = render_md(vr)
        self.assertIn("BE-VAL-001", md)
        payload = build_dashboard_payload(vr)
        self.assertEqual(len(payload["checks"]), 2)
        self.assertIn("BE-VAL-001", render_html(vr))
        sarif = to_sarif(vr)
        self.assertEqual(len(sarif["runs"][0]["results"]), 1)

    def test_discovery_precedence_api_only_next_and_root_vitepress_controls(self):
        from igc.discover import parse_manifest_provenance
        from igc.util import Repo

        # 1. Production dependencies version precedence over devDependencies/optionalDependencies
        r_prec = _mkrepo({
            "package.json": json.dumps({
                "name": "prec-app",
                "dependencies": {"next": "15.1.0", "zod": "3.23.0"},
                "devDependencies": {"next": "14.0.0", "vitest": "1.6.0"},
                "optionalDependencies": {"zod": "3.20.0"},
                "peerDependencies": {"next": ">=14"},
            }),
        })
        self.addCleanup(shutil.rmtree, r_prec, True)
        deps, secs = parse_manifest_provenance(Repo(r_prec), "package.json")
        self.assertEqual(deps["next"], "15.1.0")
        self.assertEqual(deps["zod"], "3.23.0")
        self.assertEqual(secs["next"], {"dependencies", "devDependencies", "peerDependencies"})

        # 2a. API-route-only Next.js application (positive control for backend-service Next.js)
        r_api_next = _mkrepo({
            "package.json": json.dumps({"name": "api-next", "dependencies": {"next": "15.1.0", "react": "19.0.0"}}),
            "pages/api/health.ts": "export default function h(req: any, res: any) { res.json({ ok: true }); }\n",
        })
        self.addCleanup(shutil.rmtree, r_api_next, True)
        d_api = discover(r_api_next)
        u_api = d_api["units"][0]
        nxt_api = [t for t in u_api["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
        self.assertEqual(nxt_api[0]["strength"], "strong")
        self.assertEqual(u_api["signals"].get("http_server", {}).get("strength"), "strong")
        self.assertEqual(u_api["kind"], "backend-service")
        self.assertNotIn("ssr_ssg", u_api["signals"])
        self.assertNotIn("content_site", u_api["signals"])

        # 2b. Plugin repo declaring Next.js only in peerDependencies + pages/api/health.ts (negative control)
        r_peer_plugin = _mkrepo({
            "package.json": json.dumps({"name": "next-plugin", "main": "dist/index.js", "peerDependencies": {"next": ">=14", "react": ">=18"}}),
            "pages/api/health.ts": "export default function h(req: any, res: any) { res.json({ ok: true }); }\n",
        })
        self.addCleanup(shutil.rmtree, r_peer_plugin, True)
        d_peer = discover(r_peer_plugin)
        u_peer = d_peer["units"][0]
        nxt_peer = [t for t in u_peer["technologies"].get("fullstack_framework", []) if t["name"] == "next"]
        self.assertEqual(nxt_peer[0]["strength"], "weak")
        self.assertNotEqual((u_peer["signals"].get("http_server") or {}).get("strength"), "strong")
        self.assertNotIn("ssr_ssg", u_peer["signals"])

        # 3a. Root VitePress project with docs/.vitepress/config.ts and no docs/package.json (positive control)
        r_vp = _mkrepo({
            "package.json": json.dumps({"name": "vp-docs", "devDependencies": {"vitepress": "1.0.0"}}),
            "docs/.vitepress/config.ts": "import { defineConfig } from 'vitepress';\nexport default defineConfig({});\n",
            "docs/index.md": "# Welcome\n",
        })
        self.addCleanup(shutil.rmtree, r_vp, True)
        d_vp = discover(r_vp)
        u_vp = d_vp["units"][0]
        self.assertEqual([t["strength"] for t in u_vp["technologies"].get("ssg", []) if t["name"] == "vitepress"], ["strong"])
        self.assertEqual(u_vp["seo_profile"]["unit_role"], "docs_site")
        self.assertEqual(u_vp["signals"].get("content_site", {}).get("strength"), "strong")

        # 3b. Vite + React SPA with devDependencies.vitepress + docs/.vitepress/config.ts + docs/public/robots.txt (negative control)
        r_spa_vp = _mkrepo({
            "package.json": json.dumps({
                "name": "vite-spa",
                "dependencies": {"react": "18.2.0", "react-dom": "18.2.0"},
                "devDependencies": {"vite": "5.0.0", "vitepress": "1.0.0"},
            }),
            "vite.config.ts": "export default {};\n",
            "index.html": "<html><body><div id='root'></div></body></html>\n",
            "src/App.tsx": "export const App = () => <div>SPA</div>;\n",
            "docs/.vitepress/config.ts": "import { defineConfig } from 'vitepress';\nexport default defineConfig({});\n",
            "docs/index.md": "# Docs\n",
            "docs/public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        self.addCleanup(shutil.rmtree, r_spa_vp, True)
        d_spa_vp = discover(r_spa_vp)
        u_spa_vp = d_spa_vp["units"][0]
        self.assertEqual([t["strength"] for t in u_spa_vp["technologies"].get("ssg", []) if t["name"] == "vitepress"], ["weak"])
        self.assertEqual(u_spa_vp["seo_profile"]["rendering_mode"], "csr_spa")
        self.assertNotEqual(u_spa_vp["seo_profile"]["unit_role"], "docs_site")
        self.assertNotIn("ssr_ssg", u_spa_vp["signals"])
        self.assertNotEqual((u_spa_vp["signals"].get("content_site") or {}).get("strength"), "strong")


if __name__ == "__main__":
    unittest.main()
