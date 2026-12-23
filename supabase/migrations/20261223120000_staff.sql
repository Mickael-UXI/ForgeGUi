-- What the app needs besides: an owner takes an item back, staff closes reports that are not true,
-- and one question for the numbers beside the names of the panel.

-- What staff decides about an item: "publish", "hide", "return" to its owner as a draft, or "keep":
-- it stays as it is, and the reports about it are closed.
create or replace function public.review_item(which uuid, decision text, reason text default '') returns void
language plpgsql security definer set search_path = '' as $$
declare
  whose uuid;
begin
  if not private.is_staff() then
    raise exception 'Only moderators can do this.' using errcode = '42501';
  end if;
  if decision not in ('publish', 'hide', 'return', 'keep') then
    raise exception 'This decision does not exist.' using errcode = 'P0001';
  end if;
  if decision = 'keep' then
    select owner into whose from public.items where id = which;
  else
    update public.items set
      status = case decision when 'publish' then 'public' when 'hide' then 'hidden' else 'draft' end,
      published_at = case when decision = 'publish' then coalesce(published_at, now()) else published_at end,
      note = left(coalesce(reason, ''), 500)
    where id = which and (decision <> 'publish' or status in ('waiting', 'hidden')) returning owner into whose;
  end if;
  if whose is null then
    raise exception 'This item cannot be changed like this.' using errcode = 'P0002';
  end if;
  update public.reports set open = false where item = which and comment is null and open;
  insert into public.moderation_log (actor, subject, action, reason, about)
  values (auth.uid(), whose, decision, left(coalesce(reason, ''), 500), jsonb_build_object('item', which));
end $$;

create function public.staff_numbers() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if not private.is_staff() then
    raise exception 'Only moderators can do this.' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'reports', (select count(distinct coalesce(comment, item)) from public.reports where open),
    'waiting', (select count(*) from public.items where status = 'waiting'),
    'people', (select count(*) from public.profiles),
    'items', (select count(*) from public.items where status = 'public'));
end $$;

-- --- nothing changes while it is checked ----------------------------------------------------------

-- The Edge Function looks into the files of a draft one after the other. Until now their owner could
-- exchange one that was looked at already. While an item is "checking" no file goes in, and a change
-- of its text makes the check void, because only the newest check knows the token.
alter table public.items drop constraint items_status_check;
alter table public.items add constraint items_status_check
  check (status in ('draft', 'checking', 'waiting', 'public', 'hidden'));
create table private.checks (
  item uuid primary key references public.items (id) on delete cascade,
  token uuid not null default gen_random_uuid(),
  at timestamptz not null default now()
);
alter table private.checks enable row level security;
revoke all on private.checks from public, anon, authenticated;

-- A check that never ended, because the function was stopped, holds an item for ten minutes.
create function private.is_checking(which uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select from private.checks where item = which and at > now() - interval '10 minutes')
$$;

create function public.begin_publication(which uuid, whose uuid) returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  it uuid;
begin
  update public.items set status = 'checking', note = ''
  where id = which and owner = whose and (status = 'draft' or (status = 'checking' and not private.is_checking(which)));
  if not found then
    return null;
  end if;
  insert into private.checks (item) values (which)
  on conflict (item) do update set token = gen_random_uuid(), at = now() returning token into it;
  return it;
end $$;

drop function public.finish_publication(uuid, uuid, boolean, text);
create function public.finish_publication(which uuid, proof uuid, fine boolean, says text default '') returns text
language plpgsql security definer set search_path = '' as $$
declare
  becomes text;
begin
  delete from private.checks where item = which and token = proof;
  if not found then
    return null;
  end if;
  update public.items set
    status = case when not fine then 'draft' when kind = 'api' then 'waiting' else 'public' end,
    published_at = case when fine and kind <> 'api' then coalesce(published_at, now()) else published_at end,
    note = left(coalesce(says, ''), 500)
  where id = which and status = 'checking' returning status into becomes;
  return becomes;
end $$;

-- Makes a draft of an item again: its files can be changed, and nobody else sees it any more.
create function public.withdraw_item(which uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  update public.items set status = 'draft', note = ''
  where id = which and owner = auth.uid()
    and (status in ('waiting', 'public') or (status = 'checking' and not private.is_checking(which)));
  if not found then
    raise exception 'This item cannot be changed like this.' using errcode = 'P0002';
  end if;
end $$;

-- As before, and the log says whose item or comment was hidden.
create or replace function private.after_report() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  most int := (select reports_to_hide from public.app_limits);
  whose uuid;
begin
  if new.comment is null then
    if (select count(distinct reporter) from public.reports where item = new.item and comment is null and open) >= most then
      update public.items set status = 'hidden', note = 'Reported by several people. A moderator will look at it.'
      where id = new.item and status = 'public' returning owner into whose;
      if found then
        insert into public.moderation_log (subject, action, reason, about) values (whose, 'hide', 'reports', jsonb_build_object('item', new.item));
      end if;
    end if;
  elsif (select count(distinct reporter) from public.reports where comment = new.comment and open) >= most then
    update public.comments set hidden = true where id = new.comment and not hidden returning author into whose;
    if found then
      insert into public.moderation_log (subject, action, reason, about) values (whose, 'hide comment', 'reports', jsonb_build_object('comment', new.comment, 'item', new.item));
    end if;
  end if;
  return null;
end $$;

revoke execute on function private.is_checking(uuid) from public, anon, authenticated;
revoke execute on function public.begin_publication(uuid, uuid), public.finish_publication(uuid, uuid, boolean, text)
  from public, anon, authenticated;
grant execute on function public.begin_publication(uuid, uuid), public.finish_publication(uuid, uuid, boolean, text) to service_role;
revoke execute on function public.withdraw_item(uuid), public.staff_numbers() from public, anon;
grant execute on function public.withdraw_item(uuid), public.staff_numbers() to authenticated;
