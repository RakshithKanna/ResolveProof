-- Select the intended Helpdesk database explicitly in the migration client.
-- Apply once after the preflight and backup checks in README.md.
-- Revision 0 identifies a legacy ticket. Never infer coverage from free text.
ALTER TABLE tickets
    ADD COLUMN affected_resource_key VARCHAR(100) NULL,
    ADD COLUMN affected_operation VARCHAR(40) NULL,
    ADD COLUMN incident_scope JSON NULL,
    ADD COLUMN scope_revision INT UNSIGNED NOT NULL DEFAULT 0,
    ADD CONSTRAINT chk_ticket_scope_revision CHECK (
        (scope_revision = 0 AND incident_scope IS NULL
            AND affected_resource_key IS NULL AND affected_operation IS NULL)
        OR
        (scope_revision > 0 AND incident_scope IS NOT NULL
            AND JSON_TYPE(incident_scope) = 'OBJECT'
            AND JSON_CONTAINS_PATH(incident_scope, 'one', '$.kind') = 1
            AND (
                (JSON_UNQUOTE(JSON_EXTRACT(incident_scope, '$.kind')) = 'RESOURCE'
                    AND affected_resource_key IS NOT NULL
                    AND CHAR_LENGTH(TRIM(affected_resource_key)) > 0
                    AND affected_operation IS NOT NULL
                    AND CAST(affected_operation AS BINARY) = 'READ')
                OR
                (JSON_UNQUOTE(JSON_EXTRACT(incident_scope, '$.kind'))
                    IN ('UNKNOWN', 'UNSUPPORTED')
                    AND affected_resource_key IS NULL AND affected_operation IS NULL)
            ))
    );
