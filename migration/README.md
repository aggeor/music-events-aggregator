# Supabase cutover

The default branch runs the seven Python crawlers in order. GitHub Actions uses
the session pooler on port 5432, a dedicated writer role and DB_SSL=require.
Set SUPABASE_DB_URL in Actions secrets to the writer connection URI. Never
use the project administrator credential in Actions. The writer needs USAGE
on the selected schema and ID sequence and SELECT, INSERT and UPDATE on the
events table. Grant corresponding policies for an RLS-protected target.
Verify current_schema() and table permissions as the writer before dispatch.

## Rehearsal

1. Save a custom pg_dump of the NAS database, verify its SHA-256 on two
   devices and inspect pg_restore --list. Keep passwords outside the repo.
2. Create the target from database.db.Base in a transaction with RLS enabled
   and client grants revoked. Use a Postgres client at least as new as the
   source. Load only the event COPY data into a temporary staging table.
   Check columns, nullable fields, duplicate non-null detail URLs, IDs and
   source totals. Preserve the source sequence state, including unused IDs.
3. Insert into the empty destination and compare both directions with
   EXCEPT ALL in the same transaction. Compare the exported COPY rows again
   after commit. Apply access.sql once to enable anonymous SELECT.
4. Clone the table into a private rehearsal schema with an independent
   sequence. Set the writer search_path to rehearsal. Confirm it cannot
   update public.music_events. Manually dispatch Crawl music events.
   Check all source results and repeat to check duplicate behavior.
5. The web client uses NEXT_PUBLIC_SUPABASE_URL and
   NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY. Test both tabs, exact counts,
   adjacent pages and missing dates or venues. Check the iOS build too.

## Production

Disable the NAS task and drain active crawlers. Repeat the dump and comparison
with writes frozen. Reconcile any changes by ID in a transaction before
switching clients. Never clean the project or replace rows from rehearsal.
Back up the verified target. Change the writer to public with narrowly scoped
RLS policies and verify using a new connection. Run once manually. Only after
validation set the Actions variable CRAWL_ENABLED=true for 23:30 Europe/Athens.
Empty sources emit warnings. Exceptions or a completely empty run fail the job.
Successful sources commit independently. Inspect them before retrying.

## Rollback

Unset CRAWL_ENABLED and wait for active jobs to stop. Export any new cloud
writes before switching back. Reconcile the delta first. Restore the previous
web deployment and resume the NAS job only when the NAS database is current.
Keep the NAS volume, old API for installed clients and both backup copies
through the observation window. Retire the API only after client migration.
