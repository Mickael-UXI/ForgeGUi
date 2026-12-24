-- ForgeInfinity: the part of the app that goes on with another service when one has run out. Only
-- administrators say who may use it. They always may themselves.

alter table public.standing add column infinity boolean not null default false;

create function public.give_infinity(person uuid, allowed boolean) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not private.is_staff() or private.role_of(auth.uid()) <> 'admin' then
    raise exception 'Only admins can do this.' using errcode = '42501';
  end if;
  update public.standing set infinity = coalesce(allowed, false) where id = person;
  if not found then
    raise exception 'This person does not exist.' using errcode = 'P0002';
  end if;
  insert into public.moderation_log (actor, subject, action)
  values (auth.uid(), person, case when allowed then 'give infinity' else 'take infinity' end);
end $$;

-- As before, and says who may use it. A new column of the answer needs a new function.
drop function public.people(text, boolean, int);
create function public.people(words text default '', only_sanctioned boolean default false, skip int default 0)
returns table (id uuid, name text, avatar_url text, created_at timestamptz, role text,
  banned_until timestamptz, ban_reason text, muted_until timestamptz, mute_reason text, infinity boolean)
language plpgsql stable security definer set search_path = '' as $$
begin
  if not private.is_staff() then
    raise exception 'Only moderators can do this.' using errcode = '42501';
  end if;
  return query
    select p.id, p.name, p.avatar_url, p.created_at, s.role, s.banned_until, s.ban_reason, s.muted_until, s.mute_reason,
      s.infinity or s.role = 'admin'
    from public.profiles p join public.standing s using (id)
    where (words = '' or position(lower(words) in lower(p.name)) > 0 or p.id::text = words)
      and (not only_sanctioned or s.banned_until > now() or s.muted_until > now())
    order by p.created_at desc, p.id limit 50 offset greatest(skip, 0);
end $$;

revoke execute on function public.give_infinity(uuid, boolean), public.people(text, boolean, int) from public, anon;
grant execute on function public.give_infinity(uuid, boolean), public.people(text, boolean, int) to authenticated;
