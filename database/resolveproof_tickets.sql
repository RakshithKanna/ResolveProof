USE resolveproof_db;

-- 1. Incident tickets
CREATE TABLE tickets (
    ticket_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,

    reported_by INT NOT NULL,
    assigned_engineer_id INT,
    asset_id INT,

    suggested_category_id INT,
    confirmed_category_id INT,

    provisional_contract_version_id INT,
    confirmed_contract_version_id INT,

    ticket_parameters JSON,
    root_cause TEXT,

    status ENUM(
        'OPEN',
        'ASSIGNED',
        'INVESTIGATING',
        'PENDING_VERIFICATION',
        'VERIFICATION_FAILED',
        'EVIDENCE_REQUIRED',
        'VERIFIED_RESOLVED',
        'PENDING_MANUAL_VERIFICATION',
        'MANUALLY_RESOLVED'
    ) NOT NULL DEFAULT 'OPEN',

    created_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    FOREIGN KEY (reported_by)
        REFERENCES users(user_id),

    FOREIGN KEY (assigned_engineer_id)
        REFERENCES users(user_id),

    FOREIGN KEY (asset_id)
        REFERENCES assets(asset_id),

    FOREIGN KEY (suggested_category_id)
        REFERENCES incident_categories(category_id),

    FOREIGN KEY (confirmed_category_id)
        REFERENCES incident_categories(category_id),

    FOREIGN KEY (provisional_contract_version_id)
        REFERENCES resolution_contracts(contract_version_id),

    FOREIGN KEY (confirmed_contract_version_id)
        REFERENCES resolution_contracts(contract_version_id)
);

-- 2. Engineer-reported corrective actions
CREATE TABLE corrective_actions (
    action_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT NOT NULL,
    engineer_id INT NOT NULL,
    action_description TEXT NOT NULL,

    created_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (ticket_id)
        REFERENCES tickets(ticket_id),

    FOREIGN KEY (engineer_id)
        REFERENCES users(user_id)
);

-- 3. In-application notifications
CREATE TABLE notifications (
    notification_id INT AUTO_INCREMENT PRIMARY KEY,
    recipient_id INT NOT NULL,
    ticket_id INT NOT NULL,
    message VARCHAR(500) NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (recipient_id)
        REFERENCES users(user_id),

    FOREIGN KEY (ticket_id)
        REFERENCES tickets(ticket_id)
);