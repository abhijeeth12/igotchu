# Go, ConnectRPC/gRPC & HTTP Server Hardening Knowledge Pack

Applies when Go servers (`go.mod`, `net/http`, `labstack/echo`, `gin-gonic/gin`, `connectrpc.com/connect`, `google.golang.org/grpc`) or localhost MCP endpoints are detected (`BE-AUTH-001`, `BE-AUTHZ-001`, `SEC-RATE-001`, `SEC-SSRF-001`, `SEC-UPLOAD-001`, `SEC-CORS-001`).

## High-Signal Pitfalls

1. **ConnectRPC / gRPC Interceptor vs HTTP Middleware Parity (`BE-AUTH-001` / `BE-AUTHZ-001`)**:
   - Go backends mixing HTTP routers (`Echo`/`Gin`/`ServeMux`) with ConnectRPC or gRPC interceptors (`connect.WithInterceptors`) frequently enforce auth, CSRF, or rate-limiting middleware on HTTP paths while leaving sibling ConnectRPC methods (`SignIn`, `SignUp`, `CreateAccessToken`) or `/mcp` unprotected or unthrottled.
   - Trace `PublicMethods` and `OptionalAuthMethods` maps in auth interceptors method-by-method: handlers in `OptionalAuthMethods` must return only explicitly public data when caller context is nil, and never permit writes without authenticated identity.

2. **JWT Claims Staleness, Timing Side-Channels & Token Defaults (`SEC-AUTH-001` / `SEC-JWT-002` / `SEC-PWD-001`)**:
   - Stateless JWT `UserClaims` checks (admin role or active status inside token claims) remain valid after account archival/suspension (`RowStatus == ARCHIVED`), password change, or privilege downgrade unless write/admin handlers or interceptors re-verify fresh DB user status.
   - Password login (`SignIn`) running `bcrypt.CompareHashAndPassword` only when the user row exists creates a measurable timing oracle for username enumeration unless a dummy bcrypt comparison runs on miss.
   - Check Personal Access Token (`PAT`) / API key creation defaults for missing `ExpiresAt` enforcement (`nil` / never expiring by default) and `CWE-620` password changes missing `current_password` verification.
   - Check OAuth2 provider config flows for empty `InstanceURL` / redirect URL host validation gaps and CSRF `state` verification.

3. **Upload Parser Differentials, SVG Stored XSS & Fail-Open EXIF (`SEC-UPLOAD-001` / `FE-XSS-001`)**:
   - Content-Type allowlists using `strings.HasPrefix(contentType, "image/")` while omitting `"image/svg+xml"` from `xssUnsafeTypes` allow inline stored XSS via uploaded SVG files.
   - Exact-string blocklists (`blockedTypes[contentType]`) fail against MIME parameters (`text/html; charset=utf-8`); parse with `mime.ParseMediaType` first and serve untrusted uploads with `X-Content-Type-Options: nosniff` + `Content-Security-Policy: sandbox` (or separate origin).
   - Trace EXIF/image transformation `catch`/`if err != nil` blocks: writing raw upload bytes when sanitization errors fails open completely. Also inspect DOM sinks rendering returned SVGs via `.innerHTML =`.

4. **SSRF Range Gaps, Proxy Spoofing, Unbounded Body Reads & MCP Localhost (`SEC-SSRF-001` / `SEC-CORS-001` / `BE-TIMEOUT-001`)**:
   - Custom IP validators checking RFC1918 + `169.254.0.0/16` often miss CGNAT (`100.64.0.0/10`), NAT64 (`64:ff9b::/96`), IPv4-mapped IPv6, multicast, or unspecified addresses (`0.0.0.0`), and still leak internal banner/IP details in returned HTTP error strings.
   - Audit `net/http` fetches using `http.Client{}` without `Timeout` and `io.ReadAll(resp.Body)` without `io.LimitReader` (memory exhaustion DoS).
   - Inspect `isSecureRequest` helpers blindly trusting `X-Forwarded-Proto: https` from untrusted callers, CORS origin checkers falling back to scheme-agnostic bare `Host` comparisons, and MCP HTTP endpoints carrying `DisableLocalhostProtection` flags.

5. **False-Positive Guards**:
   - Do NOT flag individual ConnectRPC service methods for missing per-method auth headers until you inspect the shared `NewAuthInterceptor` (`PublicMethods` allowlist) registered on the mux mount.
   - Confirm whether `golang-jwt/jwt/v5` pins `jwt.WithValidMethods(...)` inside shared parse helpers before flagging `SEC-JWT-002`.
