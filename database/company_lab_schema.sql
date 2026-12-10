USE company_lab_db;

-- 1. Available employee roles
CREATE TABLE lab_roles (
    role_id INT AUTO_INCREMENT PRIMARY KEY,
    role_name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255)
);

-- 2. Available application permissions
CREATE TABLE lab_permissions (
    permission_id INT AUTO_INCREMENT PRIMARY KEY,
    permission_code VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255)
);

-- 3. Employee accounts
CREATE TABLE lab_users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role_id INT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT fk_lab_user_role
        FOREIGN KEY (role_id)
        REFERENCES lab_roles(role_id)
);

-- 4. Role-permission mapping
CREATE TABLE lab_role_permissions (
    role_id INT NOT NULL,
    permission_id INT NOT NULL,

    PRIMARY KEY (role_id, permission_id),

    CONSTRAINT fk_mapping_role
        FOREIGN KEY (role_id)
        REFERENCES lab_roles(role_id),

    CONSTRAINT fk_mapping_permission
        FOREIGN KEY (permission_id)
        REFERENCES lab_permissions(permission_id)
);

-- 5. Protected application resources
CREATE TABLE lab_resources (
    resource_id INT AUTO_INCREMENT PRIMARY KEY,
    resource_key VARCHAR(100) NOT NULL UNIQUE,
    resource_name VARCHAR(100) NOT NULL,
    resource_content TEXT NOT NULL,
    required_permission_id INT NOT NULL,

    CONSTRAINT fk_resource_permission
        FOREIGN KEY (required_permission_id)
        REFERENCES lab_permissions(permission_id)
);