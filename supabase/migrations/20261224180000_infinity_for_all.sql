-- ForgeInfinity is open to everybody: nobody has to be let in any more. What was decided about it
-- before stays in the log. The list of people is again as it was before.

drop function public.give_infinity(uuid, boolean);

drop function public.people(text, boolean, int);
create function public.people(words text default '', only_sanctioned boolean default false, skip int default 0)
returns table (id uuid, name text, avatar_url text, created_at timestamptz, role text,
  banned_until timestamptz, ban_reason text, muted_until timestamptz, mute_reason text)
language plpgsql stable security definer set search_path = '' as $$
begin
  if not private.is_staff() then
    raise exception 'Only moderators can do this.' using errcode = '42501';
  end if;
  return query
    select p.id, p.name, p.avatar_url, p.created_at, s.role, s.banned_until, s.ban_reason, s.muted_until, s.mute_reason
    from public.profiles p join public.standing s using (id)
    where (words = '' or position(lower(words) in lower(p.name)) > 0 or p.id::text = words)
      and (not only_sanctioned or s.banned_until > now() or s.muted_until > now())
    order by p.created_at desc, p.id limit 50 offset greatest(skip, 0);
end $$;
revoke execute on function public.people(text, boolean, int) from public, anon;
grant execute on function public.people(text, boolean, int) to authenticated;

alter table public.standing drop column infinity;
