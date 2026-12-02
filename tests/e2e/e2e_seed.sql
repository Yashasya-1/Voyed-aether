-- E2E fixtures for the real-database (Phase 3) part of the end-to-end run. TEST DATA ONLY.
insert into auth.users (id, email) values
  ('11111111-1111-4111-8111-111111111111', 'admin.alpha@example.com'),
  ('22222222-2222-4222-8222-222222222222', 'viewer.alpha@example.com'),
  ('33333333-3333-4333-8333-333333333333', 'admin.beta@example.com') on conflict do nothing;
insert into public.organisations (id, name, slug) values
  ('00000000-0000-4000-a000-00000000000a', '[DEV] Alpha Test Organisation', 'dev-alpha'),
  ('00000000-0000-4000-b000-00000000000b', '[DEV] Beta Test Organisation', 'dev-beta') on conflict do nothing;
insert into public.organisation_memberships (organisation_id, user_id, role) values
  ('00000000-0000-4000-a000-00000000000a', '11111111-1111-4111-8111-111111111111', 'org_admin'),
  ('00000000-0000-4000-a000-00000000000a', '22222222-2222-4222-8222-222222222222', 'viewer'),
  ('00000000-0000-4000-b000-00000000000b', '33333333-3333-4333-8333-333333333333', 'org_admin') on conflict do nothing;
