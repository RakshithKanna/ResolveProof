# ResolveProof

**Smart IT Helpdesk Ticket Management System with Automated Resolution Verification**

ResolveProof is a local, rule-based helpdesk prototype that evaluates functional recovery and security requirements before accepting a recorded repair. Its core is a reusable, versioned resolution contract and evidence-based verification engine.

## Problem and approach

A repair can restore functionality while accidentally introducing excessive access. An engineer's statement that an issue is fixed is not independent evidence of recovery. ResolveProof collects diagnostic evidence, binds approved recovery requirements, executes checks against a target application and records expected versus observed results before changing a ticket to `VERIFIED_RESOLVED`.

## Features

- Employee, engineer and administrator workspaces with JWT authentication and role/object-level authorization.
- Incident reporting, rule-based classification, workload-based initial assignment and provisional contract selection.
- Authorized diagnostic API calls with persistent evidence history.
- Engineer investigation, predefined approved recovery profiles, immutable contract versions and corrective action history.
- Nine supported functional and security check functions; passed, failed and inconclusive outcomes.
- Verification attempts, per-check evidence, notifications and append-only application audit history.
- Local Company Lab application with reproducible access, application-content and database configuration faults.

## Architecture

```mermaid
flowchart LR
    B[Browser: HTML CSS JS] <-->|HTTP JSON JWT| H[ResolveProof FastAPI :8000]
    H <--> D[(resolveproof_db)]
    H --> E[Diagnostic and verification engines]
    E <-->|Authorized HTTP APIs| C[Company Lab FastAPI :8001]
    C <--> L[(company_lab_db)]
    F[Local fault simulators] --> C
```

See [architecture](docs/diagrams/architecture.md) and [ER diagram](docs/diagrams/er_diagram.md).

## Workflow

Report incident → classify and assign → collect diagnostics → confirm investigation and approved contract parameters → engineer repairs the target → record corrective action → run verification → persist evidence and update status.

| Verification outcome | Ticket status | Next action |
|---|---|---|
| PASSED | VERIFIED_RESOLVED | All mandatory checks passed |
| FAILED | VERIFICATION_FAILED | Record another corrective action |
| INCONCLUSIVE | EVIDENCE_REQUIRED | Obtain evidence and retry |

## Technology stack

Python, FastAPI, Uvicorn, MySQL, mysql-connector-python, HTTPX, Pydantic, Argon2id, PyJWT, python-dotenv, Pytest, HTML, CSS and JavaScript. No AI/ML or paid cloud services are required.

## Local setup

Prerequisites: Python, MySQL Server, Git and a terminal. The project was developed on Windows. Run from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Before launching a fresh clone, initialize both local MySQL databases, tables, seed records and restricted database users using the repository's database setup scripts and original installation instructions. Configure the local `.env` with database credentials, distinct JWT secrets, diagnostic API key and authorized fictional Company Lab test-account passwords. Never commit these values. The existing installation's `.env` and database setup may be reused; this release does not reset them.

In separate activated terminals:

```powershell
python -m uvicorn helpdesk.main:app --host 127.0.0.1 --port 8000
```

```powershell
python -m uvicorn company_lab.main:app --host 127.0.0.1 --port 8001
```

- ResolveProof UI: http://127.0.0.1:8000/app
- ResolveProof API docs: http://127.0.0.1:8000/docs
- Company Lab API docs: http://127.0.0.1:8001/docs

Use the seeded local ResolveProof accounts (`priya`, `arun`, `meera`, `vikram`, `helpdesk_admin`) and their locally configured passwords. Company Lab accounts are separate identities.

## Tests and demonstration

```powershell
python -m pytest tests/ -q
```

With both servers running and the original demo configuration, execute:

```powershell
python scripts/release_smoke.py
```

This opt-in live test creates permanent demonstration tickets and temporarily changes the fictional lab roles, resource content and database connection configuration. It attempts to restore the healthy state in a finally block. Do not run it against a real system. The expected eight attempts include correct repairs, incorrect repairs, excessive privileges and insufficient evidence. Review the actual run output before claiming a successful release.

## Screenshots

### Employee Dashboard

Employees can report incidents, track their ticket statuses and receive notifications.

![Employee dashboard](docs/screenshots/employee_dashboard.png)

### Insecure Repair Rejected

An insecure repair that restores salary access by assigning excessive privileges is rejected by the verification engine.

![Insecure repair rejected](docs/screenshots/insecure_repair_rejected.png)

### Verified Resolution

A ticket is marked as verified resolved only after all mandatory functional and security checks pass.

![Verified resolution](docs/screenshots/verified_resolution.png)

## Scope and limitations

This is a local educational prototype, not a production-ready enterprise helpdesk. Classification uses configured keywords, not semantic understanding. Recovery profiles, test identities, target resources and allowed endpoints are predefined. Root-cause confirmation is performed by an engineer; repairs occur outside ResolveProof. The engine verifies only the checks declared in the supported contracts, and database security checks cover exposed direct schema privileges, not all privilege inheritance. Verification is synchronous and uses a ticket-level database lock. Application audit history is append-only under restricted application grants, not cryptographically tamper-proof. The UI uses in-memory JWTs and signing out does not revoke previously issued tokens. Deployment, comprehensive manual escalation/reclassification, and a general-purpose policy management interface are outside this implemented scope.

