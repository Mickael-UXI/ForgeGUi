-- Tokens that people use through the Edge Function "forge". Counted here, by the server alone.

create table public.usage (
  person uuid not null references public.profiles (id) on delete cascade,
  day date not null default (now() at time zone 'utc')::date,
  input_tokens bigint not null default 0,
  output_tokens bigint not null default 0,
  requests int not null default 0,
  primary key (person, day)
);
create index on public.usage (day);

-- What running requests may still use. One that never ends is forgotten after ten minutes.
create table private.reservations (
  id uuid primary key default gen_random_uuid(),
  person uuid not null references public.profiles (id) on delete cascade,
  tokens bigint not null check (tokens > 0),
  at timestamptz not null default now()
);
create index on private.reservations (person, at);
alter table private.reservations enable row level security;
revoke all on private.reservations from public, anon, authenticated;

create function private.left_today(whose uuid) returns bigint
language sql stable security definer set search_path = '' as $$
  with live as (select person, tokens from private.reservations where at > now() - interval '10 minutes'),
    used as (select person, input_tokens + output_tokens as tokens from public.usage where day = (now() at time zone 'utc')::date),
    every as (select * from live union all select * from used)
  select greatest(least(
    l.day_tokens - (select coalesce(sum(tokens), 0) from every where person = whose),
    l.day_tokens_all - (select coalesce(sum(tokens), 0) from every)), 0)::bigint
  from public.app_limits l
$$;

-- Takes tokens out of today's limit before a request runs. Says why when it must not run.
create function public.reserve_tokens(whose uuid, wanted bigint) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  it uuid;
  most public.app_limits;
begin
  perform pg_advisory_xact_lock(hashtextextended('forge ai', 9)); -- one after the other: the limit of all is shared
  select * into most from public.app_limits;
  if not exists (select from public.standing where id = whose) or private.is_banned(whose) then
    return jsonb_build_object('refused', 'banned');
  end if;
  delete from private.reservations where at <= now() - interval '1 day';
  if (select count(*) from private.reservations where person = whose and at > now() - interval '1 minute') >= most.minute_requests then
    return jsonb_build_object('refused', 'minute');
  end if;
  if wanted <= 0 or private.left_today(whose) < wanted then
    return jsonb_build_object('refused', 'day', 'left', private.left_today(whose));
  end if;
  insert into private.reservations (person, tokens) values (whose, wanted) returning id into it;
  return jsonb_build_object('reservation', it, 'left', private.left_today(whose));
end $$;

-- Puts the real numbers in the place of the reservation. The row stays, empty, to count requests per minute.
create function public.settle_tokens(reservation uuid, input bigint, output bigint) returns void
language plpgsql security definer set search_path = '' as $$
declare
  whose uuid;
begin
  update private.reservations set tokens = 1, at = least(at, now()) where id = reservation and tokens > 1 returning person into whose;
  if whose is null then
    return; -- settled before
  end if;
  insert into public.usage as u (person, input_tokens, output_tokens, requests)
  values (whose, greatest(input, 0), greatest(output, 0), 1)
  on conflict (person, day) do update set input_tokens = u.input_tokens + excluded.input_tokens,
    output_tokens = u.output_tokens + excluded.output_tokens, requests = u.requests + 1;
end $$;

-- For the person who asks: used and left today.
create function public.my_usage() returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'left', private.left_today(auth.uid()),
    'limit', (select day_tokens from public.app_limits),
    'used', coalesce((select input_tokens + output_tokens from public.usage where person = auth.uid() and day = (now() at time zone 'utc')::date), 0),
    'resets_at', extract(epoch from (date_trunc('day', now() at time zone 'utc') + interval '1 day') at time zone 'utc'))
$$;

alter table public.usage enable row level security;
revoke all on public.usage from public, anon, authenticated;
grant all on public.usage to service_role;
grant select on public.usage to authenticated;
create policy "people see their usage, staff all" on public.usage for select to authenticated
  using (person = (select auth.uid()) or (select private.is_staff()));

revoke execute on function private.left_today(uuid) from public, anon, authenticated;
revoke execute on function public.reserve_tokens(uuid, bigint), public.settle_tokens(uuid, bigint, bigint), public.my_usage() from public, anon, authenticated;
grant execute on function public.reserve_tokens(uuid, bigint), public.settle_tokens(uuid, bigint, bigint) to service_role;
grant execute on function public.my_usage() to authenticated;
