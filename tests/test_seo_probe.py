"""Phase 4 tests: stdlib runtime SEO probe, redirect chains, soft-404s, SSRF safety, and optional browser probe."""
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import helpers  # noqa: F401 - puts skills/igotchu/scripts on sys.path

from igc.probe import ProbeRefused, _guard, probe_browser, probe_seo


def _make_server(routes_fn):
    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            routes_fn(self)

        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{srv.server_port}"


class SeoProbeAndSsrfTests(unittest.TestCase):
    def test_healthy_robots_sitemap_headers_and_404(self):
        def handle(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.send_header("Content-Type", "text/plain")
                h.end_headers()
                h.wfile.write(b"User-agent: *\nAllow: /\nSitemap: /sitemap.xml\n")
            elif h.path == "/sitemap.xml":
                h.send_response(200)
                h.send_header("Content-Type", "application/xml")
                h.end_headers()
                port = h.server.server_port
                h.wfile.write(
                    f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    f'<url><loc>http://127.0.0.1:{port}/</loc><lastmod>2026-01-01</lastmod></url></urlset>'.encode("utf-8")
                )
            elif h.path == "/":
                h.send_response(200)
                h.send_header("Content-Type", "text/html; charset=utf-8")
                h.send_header("Link", '<https://example.test/>; rel="canonical"')
                h.end_headers()
                h.wfile.write(
                    b"<!doctype html><html><head><title>Acme Home</title>"
                    b'<meta name="description" content="Acme platform">'
                    b'<link rel="canonical" href="https://example.test/">'
                    b'<link rel="alternate" hreflang="en" href="https://example.test/">'
                    b'<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization"}</script>'
                    b"</head><body><h1>Acme Home</h1></body></html>"
                )
            else:
                h.send_response(404)
                h.end_headers()

        srv, base = _make_server(handle)
        try:
            r = probe_seo(base, paths=["/"])
            self.assertEqual(r["state"], "PASS", r)
            self.assertTrue(r["robots"]["present"])
            self.assertFalse(r["robots"]["disallow_all"])
            self.assertTrue(r["sitemap"]["xml_valid"])
            self.assertEqual(r["sitemap"]["url_count"], 1)
            self.assertEqual(r["canary_404"]["verdict"], "proper_404")
            self.assertEqual(r["pages"][0]["html"]["title"], "Acme Home")
            self.assertEqual(r["pages"][0]["headers"]["link_canonical"], ["https://example.test/"])
            self.assertEqual(r["pages"][0]["html"]["json_ld_count"], 1)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_redirect_limit_soft404_streaming_200_and_malformed_sitemap(self):
        def handle(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"User-agent: *\nDisallow: /\n")
            elif h.path == "/sitemap.xml":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<urlset><broken>")
            elif h.path.startswith("/hop"):
                n = int(h.path.replace("/hop", ""))
                h.send_response(302)
                h.send_header("Location", f"/hop{n + 1}" if n < 8 else "/target")
                h.end_headers()
            elif h.path == "/target":
                h.send_response(200)
                h.send_header("X-Robots-Tag", "noindex")
                h.end_headers()
                h.wfile.write(b"<html><head><title>Target</title></head><body><h1>T</h1></body></html>")
            elif h.path == "/__igotchu_404_canary__":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b'<html><head><meta name="robots" content="noindex"></head><body>Not found shell</body></html>')
            else:
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>Home</title></head><body></body></html>")

        srv, base = _make_server(handle)
        try:
            r = probe_seo(base, paths=["/hop1"])
            self.assertEqual(r["state"], "ISSUE FOUND")
            self.assertTrue(r["robots"]["disallow_all"])
            self.assertFalse(r["sitemap"]["xml_valid"])
            self.assertEqual(len(r["pages"][0]["redirect_hops"]), 5)
            self.assertEqual(r["canary_404"]["verdict"], "streaming_soft_200_noindex")
            self.assertTrue(any("exceeded max 5" in iss for iss in r["issues"]))
        finally:
            srv.shutdown()
            srv.server_close()

        # Confirmed soft-404 returning 200 without noindex
        def handle_soft404(h):
            h.send_response(200)
            h.end_headers()
            h.wfile.write(b"<html><head><title>App</title></head><body>Oops missing page</body></html>")

        srv2, base2 = _make_server(handle_soft404)
        try:
            r2 = probe_seo(base2, paths=["/"])
            self.assertEqual(r2["canary_404"]["verdict"], "confirmed_soft_404")
            self.assertEqual(r2["state"], "ISSUE FOUND")
        finally:
            srv2.shutdown()
            srv2.server_close()

    def test_redirect_and_sitemap_ssrf_blocked(self):
        # 1. Direct _guard bypass attempts must all fail
        for bad_url in (
            "http://169.254.169.254/latest/meta-data/",
            "http://2852039166/latest/meta-data/",
            "http://0177.0.0.1/",
            "http://user:pass@127.0.0.1/",
            "file:///etc/passwd",
            "gopher://127.0.0.1:6379/_INFO",
            "http://evil.example/admin",
        ):
            with self.assertRaises(ProbeRefused, msg=bad_url):
                _guard(bad_url)

        # 2. Allowlisted hostname DNS rebinding to metadata/private IP must fail
        with patch("igc.probe.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("169.254.169.254", 80))]):
            with self.assertRaises(ProbeRefused):
                _guard("http://staging.example.test/", allow_hosts=["staging.example.test"])

        # 3. Server returning redirect to external or metadata IP must raise ProbeRefused BEFORE requesting destination
        requested_urls = []

        def handle_redir(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"User-agent: *\nAllow: /\n")
            elif h.path == "/sitemap.xml":
                h.send_response(404)
                h.end_headers()
            elif h.path == "/ssrf-meta":
                h.send_response(302)
                h.send_header("Location", "http://169.254.169.254/latest/meta-data/")
                h.end_headers()
            elif h.path == "/ssrf-scheme":
                h.send_response(302)
                h.send_header("Location", "file:///etc/passwd")
                h.end_headers()
            elif h.path == "/ssrf-proto-rel":
                h.send_response(302)
                h.send_header("Location", "//evil.example/callback")
                h.end_headers()
            else:
                h.send_response(404)
                h.end_headers()

        srv, base = _make_server(handle_redir)
        try:
            for trap in ("/ssrf-meta", "/ssrf-scheme", "/ssrf-proto-rel"):
                with self.assertRaises(ProbeRefused, msg=trap):
                    probe_seo(base, paths=[trap])
        finally:
            srv.shutdown()
            srv.server_close()

        # 4. Sitemap containing SSRF / cross-origin entries must never issue HTTP requests to refused hosts
        def handle_sm_ssrf(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"User-agent: *\nAllow: /\n")
            elif h.path == "/sitemap.xml":
                h.send_response(200)
                h.end_headers()
                port = h.server.server_port
                h.wfile.write(
                    (
                        '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                        "<url><loc>http://169.254.169.254/latest/meta-data/</loc></url>"
                        "<url><loc>http://evil.example/phish</loc></url>"
                        "<url><loc>file:///etc/passwd</loc></url>"
                        f"<url><loc>http://127.0.0.1:{port}/ok</loc></url>"
                        "</urlset>"
                    ).encode("utf-8")
                )
            elif h.path in ("/", "/ok"):
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>OK</title></head><body><h1>OK</h1></body></html>")
            else:
                h.send_response(404)
                h.end_headers()

        srv3, base3 = _make_server(handle_sm_ssrf)
        orig_get = __import__("igc.probe", fromlist=["_get"])._get

        def spy_get(url, *args, **kwargs):
            requested_urls.append(url)
            return orig_get(url, *args, **kwargs)

        try:
            with patch("igc.probe._get", side_effect=spy_get):
                r3 = probe_seo(base3, paths=["/"])
            self.assertEqual(r3["state"], "ISSUE FOUND")
            self.assertGreaterEqual(len(r3["sitemap"]["refused_urls"]), 3)
            self.assertFalse(any("169.254.169.254" in u or "evil.example" in u or "file://" in u for u in requested_urls))
            self.assertTrue(any(u.endswith("/ok") for u in requested_urls))
        finally:
            srv3.shutdown()
            srv3.server_close()

    def test_cli_probe_seo_records_ledger_and_browser_blocks_when_unavailable(self):
        def handle(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"User-agent: *\nAllow: /\n")
            elif h.path == "/sitemap.xml":
                h.send_response(200)
                h.end_headers()
                port = h.server.server_port
                h.wfile.write(f'<?xml version="1.0"?><urlset><url><loc>http://127.0.0.1:{port}/</loc></url></urlset>'.encode("utf-8"))
            elif h.path == "/":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>Site</title></head><body><h1>Site</h1></body></html>")
            else:
                h.send_response(404)
                h.end_headers()

        srv, base = _make_server(handle)
        try:
            repo = helpers.materialize("static-site")
            led = helpers.audit(repo, "--focus", "seo")["_path"]
            p = helpers.igc("probe", "seo", "--base-url", base, "--ledger", led)
            self.assertEqual(p.returncode, 0)
            helpers.igc("verify", led)
            c = helpers.check(helpers.load(led), "SEO-B-001")
            self.assertEqual(c["final"]["state"], "PASS")
            self.assertEqual(c["evidence"][-1]["kind"], "runtime")

            # Missing optional browser tools must return BLOCKED, never PASS
            with patch("igc.probe.shutil.which", return_value=None), patch("igc.probe.importlib.util.find_spec", return_value=None):
                br = probe_browser(base, ["/"])
            self.assertEqual(br["state"], "BLOCKED")
            self.assertIn("CrUX", br["limitations"])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_dns_rebinding_pinned_ip_browser_origin_and_secondary_failures(self):
        import socket as _sock
        from igc.probe import _browser_request_allowed, _get

        # 1. DNS-rebinding TOCTOU test: _guard resolves once; _get connects via pinned IP without re-resolving
        srv, base = _make_server(lambda h: (h.send_response(200), h.end_headers(), h.wfile.write(b"ok")))
        port = srv.server_port
        try:
            dns_calls = []

            def fake_getaddrinfo(host, p, *a, **kw):
                dns_calls.append(host)
                if len(dns_calls) == 1:
                    return [(_sock.AF_INET, _sock.SOCK_STREAM, 6, "", ("93.184.216.34", port))]
                return [(_sock.AF_INET, _sock.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

            attempted_ips = []

            def fake_connect_pinned(pinned_addrs, timeout=5.0, source_address=None):
                attempted_ips.extend(pinned_addrs)
                raise OSError("Simulated public IP unreachable in offline test")

            with patch("igc.probe.socket.getaddrinfo", side_effect=fake_getaddrinfo):
                pinned = _guard(f"http://rebind.example:{port}/", allow_hosts=["rebind.example"])
                self.assertEqual(pinned[0][3], ("93.184.216.34", port))
                with patch("igc.probe._connect_pinned", side_effect=fake_connect_pinned):
                    with self.assertRaises(OSError):
                        _get(f"http://rebind.example:{port}/", pinned_addrs=pinned)
            # getaddrinfo was called only once (in _guard), never re-resolved to loopback 127.0.0.1 in _get
            self.assertEqual(len(dns_calls), 1)
            self.assertEqual(attempted_ips[0][3][0], "93.184.216.34")
            self.assertNotIn("127.0.0.1", [x[3][0] for x in attempted_ips])
        finally:
            srv.shutdown()
            srv.server_close()

        # Numeric IP obfuscation, userinfo, and mapped IPv6 must still be refused
        for bad in (
            "http://2130706433/",
            "http://0177.0.0.1/",
            "http://user:pass@127.0.0.1:8000/",
            "http://[::ffff:169.254.169.254]/",
            "ftp://127.0.0.1/",
        ):
            with self.assertRaises(ProbeRefused):
                _guard(bad)

        # 2. Strict browser origin equality
        self.assertTrue(_browser_request_allowed("https://app.com/pricing", "https://app.com"))
        self.assertTrue(_browser_request_allowed("about:blank", "https://app.com"))
        self.assertFalse(_browser_request_allowed("https://app.com.evil.com/steal", "https://app.com"))
        self.assertFalse(_browser_request_allowed("https://app.com:8443/steal", "https://app.com"))
        self.assertFalse(_browser_request_allowed("http://app.com/downgrade", "https://app.com"))
        self.assertFalse(_browser_request_allowed("https://app.com@evil.com/x", "https://app.com"))

        # 3. Secondary path failure, HTTP 500 on 404 canary, 302 redirect on 404 canary, and external Sitemap in robots.txt on localhost
        def handle_mixed(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"User-agent: *\nAllow: /\nSitemap: https://prod.example.com/sitemap.xml\n")
            elif h.path == "/sitemap.xml":
                h.send_response(200)
                h.end_headers()
                p = h.server.server_port
                h.wfile.write(f'<?xml version="1.0"?><urlset><url><loc>http://127.0.0.1:{p}/</loc></url></urlset>'.encode())
            elif h.path == "/":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>OK</title></head><body><h1>OK</h1></body></html>")
            elif h.path == "/broken":
                h.connection.close()  # triggers ConnectionResetError / HTTPException on secondary path
            elif h.path == "/__igotchu_404_canary__":
                h.send_response(500)
                h.end_headers()
                h.wfile.write(b"Internal Server Error")
            else:
                h.send_response(404)
                h.end_headers()

        srv2, base2 = _make_server(handle_mixed)
        try:
            r_mixed = probe_seo(base2, paths=["/", "/broken"])
            self.assertEqual(r_mixed["state"], "ISSUE FOUND")
            self.assertIn("/broken", r_mixed["failed_paths"])
            self.assertEqual(r_mixed["canary_404"]["verdict"], "http_500_error")
            # External Sitemap in robots.txt while probing localhost produces a warning/skipped item, NEVER an SSRF refused finding
            self.assertTrue(r_mixed["sitemap"]["skipped_external_sitemaps"])
            self.assertFalse(any("ssrf" in x.lower() for x in r_mixed["issues"]))
        finally:
            srv2.shutdown()
            srv2.server_close()

        # Secondary path network error alone keeps state UNVERIFIED (never PASS), and canary 302 redirect fails
        def handle_canary_redir(h):
            if h.path == "/robots.txt":
                h.send_response(200); h.end_headers(); h.wfile.write(b"User-agent: *\nAllow: /\n")
            elif h.path == "/sitemap.xml":
                h.send_response(200); h.end_headers()
                p = h.server.server_port
                h.wfile.write(f'<?xml version="1.0"?><urlset><url><loc>http://127.0.0.1:{p}/</loc></url></urlset>'.encode())
            elif h.path == "/":
                h.send_response(200); h.end_headers(); h.wfile.write(b"<html><head><title>OK</title></head><body><h1>OK</h1></body></html>")
            elif h.path == "/__igotchu_404_canary__":
                h.send_response(302); h.send_header("Location", "/"); h.end_headers()
            else:
                h.send_response(404); h.end_headers()

        srv3, base3 = _make_server(handle_canary_redir)
        try:
            r_redir = probe_seo(base3, paths=["/"])
            self.assertEqual(r_redir["state"], "ISSUE FOUND")
            self.assertIn("redirect", r_redir["canary_404"]["verdict"])
        finally:
            srv3.shutdown()
            srv3.server_close()

    def test_proxy_env_bypass_prevented_and_record_probe_diagnostics(self):
        import http.client
        import json
        import shutil
        import socket as _sock
        import ssl
        from igc.probe import _fetch_trace, _get, record_probe

        received_reqs = []
        proxy_hits = []

        def handle_origin(h):
            received_reqs.append((h.path, h.headers.get("Host")))
            if h.path == "/redir":
                h.send_response(302)
                h.send_header("Location", "http://169.254.169.254/latest/meta-data/")
                h.end_headers()
                return
            h.send_response(200)
            h.end_headers()
            h.wfile.write(b"ok")

        def handle_proxy(h):
            proxy_hits.append((h.command, h.path))
            h.send_response(500)
            h.end_headers()

        srv_origin, _ = _make_server(handle_origin)
        srv_proxy, proxy_url = _make_server(handle_proxy)
        port = srv_origin.server_port
        try:
            pinned_http = [(_sock.AF_INET, _sock.SOCK_STREAM, 6, ("127.0.0.1", port))]
            proxy_env = {
                "HTTP_PROXY": proxy_url,
                "HTTPS_PROXY": proxy_url,
                "http_proxy": proxy_url,
                "https_proxy": proxy_url,
            }
            with patch.dict(os.environ, proxy_env):
                # 1. HTTP direct pinned call ignores HTTP_PROXY / HTTPS_PROXY and sends origin-relative path
                status, _hdrs, body = _get(f"http://rebind.example:{port}/ping?a=1", read_body=True, pinned_addrs=pinned_http)
                self.assertEqual(status, 200)
                self.assertEqual(body, "ok")
                self.assertEqual(proxy_hits, [])
                self.assertEqual(received_reqs[0], ("/ping?a=1", f"rebind.example:{port}"))

                # Redirect destination remains guarded under proxy env vars
                with self.assertRaises(ProbeRefused):
                    _fetch_trace(f"http://127.0.0.1:{port}/redir", max_hops=5)

                # 2. HTTPS direct pinned connection does not issue CONNECT or rewrite URL to proxy,
                #    connects directly to pinned IP, and passes original hostname for TLS SNI.
                tunnel_calls = []
                https_requests = []
                sni_hosts = []
                pinned_connect_ips = []

                class _DummySock:
                    def settimeout(self, t):
                        pass
                    def setsockopt(self, *args):
                        pass
                    def makefile(self, mode, *args, **kwargs):
                        import io
                        return io.BytesIO(
                            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 8\r\n\r\nhttps-ok"
                        )
                    def close(self):
                        pass

                def fake_getresponse(self_c):
                    r = http.client.HTTPResponse(self_c.sock)
                    r.begin()
                    return r

                orig_set_tunnel = http.client.HTTPSConnection.set_tunnel
                def rec_tunnel(self_conn, *args, **kwargs):
                    tunnel_calls.append(args)
                    return orig_set_tunnel(self_conn, *args, **kwargs)

                def fake_connect_pinned(addrs, timeout=5.0, source_address=None):
                    pinned_connect_ips.extend([a[3][0] for a in addrs])
                    return _DummySock()

                def fake_wrap(self_ctx, sock, server_hostname=None, **kwargs):
                    sni_hosts.append(server_hostname)
                    return sock

                def fake_request(self_conn, method, url, body=None, headers=None, encode_chunked=False):
                    https_requests.append((method, url, self_conn.host, (headers or {}).get("Host"), getattr(self_conn, "_tunnel_host", None)))
                    if getattr(self_conn, "sock", None) is None:
                        self_conn.connect()

                pinned_https = [(_sock.AF_INET, _sock.SOCK_STREAM, 6, ("93.184.216.34", 8443))]
                with patch.object(http.client.HTTPSConnection, "set_tunnel", rec_tunnel), \
                     patch("igc.probe._connect_pinned", side_effect=fake_connect_pinned), \
                     patch.object(ssl.SSLContext, "wrap_socket", fake_wrap), \
                     patch.object(http.client.HTTPSConnection, "request", fake_request), \
                     patch.object(http.client.HTTPSConnection, "getresponse", fake_getresponse):
                    st_https, _hdr_h, body_h = _get("https://rebind.example:8443/secure", read_body=True, pinned_addrs=pinned_https)
                self.assertEqual(st_https, 200)
                self.assertEqual(body_h, "https-ok")
                self.assertEqual(proxy_hits, [])
                self.assertEqual(tunnel_calls, [])
                self.assertEqual(pinned_connect_ips, ["93.184.216.34"])
                self.assertEqual(sni_hosts, ["rebind.example"])
                self.assertEqual(https_requests[0][:3], ("GET", "/secure", "rebind.example"))
                self.assertIsNone(https_requests[0][4])
        finally:
            srv_origin.shutdown()
            srv_origin.server_close()
            srv_proxy.shutdown()
            srv_proxy.server_close()

        # 3. End-to-end probe_seo -> record_probe preserves failed_paths, warnings, external sitemap notice, and streaming_soft_200_noindex
        def handle_diag(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"User-agent: *\nAllow: /\nSitemap: https://prod.example.com/sitemap.xml\n")
            elif h.path == "/":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>Home</title></head><body><h1>Home</h1></body></html>")
            elif h.path == "/slow":
                h.connection.close()
            elif h.path == "/__igotchu_404_canary__":
                h.send_response(200)
                h.send_header("X-Robots-Tag", "noindex")
                h.end_headers()
                h.wfile.write(b"<html><body>Not found</body></html>")
            else:
                h.send_response(404)
                h.end_headers()

        srv_diag, base_diag = _make_server(handle_diag)
        try:
            probe_res = probe_seo(base_diag, paths=["/", "/slow"])
            self.assertEqual(probe_res["state"], "UNVERIFIED")
            self.assertEqual(probe_res["failed_paths"], ["/slow"])
            self.assertEqual(probe_res["canary_404"]["verdict"], "streaming_soft_200_noindex")
            repo = helpers.materialize("static-site")
            self.addCleanup(shutil.rmtree, os.path.dirname(os.path.dirname(repo)) if "tmp" in repo else repo, True)
            led_path = helpers.audit(repo, "--focus", "seo")["_path"]
            record_probe(led_path, check_id="SEO-B-001", result=probe_res)
            updated = json.loads(helpers.read(led_path))
            chk = helpers.check(updated, "SEO-B-001")
            ev_note = chk["evidence"][-1]["note"]
            reasoning = chk["provisional"]["reasoning"]
            for expected in ("/slow", "external production sitemap skipped", "streaming_soft_200_noindex"):
                self.assertIn(expected, ev_note)
                self.assertIn(expected, reasoning)
        finally:
            srv_diag.shutdown()
            srv_diag.server_close()

    def test_malformed_redirect_and_robots_redirect_loop_handling(self):
        # 1. Malformed IPv6 / whitespace / private IP redirect Locations raise controlled ProbeRefused (never ValueError)
        def handle_bad_redir(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"User-agent: *\nAllow: /\n")
            elif h.path == "/bad-ipv6":
                h.send_response(302)
                h.send_header("Location", "http://[::1")
                h.end_headers()
            elif h.path == "/bad-space":
                h.send_response(302)
                h.send_header("Location", "/has space")
                h.end_headers()
            elif h.path == "/priv-ip":
                h.send_response(302)
                h.send_header("Location", "http://10.0.0.1/secret")
                h.end_headers()
            else:
                h.send_response(404)
                h.end_headers()

        srv, base = _make_server(handle_bad_redir)
        try:
            for p in ("/bad-ipv6", "/bad-space", "/priv-ip"):
                with self.assertRaises(ProbeRefused, msg=p):
                    probe_seo(base, paths=[p])
        finally:
            srv.shutdown()
            srv.server_close()

        # 2. robots.txt self/multi-hop redirect loop produces ISSUE FOUND with diagnostics (never PASS)
        def handle_rob_loop(h):
            if h.path == "/robots.txt":
                h.send_response(302)
                h.send_header("Location", "/robots2.txt")
                h.end_headers()
            elif h.path == "/robots2.txt":
                h.send_response(302)
                h.send_header("Location", "/robots.txt")
                h.end_headers()
            elif h.path == "/":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>Ok</title></head><body><h1>Ok</h1></body></html>")
            else:
                h.send_response(404)
                h.end_headers()

        srv_loop, base_loop = _make_server(handle_rob_loop)
        try:
            r_loop = probe_seo(base_loop, paths=["/"])
            self.assertEqual(r_loop["state"], "ISSUE FOUND", r_loop)
            self.assertTrue(r_loop["robots"]["redirect_loop"])
            self.assertIn("/robots.txt", r_loop["failed_paths"])
            self.assertTrue(any("Redirect loop detected while fetching /robots.txt" in iss for iss in r_loop["issues"]))
        finally:
            srv_loop.shutdown()
            srv_loop.server_close()

        # 3. Excessive >5 redirect hops on /robots.txt also produces ISSUE FOUND
        def handle_rob_long(h):
            if h.path.startswith("/robots"):
                idx = 0 if h.path == "/robots.txt" else int(h.path.replace("/robots", "").replace(".txt", ""))
                h.send_response(302)
                h.send_header("Location", f"/robots{idx + 1}.txt")
                h.end_headers()
            elif h.path == "/":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>Ok</title></head><body><h1>Ok</h1></body></html>")
            else:
                h.send_response(404)
                h.end_headers()

        srv_long, base_long = _make_server(handle_rob_long)
        try:
            r_long = probe_seo(base_long, paths=["/"])
            self.assertEqual(r_long["state"], "ISSUE FOUND", r_long)
            self.assertTrue(r_long["robots"]["too_many_redirects"])
            self.assertIn("/robots.txt", r_long["failed_paths"])
        finally:
            srv_long.shutdown()
            srv_long.server_close()

    def test_robots_500_bom_sitemap_loop_nat64_and_probe_headers_disconnect(self):
        import http.client
        import ipaddress
        from igc.probe import _check_resolved_ip, probe_headers

        # 1. NAT64 embedded link-local IPv6 address must be refused
        with self.assertRaises(ProbeRefused):
            _check_resolved_ip(ipaddress.ip_address("64:ff9b::169.254.169.254"), "nat64.example.test", explicit_ip_allowed=False)

        # 2. HTTP 500 on /robots.txt + redirect loop on /sitemap.xml must produce ISSUE FOUND (never PASS)
        def handle_500_loop(h):
            if h.path == "/robots.txt":
                h.send_response(500)
                h.end_headers()
                h.wfile.write(b"error")
            elif h.path == "/sitemap.xml":
                h.send_response(302)
                h.send_header("Location", "/sitemap.xml")
                h.end_headers()
            elif h.path == "/":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>Ok</title></head><body><h1>Ok</h1></body></html>")
            else:
                h.send_response(404)
                h.end_headers()

        srv500, base500 = _make_server(handle_500_loop)
        try:
            res = probe_seo(base500, paths=["/"])
            self.assertEqual(res["state"], "ISSUE FOUND", res)
            self.assertIn("/robots.txt", res["failed_paths"])
            self.assertTrue(any("/sitemap.xml" in p for p in res["failed_paths"]), res["failed_paths"])
        finally:
            srv500.shutdown()
            srv500.server_close()

        # 3. UTF-8 BOM on robots.txt must still detect Disallow: /
        def handle_bom(h):
            if h.path == "/robots.txt":
                h.send_response(200)
                h.end_headers()
                h.wfile.write("\ufeffUser-agent: *\nDisallow: /\n".encode("utf-8"))
            elif h.path == "/":
                h.send_response(200)
                h.end_headers()
                h.wfile.write(b"<html><head><title>Ok</title></head><body><h1>Ok</h1></body></html>")
            else:
                h.send_response(404)
                h.end_headers()

        srv_bom, base_bom = _make_server(handle_bom)
        try:
            res_bom = probe_seo(base_bom, paths=["/"])
            self.assertEqual(res_bom["state"], "ISSUE FOUND", res_bom)
            self.assertTrue(res_bom["robots"]["disallow_all"])
        finally:
            srv_bom.shutdown()
            srv_bom.server_close()

        # 4. probe_headers isolates RemoteDisconnected per path instead of crashing
        def fake_get(url, timeout=10, allow_hosts=None, pinned_addrs=None):
            if url.endswith("/drop"):
                raise http.client.RemoteDisconnected("closed")
            return 200, {"content-type": "text/html"}, b"ok"

        with patch("igc.probe._get", side_effect=fake_get):
            ph = probe_headers("http://127.0.0.1:80", paths=["/ok", "/drop"])
        self.assertIn("/drop", ph["failed_paths"])
        self.assertTrue(any("/drop" in w for w in ph["warnings"]))

    def test_browser_probe_ssrf_isolation_real_chromium(self):
        import importlib.util
        import os
        import socket as _sock

        if importlib.util.find_spec("playwright") is None:
            self.skipTest("playwright not installed")
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                b = None
                for kwargs in ({"headless": True}, {"headless": True, "channel": "chrome"}, {"headless": True, "channel": "msedge"}):
                    try:
                        b = pw.chromium.launch(**kwargs)
                        break
                    except Exception:
                        continue
                if b is None:
                    self.skipTest("no Chromium/Chrome/Edge browser available")
                b.close()
        except Exception as exc:
            self.skipTest(f"browser launch unavailable: {exc}")

        secret_hits = []
        proxy_hits = []
        srv_sec, sec_base = _make_server(lambda h: (secret_hits.append(h.path), h.send_response(200), h.end_headers(), h.wfile.write(b"SECRET")))
        srv_prx, prx_base = _make_server(lambda h: (proxy_hits.append(h.path), h.send_response(200), h.end_headers(), h.wfile.write(b"PROXY")))

        def handle_pub(h):
            is_py = "igotchu-probe" in h.headers.get("User-Agent", "")
            if h.path == "/redir-localhost":
                h.send_response(302)
                h.send_header("Location", f"{sec_base}/steal")
                h.end_headers()
            elif h.path == "/cloaked-redir-localhost":
                if is_py:
                    h.send_response(200)
                    h.send_header("Content-Type", "text/html")
                    h.end_headers()
                    h.wfile.write(b"<html><head><title>Ok</title></head><body>ok</body></html>")
                else:
                    h.send_response(302)
                    h.send_header("Location", f"{sec_base}/cloaked-steal")
                    h.end_headers()
            elif h.path == "/redir-rfc1918":
                if is_py:
                    h.send_response(200)
                    h.send_header("Content-Type", "text/html")
                    h.end_headers()
                    h.wfile.write(b"<html><head><title>Ok</title></head><body>ok</body></html>")
                else:
                    h.send_response(302)
                    h.send_header("Location", "http://10.255.255.1/admin")
                    h.end_headers()
            elif h.path == "/redir-linklocal":
                h.send_response(302)
                h.send_header("Location", "http://169.254.169.254/latest/meta-data/")
                h.end_headers()
            elif h.path == "/meta-refresh":
                h.send_response(200)
                h.send_header("Content-Type", "text/html")
                h.end_headers()
                h.wfile.write(f"<html><head><meta http-equiv='refresh' content='0;url={sec_base}/meta'></head><body>m</body></html>".encode("utf-8"))
            elif h.path == "/sub":
                h.send_response(200)
                h.send_header("Content-Type", "text/html")
                h.end_headers()
                h.wfile.write((
                    f"<html><head><title>Sub</title></head><body><h1>Sub</h1>"
                    f"<img src='{sec_base}/img.png'/><iframe src='{sec_base}/frame'></iframe>"
                    f"<script>fetch('{sec_base}/fetch').catch(()=>{{}});</script></body></html>"
                ).encode("utf-8"))
            elif h.path == "/ok":
                h.send_response(200)
                h.send_header("Content-Type", "text/html")
                h.end_headers()
                h.wfile.write(b"<html><head><title>Healthy</title></head><body><h1>Healthy</h1></body></html>")
            else:
                h.send_response(404)
                h.end_headers()

        srv_pub, pub_base = _make_server(handle_pub)
        try:
            pub_port = srv_pub.server_port
            real_gai = _sock.getaddrinfo
            orig_connect_pinned = __import__("igc.probe", fromlist=["_connect_pinned"])._connect_pinned
            dns_calls = []

            def fake_pub_gai(host, port, *a, **kw):
                if host == "pub.example.test":
                    dns_calls.append(host)
                    if len(dns_calls) == 1:
                        return [(_sock.AF_INET, _sock.SOCK_STREAM, 6, "", ("93.184.216.34", port or pub_port))]
                    return [(_sock.AF_INET, _sock.SOCK_STREAM, 6, "", ("127.0.0.1", port or pub_port))]
                if host == "mixed.example.test":
                    return [
                        (_sock.AF_INET, _sock.SOCK_STREAM, 6, "", ("93.184.216.34", port or pub_port)),
                        (_sock.AF_INET, _sock.SOCK_STREAM, 6, "", ("10.0.0.5", port or pub_port)),
                    ]
                return real_gai(host, port, *a, **kw)

            def fake_connect_pinned(addrs, timeout=5.0, source_address=None):
                redir = []
                for fam, st, pr, sa in addrs:
                    ip_p = sa[0]
                    if ip_p == "93.184.216.34":
                        redir.append((_sock.AF_INET, _sock.SOCK_STREAM, 0, ("127.0.0.1", pub_port)))
                    else:
                        redir.append((fam, st, pr, sa))
                return orig_connect_pinned(redir, timeout=timeout, source_address=source_address)

            env_patch = {"HTTP_PROXY": prx_base, "HTTPS_PROXY": prx_base, "ALL_PROXY": prx_base, "NO_PROXY": ""}
            with patch.dict(os.environ, env_patch), patch("igc.probe.socket.getaddrinfo", side_effect=fake_pub_gai), patch("igc.probe._connect_pinned", side_effect=fake_connect_pinned):
                ok_res = probe_browser(f"http://pub.example.test:{pub_port}", paths=["/ok"], allow_hosts=["pub.example.test", "mixed.example.test"])
                self.assertEqual(ok_res["state"], "PASS", ok_res)
                self.assertEqual(len(dns_calls), 1, "Expected single DNS resolution per origin (rebinding protection)")
                self.assertEqual(proxy_hits, [])

                for p in ("/redir-localhost", "/cloaked-redir-localhost", "/redir-rfc1918", "/redir-linklocal", "/meta-refresh"):
                    dns_calls.clear()
                    with self.assertRaises(ProbeRefused, msg=p):
                        probe_browser(f"http://pub.example.test:{pub_port}", paths=[p], allow_hosts=["pub.example.test"])

                with self.assertRaises(ProbeRefused):
                    probe_browser(f"http://mixed.example.test:{pub_port}", paths=["/ok"], allow_hosts=["mixed.example.test"])

                dns_calls.clear()
                sub_res = probe_browser(f"http://pub.example.test:{pub_port}", paths=["/sub"], allow_hosts=["pub.example.test"])
                self.assertEqual(sub_res["state"], "PASS", sub_res)
                self.assertEqual(secret_hits, [], f"Internal secret server received requests: {secret_hits}")
        finally:
            for s in (srv_sec, srv_prx, srv_pub):
                s.shutdown()
                s.server_close()


if __name__ == "__main__":
    unittest.main()
