-- Replace the source allowlist atomically. Existing preferences are never rewritten.
alter table public.user_preferences
    drop constraint user_preferences_sources_check,
    add constraint user_preferences_sources_check check (
        cardinality(sources) > 0 and array_ndims(sources) = 1 and
        sources <@ array['Tech publications', 'Research papers', 'GitHub',
                         'Social media', 'Hacker News']
    );
