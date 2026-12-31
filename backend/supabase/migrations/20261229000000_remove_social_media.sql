-- Never delete a preference record or subscribe a reader to a replacement source.
do $$
begin
    if exists (
        select 1 from public.user_preferences where sources <@ array['Social media']
    ) then
        raise exception 'Choose another source for readers whose only source is Social media before migrating.';
    end if;

    update public.user_preferences
    set sources = array_remove(sources, 'Social media')
    where 'Social media' = any(sources);

    alter table public.user_preferences
        drop constraint user_preferences_sources_check,
        add constraint user_preferences_sources_check check (
            cardinality(sources) > 0 and array_ndims(sources) = 1 and
            sources <@ array['Tech publications', 'Research papers', 'GitHub', 'Hacker News']
        );
end $$;
