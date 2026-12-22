-- The marketplace: items, their files, likes, favourites, comments, downloads and reports.
--
-- An item begins as a draft. Only the Edge Function "forge", which looks inside the files, makes
-- it public; the database refuses every other way. Nothing that people upload is ever run.

create table public.items (
  id uuid primary key default gen_random_uuid(),
  owner uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  kind text not null check (kind in ('audio', 'vfx', 'vault', 'model', 'code', 'prompt', 'skill', 'mcp', 'api')),
  title text not null check (char_length(btrim(title)) between 3 and 80 and title !~ '[[:cntrl:]]'),
  summary text not null default '' check (char_length(summary) <= 200),
  description text not null default '' check (char_length(description) <= 8000),
  tags text[] not null default '{}' check (cardinality(tags) <= 8 and array_to_string(tags, ' ') ~ '^([a-z0-9][a-z0-9-]{0,23}( |$))*$'),
  license text not null check (license in ('CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0', 'CC-BY-NC-4.0', 'MIT', 'Apache-2.0', 'GPL-3.0', 'all-rights-reserved')),
  content text not null default '' check (length(content) <= 60000), -- the text of a prompt, a skill or some code
  link text check (link ~ '^https://[a-z0-9.-]+\.[a-z]{2,}(/[^\s<>"]*)?$' and length(link) <= 400),
  status text not null default 'draft' check (status in ('draft', 'waiting', 'public', 'hidden')),
  note text not null default '' check (char_length(note) <= 500), -- what staff or the check say to the owner
  likes int not null default 0,
  downloads int not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  published_at timestamptz,
  search tsvector,
  check (kind not in ('api', 'mcp') or link is not null)
);
create index on public.items (status, published_at desc);
create index on public.items (status, downloads desc);
create index on public.items (status, likes desc);
create index on public.items (owner);
create index on public.items using gin (search);
create index on public.items using gin (tags);

-- Which files belong to which kind. Pictures, and a short video, can show any item.
create function private.fits(kind text, role text, name text) returns boolean
language sql immutable set search_path = '' as $$
  select lower(name) ~ ('\.(' || case
    when role = 'preview' then 'png|jpg|webp|gif|mp4|webm'
    when kind = 'audio' then 'wav|mp3|ogg|flac'
    when kind = 'vfx' then 'png|webp|gif|mp4|webm|json|zip'
    when kind = 'vault' then 'md|zip'
    when kind = 'model' then 'glb|gltf|fbx|obj|stl|zip'
    when kind = 'code' then 'lua|luau|py|js|ts|cs|gd|glsl|txt|md|json|zip'
    when kind = 'prompt' then 'md|txt'
    when kind = 'skill' then 'md|zip'
    when kind = 'mcp' then 'json|md|zip'
    else 'no-file' end || ')$')
$$;

create table public.item_files (
  id uuid primary key default gen_random_uuid(),
  item uuid not null references public.items (id) on delete cascade,
  owner uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  role text not null default 'file' check (role in ('file', 'preview')),
  name text not null check (name ~ '^[^/\\[:cntrl:]]{1,100}\.[A-Za-z0-9]{1,5}$'),
  size bigint not null check (size > 0),
  position int not null default 0 check (position between 0 and 99),
  path text generated always as (owner::text || '/' || item::text || '/' || id::text || '.' || lower(substring(name from '[A-Za-z0-9]+$'))) stored,
  created_at timestamptz not null default now()
);
create index on public.item_files (item);
create unique index on public.item_files (path);

create table public.likes (
  item uuid not null references public.items (id) on delete cascade,
  person uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  at timestamptz not null default now(),
  primary key (item, person)
);
create table public.favourites (like public.likes including defaults,
  primary key (item, person),
  foreign key (item) references public.items (id) on delete cascade,
  foreign key (person) references public.profiles (id) on delete cascade);
create table public.downloads ( -- one for each person and day
  item uuid not null references public.items (id) on delete cascade,
  person uuid not null references public.profiles (id) on delete cascade,
  day date not null default (now() at time zone 'utc')::date,
  primary key (item, person, day)
);
create table public.comments (
  id uuid primary key default gen_random_uuid(),
  item uuid not null references public.items (id) on delete cascade,
  author uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  body text not null check (char_length(btrim(body)) between 1 and 1000),
  hidden boolean not null default false,
  created_at timestamptz not null default now()
);
create index on public.comments (item, created_at);
create table public.reports (
  id uuid primary key default gen_random_uuid(),
  item uuid not null references public.items (id) on delete cascade,
  comment uuid references public.comments (id) on delete cascade,
  reporter uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  reason text not null check (reason in ('stolen', 'harmful', 'key', 'offensive', 'spam', 'other')),
  details text not null default '' check (char_length(details) <= 500),
  open boolean not null default true,
  created_at timestamptz not null default now()
);
create unique index on public.reports (item, reporter, coalesce(comment, item)) where open;
create index on public.reports (created_at) where open;

-- --- rules that hold whoever writes ---------------------------------------------------------------

create function private.before_item() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.search := to_tsvector('simple', new.title || ' ' || new.summary || ' ' || array_to_string(new.tags, ' '));
  if private.has_key(concat_ws(' ', new.title, new.summary, new.description, new.content, new.link)) then
    raise exception 'This looks like a key or a password. Remove it.' using errcode = 'P0001';
  end if;
  if tg_op = 'UPDATE' and (new.title, new.summary, new.description, new.content, new.link, new.tags, new.license, new.kind)
         is distinct from (old.title, old.summary, old.description, old.content, old.link, old.tags, old.license, old.kind) then
    new.updated_at := now();
    if old.status <> 'hidden' then
      new.status := 'draft'; -- changed: it has to be checked again
    end if;
  end if;
  return new;
end $$;
create trigger before_item before insert or update on public.items
  for each row execute function private.before_item();

create function private.before_file() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  its public.items;
  most public.app_limits;
begin
  select * into its from public.items where id = new.item for update;
  select * into most from public.app_limits;
  if its.owner is distinct from new.owner or its.status <> 'draft' then
    raise exception 'Files can only be added to your own draft.' using errcode = '42501';
  end if;
  if not private.fits(its.kind, new.role, new.name) then
    raise exception 'This kind of file does not belong here.' using errcode = 'P0001';
  end if;
  if new.size > most.file_bytes then
    raise exception 'This file is too large.' using errcode = 'P0001';
  end if;
  if (select count(*) from public.item_files where item = new.item) >= most.item_files then
    raise exception 'This item has too many files.' using errcode = 'P0001';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(new.owner::text, 7));
  if (select coalesce(sum(size), 0) from public.item_files where owner = new.owner) + new.size > most.person_bytes then
    raise exception 'Your space in the marketplace is full.' using errcode = 'P0001';
  end if;
  return new;
end $$;
create trigger before_file before insert on public.item_files
  for each row execute function private.before_file();

-- So many of something in so much time.
create function private.not_too_many() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  found_now int;
  whose uuid := (to_jsonb(new) ->> tg_argv[0])::uuid;
begin
  perform pg_advisory_xact_lock(hashtextextended(whose::text || tg_table_name, 8));
  execute format('select count(*) from public.%I where %I = $1 and created_at > now() - $2::interval', tg_table_name, tg_argv[0])
    into found_now using whose, tg_argv[2];
  if found_now >= tg_argv[1]::int then
    raise exception 'That was a lot in a short time. Wait a little.' using errcode = 'P0001';
  end if;
  return new;
end $$;
create trigger not_too_many before insert on public.items for each row execute function private.not_too_many('owner', '20', '1 day');
create trigger not_too_many before insert on public.comments for each row execute function private.not_too_many('author', '10', '5 minutes');
create trigger not_too_many before insert on public.reports for each row execute function private.not_too_many('reporter', '20', '1 day');

create function private.before_comment() returns trigger
language plpgsql set search_path = '' as $$
begin
  if private.has_key(new.body) then
    raise exception 'This looks like a key or a password. Remove it.' using errcode = 'P0001';
  end if;
  return new;
end $$;
create trigger before_comment before insert or update on public.comments
  for each row execute function private.before_comment();

create function private.count_like() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if tg_op = 'INSERT' then
    update public.items set likes = likes + 1 where id = new.item;
  else
    update public.items set likes = likes - 1 where id = old.item;
  end if;
  return null;
end $$;
create trigger count_like after insert or delete on public.likes
  for each row execute function private.count_like();

-- Reports of different people hide an item until staff has looked at it.
create function private.after_report() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  most int := (select reports_to_hide from public.app_limits);
begin
  if new.comment is null then
    if (select count(distinct reporter) from public.reports where item = new.item and comment is null and open) >= most then
      update public.items set status = 'hidden', note = 'Reported by several people. A moderator will look at it.'
      where id = new.item and status = 'public';
      if found then
        insert into public.moderation_log (action, reason, about) values ('hide', 'reports', jsonb_build_object('item', new.item));
      end if;
    end if;
  elsif (select count(distinct reporter) from public.reports where comment = new.comment and open) >= most then
    update public.comments set hidden = true where id = new.comment;
  end if;
  return null;
end $$;
create trigger after_report after insert on public.reports
  for each row execute function private.after_report();

-- --- functions for the app ------------------------------------------------------------------------

create function private.can_see(which uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select from public.items i where i.id = which and (
      (i.status = 'public' and not private.is_banned(i.owner)) or i.owner = auth.uid() or private.is_staff())
  )
$$;

-- Counts a download, once for each person and day. The files themselves come from the storage.
create function public.count_download(which uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not private.is_member() or not exists (select from public.items where id = which and status = 'public') then
    raise exception 'This item cannot be downloaded.' using errcode = '42501';
  end if;
  insert into public.downloads (item, person) values (which, auth.uid()) on conflict do nothing;
  if found then
    update public.items set downloads = downloads + 1 where id = which;
  end if;
end $$;

-- What staff decides about an item: "publish", "hide", or "return" to its owner as a draft.
create function public.review_item(which uuid, decision text, reason text default '') returns void
language plpgsql security definer set search_path = '' as $$
declare
  whose uuid;
begin
  if not private.is_staff() then
    raise exception 'Only moderators can do this.' using errcode = '42501';
  end if;
  if decision not in ('publish', 'hide', 'return') then
    raise exception 'This decision does not exist.' using errcode = 'P0001';
  end if;
  update public.items set
    status = case decision when 'publish' then 'public' when 'hide' then 'hidden' else 'draft' end,
    published_at = case when decision = 'publish' then coalesce(published_at, now()) else published_at end,
    note = left(coalesce(reason, ''), 500)
  where id = which and (decision <> 'publish' or status in ('waiting', 'hidden')) returning owner into whose;
  if whose is null then
    raise exception 'This item cannot be changed like this.' using errcode = 'P0002';
  end if;
  update public.reports set open = false where item = which and comment is null and open;
  insert into public.moderation_log (actor, subject, action, reason, about)
  values (auth.uid(), whose, decision, left(coalesce(reason, ''), 500), jsonb_build_object('item', which));
end $$;

create function public.review_comment(which uuid, hide boolean, reason text default '') returns void
language plpgsql security definer set search_path = '' as $$
declare
  whose uuid;
begin
  if not private.is_staff() then
    raise exception 'Only moderators can do this.' using errcode = '42501';
  end if;
  update public.comments set hidden = hide where id = which returning author into whose;
  if whose is null then
    raise exception 'This comment does not exist.' using errcode = 'P0002';
  end if;
  update public.reports set open = false where comment = which and open;
  insert into public.moderation_log (actor, subject, action, reason, about)
  values (auth.uid(), whose, case when hide then 'hide comment' else 'show comment' end, left(coalesce(reason, ''), 500), jsonb_build_object('comment', which));
end $$;

-- Only the Edge Function "forge" calls this, after it looked into every file.
create function public.finish_publication(which uuid, whose uuid, fine boolean, says text default '') returns text
language plpgsql security definer set search_path = '' as $$
declare
  becomes text;
begin
  update public.items set
    status = case when not fine then 'draft' when kind = 'api' then 'waiting' else 'public' end,
    published_at = case when fine and kind <> 'api' then coalesce(published_at, now()) else published_at end,
    note = left(coalesce(says, ''), 500)
  where id = which and owner = whose and status = 'draft' returning status into becomes;
  return becomes;
end $$;

-- --- rights and policies --------------------------------------------------------------------------

do $$
declare
  name text;
begin
  foreach name in array array['items', 'item_files', 'likes', 'favourites', 'downloads', 'comments', 'reports'] loop
    execute format('alter table public.%I enable row level security', name);
    execute format('revoke all on public.%I from public, anon, authenticated', name);
    execute format('grant all on public.%I to service_role', name);
  end loop;
end $$;

grant select on public.items, public.item_files, public.comments to anon, authenticated;
grant insert (kind, title, summary, description, tags, license, content, link), delete on public.items to authenticated;
grant update (kind, title, summary, description, tags, license, content, link) on public.items to authenticated;
create policy "everybody sees public items" on public.items for select to anon, authenticated
  using (status = 'public' and not private.is_banned(owner));
create policy "owners and staff see the rest" on public.items for select to authenticated
  using (owner = (select auth.uid()) or (select private.is_staff()));
create policy "members write drafts" on public.items for insert to authenticated
  with check (owner = (select auth.uid()) and status = 'draft' and (select private.may_speak()));
create policy "owners change their items" on public.items for update to authenticated
  using (owner = (select auth.uid()) and status <> 'hidden' and (select private.may_speak()))
  with check (owner = (select auth.uid()));
create policy "owners delete their items" on public.items for delete to authenticated using (owner = (select auth.uid()));

create policy "visitors see who published" on public.profiles for select to anon
  using (exists (select from public.items i where i.owner = profiles.id and i.status = 'public'));

grant insert (item, role, name, size, position), delete on public.item_files to authenticated;
create policy "files are seen with their item" on public.item_files for select to anon, authenticated using (private.can_see(item));
create policy "owners add files to drafts" on public.item_files for insert to authenticated
  with check (owner = (select auth.uid()) and (select private.may_speak()));
create policy "owners take files out of drafts" on public.item_files for delete to authenticated
  using (owner = (select auth.uid()) and exists (select from public.items i where i.id = item and i.status = 'draft'));

grant select, insert (item), delete on public.likes, public.favourites to authenticated;
create policy "people see their likes" on public.likes for select to authenticated using (person = (select auth.uid()));
create policy "members like" on public.likes for insert to authenticated
  with check (person = (select auth.uid()) and (select private.is_member()) and private.can_see(item));
create policy "people take a like back" on public.likes for delete to authenticated using (person = (select auth.uid()));
create policy "people see their favourites" on public.favourites for select to authenticated using (person = (select auth.uid()));
create policy "members keep favourites" on public.favourites for insert to authenticated
  with check (person = (select auth.uid()) and (select private.is_member()) and private.can_see(item));
create policy "people drop favourites" on public.favourites for delete to authenticated using (person = (select auth.uid()));

grant select on public.downloads to authenticated;
create policy "people see their downloads" on public.downloads for select to authenticated using (person = (select auth.uid()));

grant insert (item, body), delete on public.comments to authenticated;
create policy "comments are seen with their item" on public.comments for select to anon, authenticated
  using (not hidden and not private.is_banned(author) and private.can_see(item));
create policy "authors and staff see hidden comments" on public.comments for select to authenticated
  using (author = (select auth.uid()) or (select private.is_staff()));
create policy "members who are not muted comment" on public.comments for insert to authenticated
  with check (author = (select auth.uid()) and (select private.may_speak()) and private.can_see(item));
create policy "authors delete their comments" on public.comments for delete to authenticated using (author = (select auth.uid()));

grant select, insert (item, comment, reason, details) on public.reports to authenticated;
create policy "people see their reports, staff all" on public.reports for select to authenticated
  using (reporter = (select auth.uid()) or (select private.is_staff()));
create policy "members report" on public.reports for insert to authenticated
  with check (reporter = (select auth.uid()) and (select private.is_member()) and private.can_see(item)
    and (comment is null or exists (select from public.comments c where c.id = comment and c.item = reports.item)));

revoke execute on all functions in schema private from public, anon, authenticated;
grant execute on function private.role_of(uuid), private.is_staff(), private.is_banned(uuid), private.is_member(),
  private.may_speak(), private.has_key(text), private.can_see(uuid) to anon, authenticated, service_role;
revoke execute on function public.count_download(uuid), public.review_item(uuid, text, text),
  public.review_comment(uuid, boolean, text), public.finish_publication(uuid, uuid, boolean, text) from public, anon, authenticated;
grant execute on function public.count_download(uuid), public.review_item(uuid, text, text), public.review_comment(uuid, boolean, text) to authenticated;
grant execute on function public.finish_publication(uuid, uuid, boolean, text) to service_role;

-- --- the storage ----------------------------------------------------------------------------------

-- Private: a file is only served to somebody who may see its item. No type that a browser runs.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types) values ('market', 'market', false, 52428800, array[
  'audio/wav', 'audio/mpeg', 'audio/ogg', 'audio/flac', 'image/png', 'image/jpeg', 'image/webp', 'image/gif',
  'video/mp4', 'video/webm', 'model/gltf-binary', 'model/gltf+json', 'application/zip', 'application/json',
  'application/octet-stream', 'text/plain'])
on conflict (id) do update set public = false, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

create function private.may_upload(wanted text) returns boolean
language sql stable security definer set search_path = '' as $$
  select private.may_speak() and exists (
    select from public.item_files f join public.items i on i.id = f.item
    where f.path = wanted and f.owner = auth.uid() and i.status = 'draft')
$$;
create function private.may_download(wanted text) returns boolean
language sql stable security definer set search_path = '' as $$
  select private.is_member() and exists (select from public.item_files f where f.path = wanted and private.can_see(f.item))
$$;
revoke execute on function private.may_upload(text), private.may_download(text) from public, anon;
grant execute on function private.may_upload(text), private.may_download(text) to authenticated, service_role;

create policy "forge: members read files they may see" on storage.objects for select to authenticated
  using (bucket_id = 'market' and private.may_download(name));
create policy "forge: owners upload to drafts" on storage.objects for insert to authenticated
  with check (bucket_id = 'market' and private.may_upload(name));
create policy "forge: owners delete their files" on storage.objects for delete to authenticated
  using (bucket_id = 'market' and (storage.foldername(name))[1] = (select auth.uid())::text);
