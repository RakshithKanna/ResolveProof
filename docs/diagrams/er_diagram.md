# ResolveProof V1.1 logical ER diagram

Selected columns and foreign keys from [base SQL](../../database) and [V1.1 migrations](../../database/migrations/v1_1). The DDL defines nullability, indexes, checks and lengths.

```mermaid
erDiagram
    USERS ||--o{ ENGINEER_SPECIALIZATIONS : specializes
    INCIDENT_CATEGORIES ||--o{ ENGINEER_SPECIALIZATIONS : includes
    INCIDENT_CATEGORIES ||--o{ CLASSIFICATION_RULES : defines
    INCIDENT_CATEGORIES ||--o{ RESOLUTION_CONTRACTS : categorizes
    ASSETS ||--o{ RESOLUTION_CONTRACTS : applies_to
    USERS ||--o{ RESOLUTION_CONTRACTS : approves
    USERS ||--o{ EMPLOYEE_IDENTITY_MAPPINGS : employee
    USERS ||--o{ EMPLOYEE_IDENTITY_MAPPINGS : creates
    USERS o|--o{ EMPLOYEE_IDENTITY_MAPPINGS : retires
    ASSETS ||--o{ EMPLOYEE_IDENTITY_MAPPINGS : scopes
    USERS ||--o{ TICKETS : reports
    USERS o|--o{ TICKETS : assigned_engineer
    ASSETS o|--o{ TICKETS : affects
    INCIDENT_CATEGORIES o|--o{ TICKETS : suggested_category
    INCIDENT_CATEGORIES o|--o{ TICKETS : confirmed_category
    RESOLUTION_CONTRACTS o|--o{ TICKETS : provisional_version
    RESOLUTION_CONTRACTS o|--o{ TICKETS : confirmed_version
    TICKETS ||--o{ CORRECTIVE_ACTIONS : records
    USERS ||--o{ CORRECTIVE_ACTIONS : performs
    TICKETS ||--o{ DIAGNOSTIC_RESULTS : collects
    RESOLUTION_CONTRACTS o|--o{ DIAGNOSTIC_RESULTS : references
    TICKETS ||--o{ VERIFICATION_ATTEMPTS : undergoes
    RESOLUTION_CONTRACTS ||--o{ VERIFICATION_ATTEMPTS : uses
    CORRECTIVE_ACTIONS ||--o{ VERIFICATION_ATTEMPTS : evaluates
    USERS ||--o{ VERIFICATION_ATTEMPTS : initiates
    VERIFICATION_ATTEMPTS ||--o{ VERIFICATION_RESULTS : contains
    USERS ||--o{ NOTIFICATIONS : receives
    TICKETS ||--o{ NOTIFICATIONS : generates
    TICKETS o|--o{ AUDIT_LOGS : records
    USERS o|--o{ AUDIT_LOGS : acts
    USERS {
        int user_id PK
        string username UK
        string password_hash
        string role
    }
    ENGINEER_SPECIALIZATIONS {
        int engineer_id PK,FK
        int category_id PK,FK
    }
    INCIDENT_CATEGORIES {
        int category_id PK
        string category_code UK
    }
    CLASSIFICATION_RULES {
        int rule_id PK
        int category_id FK
        string keyword
        int priority
    }
    ASSETS {
        int asset_id PK
        string asset_name UK
        string base_url
    }
    RESOLUTION_CONTRACTS {
        int contract_version_id PK
        string contract_code
        int version_number
        int category_id FK
        int asset_id FK
        int approved_by FK
        json contract_definition
    }
    EMPLOYEE_IDENTITY_MAPPINGS {
        bigint mapping_id PK
        int employee_id FK
        int asset_id FK
        string target_origin
        int target_user_id
        string target_username
        int created_by FK
        datetime created_at
        int deactivated_by FK
        datetime deactivated_at
        tinyint active_slot
    }
    TICKETS {
        int ticket_id PK
        int reported_by FK
        int assigned_engineer_id FK
        int asset_id FK
        int suggested_category_id FK
        int confirmed_category_id FK
        int provisional_contract_version_id FK
        int confirmed_contract_version_id FK
        string affected_resource_key
        string affected_operation
        json incident_scope
        int scope_revision
        json ticket_parameters
        string status
    }
    CORRECTIVE_ACTIONS {
        int action_id PK
        int ticket_id FK
        int engineer_id FK
        string action_description
    }
    DIAGNOSTIC_RESULTS {
        int diagnostic_id PK
        int ticket_id FK
        int contract_version_id FK
        json parameters_snapshot
        json observed_result
        string status
    }
    VERIFICATION_ATTEMPTS {
        int attempt_id PK
        int ticket_id FK
        int contract_version_id FK
        int action_id FK
        int initiated_by FK
        int attempt_number
        json parameters_snapshot
        string outcome
    }
    VERIFICATION_RESULTS {
        int result_id PK
        int attempt_id FK
        string test_key
        json expected_result
        json actual_result
        string status
    }
    NOTIFICATIONS {
        int notification_id PK
        int recipient_id FK
        int ticket_id FK
        boolean is_read
    }
    AUDIT_LOGS {
        bigint audit_id PK
        int ticket_id FK
        int actor_id FK
        string actor_type
        json event_details
    }
```

## Company Lab — separate logical schema

```mermaid
erDiagram
    LAB_ROLES ||--o{ LAB_USERS : assigned_to
    LAB_ROLES ||--o{ LAB_ROLE_PERMISSIONS : grants
    LAB_PERMISSIONS ||--o{ LAB_ROLE_PERMISSIONS : maps
    LAB_RESOURCES }o--|| LAB_PERMISSIONS : requires
```

Company Lab enforces the required permission through a local foreign key. A mapping references a target user by origin and external ID over HTTP. The mapping ID, target, policy version and scope are also saved in the ticket and attempt JSON snapshots. These snapshots preserve the original decision context after retirement. They add no foreign keys across schemas.
