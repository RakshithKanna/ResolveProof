USE resolveproof_db;

-- Remove existing broad privileges
REVOKE ALL PRIVILEGES, GRANT OPTION
FROM 'resolveproof_app'@'127.0.0.1';


-- User and asset management
GRANT SELECT, INSERT, UPDATE
ON resolveproof_db.users
TO 'resolveproof_app'@'127.0.0.1';

-- On V1.1 installations with migration 002, also apply
-- migrations/v1_1/002_mapping_grants.sql after this privilege reset.

GRANT SELECT, INSERT, UPDATE
ON resolveproof_db.assets
TO 'resolveproof_app'@'127.0.0.1';


-- Categories and engineer specializations
GRANT SELECT, INSERT
ON resolveproof_db.incident_categories
TO 'resolveproof_app'@'127.0.0.1';

GRANT SELECT, INSERT, DELETE
ON resolveproof_db.engineer_specializations
TO 'resolveproof_app'@'127.0.0.1';


-- Classification rules
GRANT SELECT, INSERT, UPDATE
ON resolveproof_db.classification_rules
TO 'resolveproof_app'@'127.0.0.1';


-- Ticket management and notifications
GRANT SELECT, INSERT, UPDATE
ON resolveproof_db.tickets
TO 'resolveproof_app'@'127.0.0.1';

GRANT SELECT, INSERT, UPDATE
ON resolveproof_db.notifications
TO 'resolveproof_app'@'127.0.0.1';


-- Immutable contract versions
GRANT SELECT, INSERT
ON resolveproof_db.resolution_contracts
TO 'resolveproof_app'@'127.0.0.1';


-- Historical evidence
GRANT SELECT, INSERT
ON resolveproof_db.corrective_actions
TO 'resolveproof_app'@'127.0.0.1';

GRANT SELECT, INSERT
ON resolveproof_db.diagnostic_results
TO 'resolveproof_app'@'127.0.0.1';

GRANT SELECT, INSERT
ON resolveproof_db.verification_results
TO 'resolveproof_app'@'127.0.0.1';


-- Verification attempts
GRANT SELECT, INSERT
ON resolveproof_db.verification_attempts
TO 'resolveproof_app'@'127.0.0.1';

GRANT UPDATE (
    outcome,
    decision_reason,
    completed_at
)
ON resolveproof_db.verification_attempts
TO 'resolveproof_app'@'127.0.0.1';


-- Append-only audit logs
GRANT SELECT, INSERT
ON resolveproof_db.audit_logs
TO 'resolveproof_app'@'127.0.0.1';
