USE resolveproof_db;

CREATE TABLE audit_logs (
    audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    ticket_id INT,
    actor_id INT,

    actor_type ENUM(
        'USER',
        'SYSTEM'
    ) NOT NULL,

    event_type VARCHAR(100) NOT NULL,
    event_source VARCHAR(100) NOT NULL,
    event_description VARCHAR(500) NOT NULL,

    event_details JSON,

    created_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (ticket_id)
        REFERENCES tickets(ticket_id),

    FOREIGN KEY (actor_id)
        REFERENCES users(user_id),

    CHECK (
        (actor_type = 'USER' AND actor_id IS NOT NULL)
        OR
        (actor_type = 'SYSTEM' AND actor_id IS NULL)
    ),

    INDEX idx_audit_ticket_time (ticket_id, created_at)
);