# Frontend engineering

Browser applications and component UIs: rendering, state, accessibility, performance, and the security boundary between untrusted client code and the server.

## When this applies

- Discovery signal `spa` (React/Vue/Svelte/Angular/Solid or a full-stack framework rendering components) or `frontend_web` (UI component files, HTML entry points) is **strong**.
- Plain static HTML sites: accessibility and SEO sections apply; state-management/hydration sections do not. For indexable public content also load `content-seo.md`.
- React Native/Flutter apps are mobile, not web — use `mobile.md`.
- A UI framework declared but unused (weak) does not make this apply.

## Commonly overlooked — by task

### New page / view
- Loading, empty, error and success states all rendered; errors offer retry. [FE-STATE-001]
- Direct navigation and refresh work (deep link, SPA fallback, server route exists).
- Page is protected server-side, not only by a client route guard. [FE-SEC-002, BE-AUTH-001]
- Root error boundary / framework error route catches render failures and reports them. [FE-ERR-001, OPS-OBS-001]
- Title/description for public pages (see content-seo.md). [SEO-META-001]
- Responsive at narrow widths; no horizontal scroll; touch targets usable.

### New component
- Semantic element first (`button`, `a`, `label`, `nav`); clickable `div` needs role, tabIndex, key handlers. [FE-A11Y-003]
- Images have `alt` (empty for decorative). [FE-A11Y-001]
- Visible focus, logical tab order, no keyboard traps; color contrast; respects reduced motion.
- Props are the contract — avoid prop drilling deeper than ~3 levels; lift state or use context deliberately.
- Follow the existing component/library conventions before introducing a new one.

### Rendering user-generated or remote HTML/markdown
- Never pass untrusted strings to `dangerouslySetInnerHTML`/`v-html`/`innerHTML`; sanitize with a maintained sanitizer or render as text. [FE-XSS-001]
- URLs from users: allow-list schemes (no `javascript:`).
- A CSP limits damage if a sink is missed. [SEC-HDR-001]

### Forms
- Labels associated with inputs; errors announced and linked to fields. [FE-A11Y-004]
- Client validation is UX only; server validates the same rules (share the schema if possible). [FE-FORM-001, BE-VAL-001]
- Disable/guard double submit; idempotent server endpoint for create actions. [BE-IDEMP-001]
- Preserve user input on error; handle server-side validation errors field by field.

### Authentication in the browser
- Tokens not in localStorage/sessionStorage; prefer HttpOnly cookies or in-memory tokens with refresh. [FE-SEC-001, SEC-SESS-001]
- Cookie auth implies CSRF protection on mutating requests. [SEC-CSRF-001]
- No secrets in client env vars (`NEXT_PUBLIC_`, `VITE_`, `REACT_APP_`). [SEC-SECRETS-004]
- Logout clears client caches holding user data.

### Data fetching and client state
- Server state (fetched data) in a cache library or framework loader, not duplicated into global stores. 
- Mutations invalidate/refetch affected queries; optimistic updates roll back on failure.
- Race conditions: stale responses ignored (abort or sequence); unmounted components don't set state.
- Per-user data never cached across users (shared CDN/SSR caches). [BE-CACHE-001]

### Performance-sensitive change
- Route-level code splitting; heavy libraries imported modularly or lazily. [FE-PERF-001]
- Images sized, modern formats, lazy below the fold; reserve space to avoid CLS.
- Avoid render waterfalls; parallelize fetches; measure LCP/INP/CLS on key pages. [FE-PERF-002]

### SSR / hydration
- Server and client render identical markup (no `Date.now()`/random/locale differences in render) to avoid hydration errors.
- Secrets and privileged calls only in server code; nothing secret serialized into page props.
- Server components/actions/loaders are server endpoints and need their own authz. [FS-AUTH-001]

## Standards

**Mandatory**
- No unsanitized HTML sinks with untrusted content. [FE-XSS-001]
- Authorization enforced on the server for everything the UI gates. [FE-SEC-002]
- No secrets in client bundles. [SEC-SECRETS-004]
- Text alternatives, document language, keyboard-operable controls (WCAG 2.2 A/AA basics). [FE-A11Y-001, FE-A11Y-002, FE-A11Y-003]
- Server mirrors client validation. [FE-FORM-001]

**Conditionally mandatory**
- CSRF protection — cookie-authenticated mutations. [SEC-CSRF-001]
- Stricter accessibility conformance — when legal/contractual obligations apply (ask). [FE-A11Y-004]

**Strongly recommended**
- Loading/empty/error states for async views. [FE-STATE-001]
- Error boundary + client error tracking. [FE-ERR-001, OPS-OBS-001]
- Tokens out of web storage. [FE-SEC-001]
- Security headers incl. CSP. [SEC-HDR-001]
- Bundle discipline and code splitting. [FE-PERF-001]

**Optional / later**
- Core Web Vitals budgets in CI, RUM. [FE-PERF-002]
- Automated axe scans in e2e. [FE-A11Y-004]
- Visual regression tests.

## Decisions and trade-offs

- **SSR/SSG vs CSR.** Default: follow the framework's default (SSR/SSG in Next/Nuxt/SvelteKit/Astro). Pure CSR is fine for authenticated dashboards with no SEO need. SSR costs server infrastructure, hydration constraints and cache-scoping care.
- **Global store vs server-state cache.** Default: server-state library (TanStack Query/SWR/framework loaders) + local component state. Global store only for genuinely global client state (session UI, wizard drafts).
- **Component library vs custom.** Default: existing design system in the repo; accessible primitives (headless libraries) over hand-rolled widgets like menus, dialogs, comboboxes.
- **Browser support.** Default: the project's browserslist; ask before dropping a browser. Polyfills cost bundle size.
- **Styling approach.** Follow repo convention; do not mix a second system.

## Don't overengineer

- No global state library for an app whose state is fetched data plus local form state.
- No micro-frontends unless independent teams deploy independently.
- No custom design system before repeated components exist; extract on the third use.
- No SSR for an internal tool behind login that needs no SEO.
- No memoization everywhere — profile first.

## How to verify

- Component/integration tests for loading, empty, error, success; mutation failure rollback. [TEST-005]
- Keyboard-only walkthrough of critical flows; axe (e.g. `@axe-core/playwright`) on key pages.
- Lighthouse/Web Vitals on key pages; bundle analyzer for new dependencies.
- XSS: render a payload like `<img src=x onerror=alert(1)>` in user-content fields; it must render as text.
- Unauthorized: call the API behind a hidden button directly — must be rejected server-side.
- `igc.py audit` covers FE-XSS, a11y patterns, token storage, client env secrets; `igc.py triage` flags UI changes as low risk unless they touch auth or HTML sinks.

## References

- https://www.w3.org/TR/WCAG22/
- https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html
- https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html
- https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html
- https://github.com/dequelabs/axe-core
- https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html#local-storage
- https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- https://web.dev/articles/vitals
- https://web.dev/articles/reduce-javascript-payloads-with-code-splitting
- https://react.dev/reference/react/Component#catching-rendering-errors-with-an-error-boundary
- https://nextjs.org/docs/app/guides/environment-variables
- https://vite.dev/guide/env-and-mode
