-- Phase 4.6 (v0.4.6): database changes required by the UI redesign. Idempotent.
--
-- assets_in_bbox: the area limit was 400 square degrees, smaller than the 40° × 40° view the Infrastructure overview
-- map requests (India), so that map always failed. The query runs under the caller's RLS over the caller's own assets
-- with a spatial predicate, so a 3600 deg² box is safe. The API enforces the same limit.
create or replace function public.assets_in_bbox(west double precision, south double precision, east double precision, north double precision)
returns setof public.infrastructure_assets_v3
language plpgsql stable security invoker set search_path = '' as $$
begin
  if west >= east or south >= north or (east - west) * (north - south) > 3600 then
    raise exception 'bounding box must be ordered and at most 3600 square degrees' using errcode = '22023';
  end if;
  return query select v.* from public.infrastructure_assets_v3 v
    join public.infrastructure_assets a on a.id = v.id
    where a.geometry is not null
      and extensions.st_intersects(a.geometry::extensions.geometry, extensions.st_makeenvelope(west, south, east, north, 4326));
end; $$;

insert into public.schema_migrations (version, note) values ('0009_phase46_ui', 'assets_in_bbox area limit 3600 deg² for the overview map')
on conflict (version) do nothing;
