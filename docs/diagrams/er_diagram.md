# ResolveProof — logical ER diagram

The following diagram documents the known schema relationships from the project implementation. Verify against the actual MySQL DDL before treating it as a complete physical schema (column lengths, nullable foreign keys, indexes and constraints are not fully represented).

```mermaid
erDiagram
    USERS ||--o{ ENGINEER_SPECIALIZATIONS : specializes
    INCIDENT_CATEGORIES ||--o{ ENGINEER_SPECIALIZATIONS : includes
    INCIDENT_CATEGORIES ||--o{ CLASSIFICATION_RULES : defines
    INCIDENT_CATEGORIES ||--o{ RESOLUTION_CONTRACTS : categorizes
    ASSETS ||--o{ RESOLUTION_CONTRACTS : applies_to
    USERS ||--o{ RESOLUTION_CONTRACTS : approves
    USERS ||--o{ TICKETS : reports
    USERS o|--o{ TICKETS : assigned_engineer
    ASSETS ||--o{ TICKETS : affects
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
    TICKETS {
        int ticket_id PK
        int reported_by FK
        int assigned_engineer_id FK
        int asset_id FK
        int suggested_category_id FK
        int confirmed_category_id FK
        int provisional_contract_version_id FK
        int confirmed_contract_version_id FK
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
    LAB_RESOURCES }o--|| LAB_PERMISSIONS : requires_logically
```

The resource-to-permission association is shown conceptually; verify the physical FK constraint against the actual Company Lab DDL. The two databases have no cross-database foreign keys in the intended architecture; integration occurs through HTTP APIs.
