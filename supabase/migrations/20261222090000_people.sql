-- People: profiles, private settings, and what moderators decided about somebody.
--
-- Every table has row level security, and every right is granted by name: nothing depends on what
-- a project grants by default. Functions that act with more rights than the caller live either in
-- the schema "private", which the API does not serve, or check the caller in their first lines.

create schema if not exists private;
revoke all on schema private from public;
grant usage on schema private to anon, authenticated, service_role;
alter default privileges in schema private revoke execute on functions from public;

-- --- what the owner can change without new code ---------------------------------------------------

create table public.app_limits (
  one boolean primary key default true check (one),
  day_tokens bigint not null default 100000 check (day_tokens >= 0), -- of one person, with the AI of the server
  day_tokens_all bigint not null default 2000000 check (day_tokens_all >= 0), -- of everybody
  answer_tokens int not null default 8000 check (answer_tokens between 256 and 64000),
  minute_requests int not null default 6 check (minute_requests between 1 and 120),
  file_bytes bigint not null default 26214400 check (file_bytes between 1 and 52428800),
  item_files int not null default 12 check (item_files between 1 and 40),
  person_bytes bigint not null default 209715200 check (person_bytes >= 0),
  reports_to_hide int not null default 3 check (reports_to_hide between 1 and 50)
);
insert into public.app_limits default values;

-- --- tables ---------------------------------------------------------------------------------------

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  name text not null check (char_length(name) between 1 and 40 and name !~ '[[:cntrl:]]'),
  about text not null default '' check (char_length(about) <= 300),
  avatar_url text check (avatar_url ~ '^https://cdn\.discordapp\.com/[A-Za-z0-9_./-]{1,200}$'),
  created_at timestamptz not null default now()
);

-- Only its owner reads this one.
create table public.settings (
  id uuid primary key references public.profiles (id) on delete cascade,
  look jsonb not null default '{}' check (jsonb_typeof(look) = 'object' and length(look::text) <= 2000),
  time_zone text not null default 'auto' check (time_zone ~ '^[A-Za-z0-9_+/-]{1,60}$'),
  updated_at timestamptz not null default now()
);

-- Never written by the person it is about. "infinity" stands for "until somebody ends it".
create table public.standing (
  id uuid primary key references public.profiles (id) on delete cascade,
  role text not null default 'member' check (role in ('member', 'moderator', 'admin')),
  banned_until timestamptz,
  ban_reason text check (char_length(ban_reason) <= 500),
  muted_until timestamptz,
  mute_reason text check (char_length(mute_reason) <= 500)
);

create table public.moderation_log (
  id bigint generated always as identity primary key,
  at timestamptz not null default now(),
  actor uuid references public.profiles (id) on delete set null,
  subject uuid references public.profiles (id) on delete set null,
  action text not null,
  reason text not null default '',
  until timestamptz,
  about jsonb not null default '{}'
);
create index on public.moderation_log (at desc);

-- --- who is asking --------------------------------------------------------------------------------

create function private.role_of(person uuid) returns text
language sql stable security definer set search_path = '' as
$$ select role from public.standing where id = person $$;

create function private.is_staff() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select from public.standing
    where id = auth.uid() and role in ('moderator', 'admin')
      and coalesce(banned_until, '-infinity') <= now()
  )
$$;

create function private.is_banned(person uuid) returns boolean
language sql stable security definer set search_path = '' as
$$ select coalesce((select banned_until > now() from public.standing where id = person), false) $$;

-- Signed in, with a profile, and not banned.
create function private.is_member() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select from public.standing
    where id = auth.uid() and coalesce(banned_until, '-infinity') <= now()
  )
$$;

-- A member who is not muted: may comment and publish.
create function private.may_speak() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select from public.standing
    where id = auth.uid() and coalesce(banned_until, '-infinity') <= now()
      and coalesce(muted_until, '-infinity') <= now()
  )
$$;

-- --- keys must not be published -------------------------------------------------------------------

-- The same patterns stand in supabase/functions/forge/index.ts, for the inside of files.
create function private.has_key(words text) returns boolean
language sql immutable set search_path = '' as $$
  select words ~ any (array[
    'sk-ant-[A-Za-z0-9_-]{16,}',
    '(^|[^A-Za-z0-9])sk-[A-Za-z0-9_-]{20,}',
    'AIza[0-9A-Za-z_-]{30,}',
    '(gsk|xai|hf|r8|pplx|nvapi|csk)[_-][A-Za-z0-9_-]{20,}',
    '(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}',
    'github_pat_[A-Za-z0-9_]{30,}',
    'sb_secret_[A-Za-z0-9_-]{16,}',
    '(AKIA|ASIA)[0-9A-Z]{16}',
    'xox[abprs]-[A-Za-z0-9-]{16,}',
    '[MNO][A-Za-z0-9_-]{23,27}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}',
    'discord(app)?\.com/api/(v[0-9]+/)?webhooks/[0-9]+/[A-Za-z0-9_-]{20,}',
    'eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}',
    '-----BEGIN [A-Z ]*PRIVATE KEY-----',
    '_\|WARNING:-DO-NOT-SHARE-THIS'
  ])
$$;

-- --- a new person ---------------------------------------------------------------------------------

create function private.welcome() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  told jsonb := coalesce(new.raw_user_meta_data, '{}'); -- the person can write this: do not trust it
  called text;
  face text := told ->> 'avatar_url';
begin
  called := left(btrim(regexp_replace(coalesce(
    nullif(told #>> '{custom_claims,global_name}', ''), nullif(told ->> 'full_name', ''),
    nullif(told ->> 'name', ''), ''), '[[:cntrl:]]', '', 'g')), 40);
  if called = '' or private.has_key(called) then
    called := 'Ember ' || left(new.id::text, 4);
  end if;
  if face !~ '^https://cdn\.discordapp\.com/[A-Za-z0-9_./-]{1,200}$' then
    face := null;
  end if;
  insert into public.profiles (id, name, avatar_url) values (new.id, called, face);
  insert into public.settings (id) values (new.id);
  insert into public.standing (id) values (new.id);
  return new;
end $$;

create trigger forge_welcome after insert on auth.users
  for each row execute function private.welcome();

-- People who signed in before this file was applied.
insert into public.profiles (id, name)
  select id, 'Ember ' || left(id::text, 4) from auth.users on conflict do nothing;
insert into public.settings (id) select id from public.profiles on conflict do nothing;
insert into public.standing (id) select id from public.profiles on conflict do nothing;

create function private.check_profile() returns trigger
language plpgsql set search_path = '' as $$
begin
  if private.has_key(new.name || ' ' || new.about) then
    raise exception 'This looks like a key or a password. Remove it.' using errcode = 'P0001';
  end if;
  return new;
end $$;
create trigger check_profile before insert or update on public.profiles
  for each row execute function private.check_profile();

create function private.touch() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at := now();
  return new;
end $$;
create trigger touch before update on public.settings
  for each row execute function private.touch();

-- --- what staff can do ----------------------------------------------------------------------------

create function private.may_judge(person uuid) returns void
language plpgsql stable security definer set search_path = '' as $$
declare
  mine text := private.role_of(auth.uid());
  theirs text := private.role_of(person);
begin
  if not private.is_staff() then
    raise exception 'Only moderators can do this.' using errcode = '42501';
  end if;
  if theirs is null then
    raise exception 'This person does not exist.' using errcode = 'P0002';
  end if;
  if person = auth.uid() then
    raise exception 'You cannot do this to yourself.' using errcode = '42501';
  end if;
  if theirs = 'admin' or (theirs = 'moderator' and mine <> 'admin') then
    raise exception 'You cannot do this to other staff.' using errcode = '42501';
  end if;
end $$;

-- Without an end the ban lasts until somebody ends it. A time that is over ends it now.
create function public.ban(person uuid, reason text, until timestamptz default 'infinity') returns void
language plpgsql security definer set search_path = '' as $$
begin
  perform private.may_judge(person);
  update public.standing set
    banned_until = case when ban.until > now() then ban.until end,
    ban_reason = case when ban.until > now() then left(ban.reason, 500) end
  where id = person;
  insert into public.moderation_log (actor, subject, action, reason, until)
  values (auth.uid(), person, case when ban.until > now() then 'ban' else 'unban' end,
          left(coalesce(ban.reason, ''), 500), ban.until);
end $$;

create function public.mute(person uuid, reason text, until timestamptz default 'infinity') returns void
language plpgsql security definer set search_path = '' as $$
begin
  perform private.may_judge(person);
  update public.standing set
    muted_until = case when mute.until > now() then mute.until end,
    mute_reason = case when mute.until > now() then left(mute.reason, 500) end
  where id = person;
  insert into public.moderation_log (actor, subject, action, reason, until)
  values (auth.uid(), person, case when mute.until > now() then 'mute' else 'unmute' end,
          left(coalesce(mute.reason, ''), 500), mute.until);
end $$;

create function public.set_role(person uuid, new_role text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not private.is_staff() or private.role_of(auth.uid()) <> 'admin' then
    raise exception 'Only admins can do this.' using errcode = '42501';
  end if;
  if person = auth.uid() then
    raise exception 'You cannot do this to yourself.' using errcode = '42501';
  end if;
  update public.standing set role = new_role where id = person;
  if not found then
    raise exception 'This person does not exist.' using errcode = 'P0002';
  end if;
  insert into public.moderation_log (actor, subject, action, reason)
  values (auth.uid(), person, 'role', new_role);
end $$;

-- The list of the admin panel. No e-mail addresses: nobody needs them to moderate.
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

-- --- rights and policies --------------------------------------------------------------------------

alter table public.app_limits enable row level security;
alter table public.profiles enable row level security;
alter table public.settings enable row level security;
alter table public.standing enable row level security;
alter table public.moderation_log enable row level security;

revoke all on public.app_limits, public.profiles, public.settings, public.standing, public.moderation_log
  from public, anon, authenticated;
grant all on public.app_limits, public.profiles, public.settings, public.standing, public.moderation_log to service_role;

grant select on public.app_limits to authenticated;
grant update (day_tokens, day_tokens_all, answer_tokens, minute_requests, file_bytes, item_files, person_bytes, reports_to_hide)
  on public.app_limits to authenticated;
create policy "members read the limits" on public.app_limits for select to authenticated using (true);
create policy "admins change the limits" on public.app_limits for update to authenticated
  using ((select private.is_staff()) and (select private.role_of(auth.uid())) = 'admin') with check (one);

grant select on public.profiles to anon, authenticated;
grant update (name, about) on public.profiles to authenticated;
create policy "people read profiles" on public.profiles for select to authenticated using (true);
create policy "people change their own profile" on public.profiles for update to authenticated
  using (id = (select auth.uid()) and (select private.may_speak())) with check (id = (select auth.uid()));

grant select on public.settings to authenticated;
grant update (look, time_zone) on public.settings to authenticated;
create policy "people read their own settings" on public.settings for select to authenticated using (id = (select auth.uid()));
create policy "people change their own settings" on public.settings for update to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));

grant select on public.standing to authenticated;
create policy "people read their own standing" on public.standing for select to authenticated
  using (id = (select auth.uid()) or (select private.is_staff()));

grant select on public.moderation_log to authenticated;
create policy "staff read the log" on public.moderation_log for select to authenticated using ((select private.is_staff()));

revoke execute on all functions in schema private from public, anon, authenticated;
grant execute on function private.role_of(uuid), private.is_staff(), private.is_banned(uuid), private.is_member(),
  private.may_speak(), private.has_key(text) to anon, authenticated, service_role;
revoke execute on function public.ban(uuid, text, timestamptz), public.mute(uuid, text, timestamptz),
  public.set_role(uuid, text), public.people(text, boolean, int) from public, anon;
grant execute on function public.ban(uuid, text, timestamptz), public.mute(uuid, text, timestamptz),
  public.set_role(uuid, text), public.people(text, boolean, int) to authenticated;
