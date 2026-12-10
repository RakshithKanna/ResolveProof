USE resolveproof_db;

-- 1. Incident classification rules
CREATE TABLE classification_rules (
    rule_id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    keyword VARCHAR(150) NOT NULL,
    priority INT NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    UNIQUE (category_id, keyword),
    CHECK (priority > 0),

    FOREIGN KEY (category_id)
        REFERENCES incident_categories(category_id)
);

-- 2. Versioned resolution contracts
CREATE TABLE resolution_contracts (
    contract_version_id INT AUTO_INCREMENT PRIMARY KEY,
    contract_code VARCHAR(100) NOT NULL,
    version_number INT NOT NULL DEFAULT 1,
    contract_name VARCHAR(150) NOT NULL,
    category_id INT NOT NULL,
    asset_id INT NOT NULL,
    contract_definition JSON NOT NULL,
    approved_by INT NOT NULL,
    approved_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (contract_code, version_number),
    CHECK (version_number > 0),

    FOREIGN KEY (category_id)
        REFERENCES incident_categories(category_id),

    FOREIGN KEY (asset_id)
        REFERENCES assets(asset_id),

    FOREIGN KEY (approved_by)
        REFERENCES users(user_id)
);
-- Initial classification rules

INSERT INTO classification_rules
    (category_id, keyword, priority)
SELECT category_id, 'access denied', 10
FROM incident_categories
WHERE category_code = 'ACCESS_PERMISSION';

INSERT INTO classification_rules
    (category_id, keyword, priority)
SELECT category_id, 'permission denied', 10
FROM incident_categories
WHERE category_code = 'ACCESS_PERMISSION';

INSERT INTO classification_rules
    (category_id, keyword, priority)
SELECT category_id, 'application unavailable', 10
FROM incident_categories
WHERE category_code = 'APPLICATION_FAILURE';

INSERT INTO classification_rules
    (category_id, keyword, priority)
SELECT category_id, 'application crashed', 10
FROM incident_categories
WHERE category_code = 'APPLICATION_FAILURE';

INSERT INTO classification_rules
    (category_id, keyword, priority)
SELECT category_id, 'database connection failed', 10
FROM incident_categories
WHERE category_code = 'DATABASE_CONNECTIVITY';

INSERT INTO classification_rules
    (category_id, keyword, priority)
SELECT category_id, 'database timeout', 10
FROM incident_categories
WHERE category_code = 'DATABASE_CONNECTIVITY';