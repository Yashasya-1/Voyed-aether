# Security model

## Secrets
| Secret | Lives in | Never in |
|---|---|---|
| Supabase service-role key | API (`services/api/.env`, Render secret), worker | Web app, browser, git |
| Legacy JWT secret (if used) | API | Web app, browser, git |
| `AETHER_API_URL`, `SITE_URL` | Web server env (no `NEXT_PUBLIC_` prefix) | Browser bundle |
| Publishable/anon key | Web (browser) | — (safe only because RLS covers every table) |

`apps/web/src/lib/server-env.ts` imports `server-only`, so importing it from client code fails the build.
`npm run check:secrets` scans the built client bundle for server-only names and canary values (CI runs it).

## Controls implemented
- Invite-only accounts; public sign-up disabled in Supabase.
- Generic login errors (no account enumeration); forgot-password always reports success.
- Open-redirect protection on `next` parameters; POST-only sign-out with Origin check (CSRF).
- Session cookies refreshed in `proxy.ts`; identity verified with `getClaims()`.
- Role checks in proxy/server components/API, with Postgres RLS as the final authority.
- Self-escalation to super admin blocked by trigger; last org admin cannot be removed.
- Users cannot forge job states or write scientific reference data.
- Security headers on web and API; API CORS restricted to configured origins; no cookies on the API.
- API `/docs` disabled when `AETHER_ENV=production`.

## Known gaps (tracked for Phase 8 security audit)
- No Content-Security-Policy yet (CesiumJS requires workers/blob URLs; a tested CSP is pending).
- No application-level rate limiting on the API (Supabase Auth applies its own auth rate limits).
- No MFA enforcement (Supabase supports TOTP MFA; UI not built).
- Audit logging covers invitations and job cancellation only.
- The API's in-memory cache is per instance; horizontal scaling needs a shared cache.
