create table public.user_preferences (
    user_id uuid primary key default auth.uid() references auth.users (id) on delete cascade,
    topics text[] not null check (
        cardinality(topics) > 0 and array_ndims(topics) = 1 and
        topics <@ array['Artificial intelligence', 'Machine Learning', 'Startups',
                        'Cybersecurity', 'Robotics', 'Space', 'Semiconductors']
    ),
    sources text[] not null check (
        cardinality(sources) > 0 and array_ndims(sources) = 1 and
        sources <@ array['Tech publications', 'Research papers', 'GitHub',
                         'Company blogs', 'Independent writers']
    ),
    evidence_level text not null check (evidence_level in ('exploratory', 'balanced', 'strict')),
    delivery_time time without time zone not null check (
        delivery_time < time '24:00' and extract(second from delivery_time) = 0
    ),
    timezone text not null check (btrim(timezone) <> '')
);

alter table public.user_preferences enable row level security;

revoke all on public.user_preferences from public, anon, authenticated;
grant select, insert, update on public.user_preferences to authenticated, service_role;

create policy read_own_preferences on public.user_preferences
    for select to authenticated using (user_id = (select auth.uid()));

create policy insert_own_preferences on public.user_preferences
    for insert to authenticated with check (user_id = (select auth.uid()));

create policy update_own_preferences on public.user_preferences
    for update to authenticated using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));
