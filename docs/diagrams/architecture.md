# ResolveProof V1.1 architecture

```mermaid
flowchart LR
    U[Employee, engineer or admin] --> UI[Browser /app]
    UI -->|JSON and session JWT| H[Helpdesk FastAPI 8110]
    H --> R[Role and ticket authorization]
    R --> T[Ticket intake and keyword triage]
    T --> S[Resource catalogue and scope validation]
    R --> M[Admin mapping and diagnostic collection]
    R --> I[Investigation and corrective action]
    I --> G[Contract and incident coverage validation]
    G --> P[Approved policy and dynamic parameters]
    G --> V[Verification executor and evaluator]
    M -->|Protected snapshot| L[Company Lab FastAPI 8111]
    V -->|Diagnostics, login, identity and resource reads| L
    L --> C[(company_lab_db)]
    T --> D[(resolveproof_db)]
    M --> D
    I --> D
    V --> A[Attempt, results, ticket decision, audit and notifications]
    A --> D
    F[Private lab fault tools] --> C
    F --> E[Lab connection mode]
    E --> L
```

The two runtime accounts use separate schemas. The only application path between them is Company Lab HTTP. Both services bind to loopback. The review instances use separate MySQL data directories and credentials. V1.0 uses ports 8000, 8001 and 13310. V1.1 uses 8110, 8111 and 13311. The disposable suite runs on 13312 with in-process and simulated HTTP transports.

## Verification sequence

```mermaid
sequenceDiagram
    participant A as Administrator
    participant R as Reporter
    participant E as Assigned engineer
    participant H as Helpdesk
    participant D as Helpdesk DB
    participant L as Company Lab
    A->>H: Link employee and asset to target ID
    H->>L: Validate active username and numeric ID
    H->>D: Store unique mapping and audit event
    R->>H: Report application, resource, READ and symptoms
    H->>D: Save scope, classify, suggest contract and assign
    E->>H: Collect diagnostics and start investigation
    H->>L: Collect protected observations
    H->>D: Save evidence with scope revision
    E->>H: Confirm root cause, evidence, profile and version
    H->>D: Check reporter, mapping, category, scope and version
    H->>D: Freeze policy-derived parameters and binding
    E->>L: Perform authorized repair outside Helpdesk
    E->>H: Record repair and request verification
    H->>D: Lock ticket, check current mapping and rebuild expectations
    alt Missing or stale binding
      H-->>E: Reject request and leave ticket open
    else Applicable contract
      H->>L: Authenticate, confirm target, read exact resource and test controls
      L-->>H: Observations
      H->>D: Commit results, decision, notifications and audit together
      H-->>E: Passed, failed or inconclusive
    end
```

## Ticket lifecycle

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> ASSIGNED: eligible engineer
    ASSIGNED --> INVESTIGATING: start
    INVESTIGATING --> PENDING_VERIFICATION: bind and record repair
    PENDING_VERIFICATION --> VERIFIED_RESOLVED: mandatory evidence passes
    PENDING_VERIFICATION --> VERIFICATION_FAILED: check fails
    PENDING_VERIFICATION --> EVIDENCE_REQUIRED: inconclusive
    VERIFICATION_FAILED --> PENDING_VERIFICATION: new repair
    EVIDENCE_REQUIRED --> PENDING_VERIFICATION: new repair
    EVIDENCE_REQUIRED --> VERIFIED_RESOLVED: retry passes
    EVIDENCE_REQUIRED --> VERIFICATION_FAILED: retry fails
```

Rejected requests do not create a successful attempt. The two manual states in the original SQL enum have no implemented manual closure process. See the [logical ER diagram](er_diagram.md).
