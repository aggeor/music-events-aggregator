begin;
alter table public.music_events enable row level security;
revoke all on table public.music_events from public, anon, authenticated;
revoke all on sequence public.music_events_id_seq from public, anon, authenticated;
grant usage on schema public to anon;
grant select on public.music_events to anon;
create policy events_read on public.music_events for select to anon using (true);
commit;
