# Supabase configuration

Everything below is done once per environment (development, production). Values
in `UPPER_CASE` are yours to fill in.

## 1. Create the project

1. Create a Supabase project on the Free plan. Choose a region close to your users (for India, Mumbai).
2. Record from **Project Settings → API**:
   - Project URL → `SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_URL`
   - Publishable (anon) key → `SUPABASE_ANON_KEY` / `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - Secret (service_role) key → `SUPABASE_SERVICE_ROLE_KEY` (**backend only**, never in `apps/web`)
3. Record from **Connect → Direct connection** (or **Session pooler** if your network is IPv4-only) the
   Postgres connection string → `DATABASE_URL` (used only by `scripts/db-apply.sh`).

## 2. Apply the database schema

```bash
DATABASE_URL='postgresql://postgres:PASSWORD@db.PROJECT_REF.supabase.co:5432/postgres' ./scripts/db-apply.sh
```

This applies, in order: `database/migrations/*.sql` → `database/policies/*.sql` →
`database/seeds/0001_reference_catalogue.sql` (metadata only, safe for production). All scripts are
idempotent. Alternatively paste the same files, in the same order, into the SQL editor.

Do **not** run `database/tests/supabase_stub.sql` against Supabase — it only emulates Supabase on plain Postgres for tests.

## 3. Authentication settings

| Setting | Where | Value |
|---|---|---|
| Allow new users to sign up | Authentication → Sign In / Providers | **Off** (invite-only platform) |
| Email provider | Authentication → Sign In / Providers | Enabled; "Confirm email" on |
| Site URL | Authentication → URL Configuration | `https://YOUR-WEB-DOMAIN` |
| Redirect URLs | Authentication → URL Configuration | `http://localhost:3000/**`, `https://YOUR-WEB-DOMAIN/**` |
| Minimum password length | Authentication → Policies / Passwords | 12 (matches the web app's check) |
| JWT signing keys | Project Settings → JWT Keys | Migrate to **asymmetric** keys (recommended). The API then verifies tokens via JWKS and needs no shared secret. If you stay on the legacy secret, set `SUPABASE_JWT_SECRET` on the API. |

### Email templates (required for password recovery and invitations)

The web app verifies email links server-side at `/auth/confirm` using the `token_hash` flow. Edit
**Authentication → Emails → Templates**:

**Reset password**
```html
<h2>Reset your Voyed Aether password</h2>
<p><a href="{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=recovery&next=/update-password">Choose a new password</a></p>
<p>If you did not request this, ignore this email.</p>
```

**Invite user**
```html
<h2>You have been invited to Voyed Aether</h2>
<p><a href="{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=invite&next=/update-password">Accept the invitation and set your password</a></p>
```

### Custom SMTP (required before inviting real users)

Supabase's built-in email sender is for testing only: without custom SMTP it refuses to deliver to any
address that is not a member of your Supabase organisation's team, and it is heavily rate-limited.
Configure **Project Settings → Authentication → SMTP Settings** with a transactional email provider
(many have free tiers) and a sender on a domain you control, then review **Authentication → Rate Limits**.

## 4. Create the first super administrator

1. **Authentication → Users → Add user** with your email and a strong password (tick "Auto confirm").
2. In the SQL editor, run `scripts/bootstrap-super-admin.sql` after replacing the email.
3. Sign in at `/login`. Under **Administration → Organisation Management** create your organisation,
   then use **User Management** to invite its administrator and members.

Super-administrator status can only be granted by SQL or by another super administrator; a trigger
blocks every user (including org admins) from promoting themselves.

## 5. Storage

`database/policies/0100_row_level_security.sql` creates a private `reports` bucket and object policies
that scope files to `<organisation_id>/…` paths when it runs against Supabase. Report generation itself
arrives in Phase 7.

## 6. Development seed (optional)

`database/seeds/0900_dev_only_organisations.sql` creates two clearly labelled `[DEV]` organisations and a
fixture asset, and assigns existing users by email. Edit the emails first; never run it in production:

```bash
DATABASE_URL=... ./scripts/db-apply.sh --dev-seed
```
