-- Apply separately after 002 on the approved Helpdesk installation only.
GRANT SELECT, INSERT, UPDATE (deactivated_by, deactivated_at)
ON resolveproof_db.employee_identity_mappings
TO 'resolveproof_app'@'127.0.0.1';
