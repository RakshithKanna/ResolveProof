USE resolveproof_db;

-- 1. Helpdesk user accounts
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('employee', 'engineer', 'admin') NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Supported incident categories
CREATE TABLE incident_categories (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    category_code VARCHAR(50) NOT NULL UNIQUE,
    category_name VARCHAR(100) NOT NULL
);

-- 3. Engineer specialization mapping
CREATE TABLE engineer_specializations (
    engineer_id INT NOT NULL,
    category_id INT NOT NULL,

    PRIMARY KEY (engineer_id, category_id),

    FOREIGN KEY (engineer_id)
        REFERENCES users(user_id),

    FOREIGN KEY (category_id)
        REFERENCES incident_categories(category_id)
);

-- 4. Registered target applications
CREATE TABLE assets (
    asset_id INT AUTO_INCREMENT PRIMARY KEY,
    asset_name VARCHAR(100) NOT NULL UNIQUE,
    base_url VARCHAR(255) NOT NULL,
    description VARCHAR(255),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Register initially supported incident categories
INSERT INTO incident_categories
    (category_code, category_name)
VALUES
    ('ACCESS_PERMISSION', 'Access Permission Issue'),
    ('APPLICATION_FAILURE', 'Application Failure'),
    ('DATABASE_CONNECTIVITY', 'Database Connectivity');