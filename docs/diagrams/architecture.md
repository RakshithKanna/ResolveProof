# ResolveProof architecture

```mermaid
flowchart TB
    U[Employee / Engineer / Administrator] --> UI[ResolveProof browser UI]
    UI <-->|HTTP JSON / JWT| API[ResolveProof FastAPI :8000]
    API --> AUTH[Authentication and role / ownership checks]
    API --> T[Ticket, investigation and corrective action repositories]
    T --> C[Classification rules and contract catalogue]
    API --> DG[Diagnostic engine]
    API --> V[Verification executor and decision engine]
    T <--> HDB[(resolveproof_db)]
    C <--> HDB
    API --> A[Notification and audit repository]
    A --> HDB
    DG -->|Authorized GET requests| LAB[Company Lab FastAPI :8001]
    V -->|Diagnostic key / test-account JWT| LAB
    V --> HDB
    LAB <--> LDB[(company_lab_db)]
    F[Controlled local fault scripts] --> LDB
    F --> CFG[Local database configuration]
    CFG --> LAB
```

ResolveProof uses authorized HTTP interfaces rather than directly querying the target database. The engineer performs corrective actions outside ResolveProof. The engine stores verification decisions and supporting evidence in its own database.
