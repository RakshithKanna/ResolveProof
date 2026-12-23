-- Helpdesk only. Select the intended schema explicitly. No automatic links.
CREATE TABLE employee_identity_mappings (
    mapping_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    asset_id INT NOT NULL,
    target_origin VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    target_user_id INT NOT NULL,
    target_username VARCHAR(100) NOT NULL,
    created_by INT NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    deactivated_by INT NULL,
    deactivated_at TIMESTAMP(6) NULL,
    -- Unique keys allow multiple NULLs, preserving every retired mapping.
    active_slot TINYINT GENERATED ALWAYS AS (
        IF(deactivated_at IS NULL, 1, NULL)
    ) STORED,
    FOREIGN KEY (employee_id) REFERENCES users(user_id),
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id),
    FOREIGN KEY (created_by) REFERENCES users(user_id),
    FOREIGN KEY (deactivated_by) REFERENCES users(user_id),
    CONSTRAINT chk_mapping_identity CHECK (
        target_user_id > 0 AND CHAR_LENGTH(TRIM(target_username)) > 0
        AND CHAR_LENGTH(TRIM(target_origin)) > 0
    ),
    CONSTRAINT chk_mapping_retirement CHECK (
        (deactivated_at IS NULL AND deactivated_by IS NULL)
        OR (deactivated_at IS NOT NULL AND deactivated_by IS NOT NULL
            AND deactivated_at >= created_at)
    ),
    UNIQUE KEY uq_asset_employee (asset_id, employee_id, active_slot),
    UNIQUE KEY uq_asset_target (asset_id, target_user_id, active_slot),
    -- A second asset registration cannot bypass the same provider's uniqueness.
    UNIQUE KEY uq_origin_employee (target_origin, employee_id, active_slot),
    UNIQUE KEY uq_origin_target (target_origin, target_user_id, active_slot)
) ENGINE=InnoDB;
