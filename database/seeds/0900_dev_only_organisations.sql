-- =============================================================================
-- !!! DEVELOPMENT SEED DATA — DO NOT RUN IN PRODUCTION !!!
--
-- Creates two clearly fictitious organisations and assigns EXISTING auth users
-- to them by email. Create the users first (Supabase dashboard → Authentication
-- → Add user, or the invite endpoint), then edit the emails below.
-- Asset coordinates are illustrative development fixtures, not real facilities.
-- =============================================================================

insert into public.organisations (id, name, slug) values
  ('00000000-0000-4000-a000-00000000000a', '[DEV] Alpha Test Organisation', 'dev-alpha'),
  ('00000000-0000-4000-a000-00000000000b', '[DEV] Bravo Test Organisation', 'dev-bravo')
on conflict (id) do nothing;

-- Edit these emails to match users you have created.
insert into public.organisation_memberships (organisation_id, user_id, role)
select '00000000-0000-4000-a000-00000000000a', p.id, 'org_admin' from public.profiles p where p.email = 'admin.alpha@example.com'
on conflict do nothing;
insert into public.organisation_memberships (organisation_id, user_id, role)
select '00000000-0000-4000-a000-00000000000b', p.id, 'org_admin' from public.profiles p where p.email = 'admin.bravo@example.com'
on conflict do nothing;

insert into public.infrastructure_assets (organisation_id, name, category, location, criticality, description, created_by)
select '00000000-0000-4000-a000-00000000000a', '[DEV] Sample substation', 'power_station',
       extensions.st_setsrid(extensions.st_makepoint(79.94, 23.18), 4326)::extensions.geography, 3,
       'Development fixture. Not a real asset.', p.id
from public.profiles p where p.email = 'admin.alpha@example.com'
  and not exists (select 1 from public.infrastructure_assets where name = '[DEV] Sample substation');
