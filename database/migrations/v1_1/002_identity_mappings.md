# Employee identity mappings

Use MySQL 8.0 with enforced checks. Apply only to Helpdesk after migration
001. Company Lab needs no schema or account changes. Existing tickets,
scope revisions, bindings and verification results are unchanged.

## Deployment

1. Obtain separate approval for the live backup, migration and limited
   grant. Pause writes, confirm the server, database and runtime account,
   create a full backup outside Git and verify an isolated restore.
2. Confirm the selected database is `resolveproof_db`, the four ticket
   scope columns exist, and `employee_identity_mappings` is absent.
   Stop on a partial installation or unexpected state.
3. Apply `002_employee_identity_mappings.sql` once to the selected
   Helpdesk schema. Inspect `SHOW CREATE TABLE employee_identity_mappings`.
   Check the four foreign keys, four unique keys, two checks and generated
   active slot. The initial mapping count must be zero.
4. Apply `002_mapping_grants.sql` only after confirming the runtime
   account and database match the script. The account needs SELECT,
   INSERT and UPDATE on the two retirement columns only. Do not run
   the full permissions reset on an installed system. If provisioning
   a new isolated installation, apply the mapping grant after that reset.
5. Check grants and read the new empty history with the runtime account.
   Compare all previous table contents with the baseline before allowing
   writes. Run the regression suite only on disposable databases.

DDL and grants commit separately. On failure stop and inspect the actual
state before retrying. Preserve the table and audit history if reverting
the application. The previous code can coexist with this table.

## Administration

Use Administration > Employee identity mappings > Manage employee
identities. Select an employee and application. Check current mapping
revalidates the selected pair. To create a link, obtain the numeric target
ID from the authorized target directory or the employee's authenticated
Company Lab profile. Never substitute a Helpdesk ID. Verify the account
ownership independently before linking it.

Company Lab currently uses the same canonical usernames as the seeded
Helpdesk employees. The protected snapshot must confirm the exact target
ID, active status and matching username. Distinct usernames need a
separately approved provider policy. Only the approved local origin is
supported. An unavailable or inconsistent snapshot cannot validate a link.

History reflects recorded links. It does not guarantee current target
availability. Deactivate an obsolete mapping before linking a replacement.
Deactivation works while the provider is offline. There is no delete,
edit-in-place, automatic import or ticket backfill. Only creation and
deactivation emit mapping audit events. Neither grants application access.
