# V1.1 Helpdesk migration 001

`001_incident_scope.sql` extends the existing V1.0 `tickets` table. It has
no `USE` statement. Select the intended Helpdesk database explicitly in
the migration client. Do not run it against Company Lab or rerun the V1.0
schema scripts on an installed database.

## Before applying

1. Rehearse on an isolated MySQL 8.0 instance with enforced CHECK constraints.
   For a fresh rehearsal, use the V1.0 foundation, contracts, tickets,
   verification and audit scripts in that order. Those scripts select
   `resolveproof_db`, so use a separate instance. Use synthetic fixtures.
2. Confirm the server and selected database. Compare the table definition
   with [the V1.0 schema](../../resolveproof_tickets.sql). Stop if any of
   the four new columns or the named constraint already exists.
3. Before changing an installed database, schedule a pause in writes,
   take a backup outside the repository and verify it can be restored
   into an isolated instance. Record ticket counts by status. Use a
   migration account, leaving runtime permissions unchanged.

```sql
SELECT VERSION(), DATABASE();
SHOW CREATE TABLE tickets;
SELECT status, COUNT(*) FROM tickets GROUP BY status;
```

## Apply and verify

Run the single ALTER once in the approved database. Repeat the schema and
count checks. The original seven foreign keys and counts should be unchanged.
Before restarting writes, the following query should return zero.

```sql
SELECT COUNT(*) FROM tickets
WHERE scope_revision <> 0 OR incident_scope IS NOT NULL
   OR affected_resource_key IS NOT NULL OR affected_operation IS NOT NULL;
```

| Revision | JSON kind | Resource and operation |
| --- | --- | --- |
| 0 | SQL NULL for the entire scope | Both NULL for legacy records |
| 1 or higher | RESOURCE | Approved resource key and READ |
| 1 or higher | UNKNOWN | Both NULL |
| 1 or higher | UNSUPPORTED | Both NULL |

The check enforces the shape. The API must validate the key against the
registered asset's catalogue. A resource selection does not grant access
or establish coverage. Revision zero must never be treated as confirmed
scope. Existing ticket text and resolution history stay intact.

## Recovery

If the ALTER fails, keep writes paused and inspect the schema before retrying.
Do not rely on a transaction rollback for DDL. If validation fails after the
ALTER, retain the database for diagnosis and verify the backup in a separate
instance. For an application rollback, V1.0's explicit column lists can
coexist with the added fields. Keep automated closure disabled until scope
checks are available. Preserve any newer records before authorizing a
restore. Dropping these columns would discard scope history.

## Phase 1A checks

On a disposable MySQL 8.0.42 instance, the migration preserved the status,
timestamps, reporter, title, description, IDs and ticket parameters of
synthetic open and verified tickets. All three scope kinds were accepted.
MySQL rejected an unsupported operation, missing resource, missing kind,
missing JSON at revision one, a resource on an unknown scope and a populated
scope at revision zero.

For the database-free regression subset, run from the repository root in
PowerShell.

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/unit tests/integration/test_asset_resources.py tests/integration/test_helpdesk_frontend.py tests/integration/test_verification_executor.py -k "not actual_company_lab" -q
```

The excluded executor cases forward requests to the database-backed Company
Lab. Before running the full suite, provision isolated fixtures for seeded
users, assets, specializations, contract versions and the demonstration
ticket used by `test_helpdesk_triage.py`. Some Company Lab tests commit
changes. Keep the release smoke script separate because it changes lab
configuration and creates permanent tickets.
