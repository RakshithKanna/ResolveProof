USE resolveproof_db;

-- 1. Before-fix diagnostic evidence
CREATE TABLE diagnostic_results (
    diagnostic_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT NOT NULL,
    contract_version_id INT,

    test_name VARCHAR(150) NOT NULL,
    test_function VARCHAR(150) NOT NULL,

    parameters_snapshot JSON NOT NULL,
    observed_result JSON,

    status ENUM(
        'COLLECTED',
        'ERROR'
    ) NOT NULL,

    error_message TEXT,

    collected_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (ticket_id)
        REFERENCES tickets(ticket_id),

    FOREIGN KEY (contract_version_id)
        REFERENCES resolution_contracts(contract_version_id)
);


-- 2. Verification attempts
CREATE TABLE verification_attempts (
    attempt_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT NOT NULL,
    contract_version_id INT NOT NULL,
    action_id INT NOT NULL,
    initiated_by INT NOT NULL,

    attempt_number INT NOT NULL,
    parameters_snapshot JSON NOT NULL,

    outcome ENUM(
        'RUNNING',
        'PASSED',
        'FAILED',
        'INCONCLUSIVE'
    ) NOT NULL DEFAULT 'RUNNING',

    decision_reason TEXT,

    started_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    completed_at TIMESTAMP NULL,

    UNIQUE (ticket_id, attempt_number),

    CHECK (attempt_number > 0),

    FOREIGN KEY (ticket_id)
        REFERENCES tickets(ticket_id),

    FOREIGN KEY (contract_version_id)
        REFERENCES resolution_contracts(contract_version_id),

    FOREIGN KEY (action_id)
        REFERENCES corrective_actions(action_id),

    FOREIGN KEY (initiated_by)
        REFERENCES users(user_id)
);


-- 3. Individual verification test results
CREATE TABLE verification_results (
    result_id INT AUTO_INCREMENT PRIMARY KEY,
    attempt_id INT NOT NULL,

    test_key VARCHAR(100) NOT NULL,
    test_name VARCHAR(150) NOT NULL,
    test_function VARCHAR(150) NOT NULL,

    test_type ENUM(
        'FUNCTIONAL',
        'SECURITY'
    ) NOT NULL,

    expected_result JSON NOT NULL,
    actual_result JSON,

    is_mandatory BOOLEAN NOT NULL DEFAULT TRUE,

    status ENUM(
        'PASSED',
        'FAILED',
        'INCONCLUSIVE'
    ) NOT NULL,

    error_message TEXT,

    executed_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (attempt_id, test_key),

    FOREIGN KEY (attempt_id)
        REFERENCES verification_attempts(attempt_id)
);