-- The oldest version of the app that still works. Older ones open only a page that asks for the update.
-- Empty, as it is at first, lets every version work.

alter table public.app_limits add column oldest_version text not null default ''
  check (oldest_version ~ '^([0-9]{1,4}(\.[0-9]{1,4}){1,3})?$');

-- Read before anybody has signed in, so it stands outside of the limits, which are for members.
create function public.oldest_version() returns text
language sql stable security definer set search_path = '' as
$$ select oldest_version from public.app_limits $$;

-- Not a plain update: it holds for everybody, so the log says who did it.
create function public.require_version(version text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not private.is_staff() or private.role_of(auth.uid()) <> 'admin' then
    raise exception 'Only admins can do this.' using errcode = '42501';
  end if;
  update public.app_limits set oldest_version = trim(coalesce(version, '')) where one;
  insert into public.moderation_log (actor, action, reason)
  values (auth.uid(), 'require version', trim(coalesce(version, '')));
end $$;

revoke execute on function public.oldest_version(), public.require_version(text) from public, anon, authenticated;
grant execute on function public.oldest_version() to anon, authenticated;
grant execute on function public.require_version(text) to authenticated;
