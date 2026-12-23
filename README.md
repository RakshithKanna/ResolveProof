# ResolveProof

**V1.1 development build on `dev`.** The approved [V1.0 release source](https://github.com/RakshithKanna/ResolveProof/tree/v1.0.0) remains separate. V1.1 awaits personal acceptance.

ResolveProof is a local helpdesk that verifies repairs against a fictional application, Company Lab. An employee reports a specific read, an assigned engineer records evidence and a repair, and the server checks the same resource using the mapped account. For example, a successful salary read cannot close a failed employee-records read. A failed control also blocks closure.

[Review PDF](docs/ResolveProof-V1.1-review.pdf) · [Technical report and demonstration](docs/V1.1-report.md) · [Architecture and workflow](docs/diagrams/architecture.md) · [ER diagram](docs/diagrams/er_diagram.md) · [443 case results](docs/evidence/results.md) · [Browser evidence](docs/evidence/browser.txt)

![V1.1 ticket intake in Edge](docs/evidence/intake.png)

## Independent review environments

Use Windows PowerShell in the repository root on `dev`. The review helper requires Git, Python 3.13, and the MySQL 8.0 binaries including `mysqld`, `mysql` and `mysqldump`. Tested on MySQL 8.0.42. The default binary directory is `C:\Program Files\MySQL\MySQL Server 8.0\bin`. Set `$env:MYSQL_BIN` to a different installation directory if needed. Keep all ports below free. No paid service or AI model is involved.

| Environment | Helpdesk | Company Lab | MySQL | Local files |
| --- | --- | --- | --- | --- |
| Tag export | [8000/app](http://127.0.0.1:8000/app) | [8001/docs](http://127.0.0.1:8001/docs) | 13310 | `.review\v10` |
| V1.1 development snapshot | [8110/app](http://127.0.0.1:8110/app) | [8111/docs](http://127.0.0.1:8111/docs) | 13311 | `.review\v11` |
| Disposable regression | In-process | Test transports | 13312 | `.review\test` |

### One-time setup on a new checkout

Skip these commands for instances that already have a `ready` file. Initialization creates databases and starts each private MySQL process. It refuses to replace an existing directory. It leaves the installed server, repository `.env` and original release alone.

```powershell
git branch --show-current
git rev-parse --verify refs/tags/v1.0.0
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\review.py v10 init
.\.venv\Scripts\python.exe scripts\review.py v11 init
```

### Launch an existing environment

Use a separate PowerShell terminal for each version you want to run. Skip `start` immediately after `init` or whenever that private server is already running. The copies in this workspace are initialized. The following commands assume they have been stopped.

**V1.0** uses the unmodified tag export. Its original application pins the lab to port 8001.

```powershell
.\.venv\Scripts\python.exe scripts\review.py v10 start
.\.venv\Scripts\python.exe scripts\review.py v10 serve
```

**V1.1** uses a copy of the development sources. With the web processes stopped, `sync` refreshes source files without resetting database records or replacing the generated environment. It does not apply subsequent schema migrations.

```powershell
.\.venv\Scripts\python.exe scripts\review.py v11 start
.\.venv\Scripts\python.exe scripts\review.py v11 sync
.\.venv\Scripts\python.exe scripts\review.py v11 serve
```

Use `priya` or `arun` for employees, `meera` or `vikram` for engineers, and `helpdesk_admin` for administration. Read `REVIEW_PASSWORD` privately in the relevant `.review\<instance>\src\.env`. Each sandbox has one locally generated Helpdesk demo password shared by its five fictional roles. Company Lab credentials are separate. Never publish these files, backups or server directories. In a fresh V1.1 demo, first link the two employees as described in the [walkthrough](docs/V1.1-report.md#demonstration-walkthrough).

When both versions are running, check separation from a third terminal. Omit `--live` when only the two MySQL instances are running.

```powershell
.\.venv\Scripts\python.exe scripts\check_isolation.py --live
```

Stop each `serve` terminal with Ctrl+C. Stop the corresponding private MySQL instances separately.

```powershell
.\.venv\Scripts\python.exe scripts\review.py v10 stop
.\.venv\Scripts\python.exe scripts\review.py v11 stop
```

## Testing and demonstrations

Some tests change the target application. Use the isolated test copy. On its first run use `init` in place of `start`. The helper copies the development sources and invokes pytest inside that copy. It verifies the configured loopback database port first. The test configuration models the original port 8001 with test transports and in-process clients.

```powershell
.\.venv\Scripts\python.exe scripts\review.py test start
.\.venv\Scripts\python.exe scripts\review.py test test --tb=short --junitxml=../../regression.xml
.\.venv\Scripts\python.exe scripts\review.py test stop
```

For real browser and HTTP tests, run only the isolated V1.1 demo. Use installed Microsoft Edge and the optional Playwright test driver. The browser run creates or verifies the two mappings. The smoke run needs Priya's active mapping. Enter `RUN` at the prompt. Both runs change fictional lab state and retain demo tickets, attempts and audit history. Let one finish before starting the other.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.66.0
.\.venv\Scripts\python.exe scripts\browser_review.py
.\.venv\Scripts\python.exe .review\v11\src\scripts\release_smoke.py
```

Use the [recorded outcomes](docs/evidence/smoke.txt) to compare results. The [case inventory](docs/evidence/regression.xml) includes all unit and integration test names and times. [Browser login](docs/evidence/login.png), [failed read](docs/evidence/FAILED.png), [successful read](docs/evidence/PASSED.png) and [mobile queue](docs/evidence/mobile.png) use fictional data.

## Installed databases

Keep the private review copies separate from an installed environment. For an existing V1.0 schema, follow the [scope migration](database/migrations/v1_1/README.md) and [mapping migration and grants](database/migrations/v1_1/002_identity_mappings.md) in order. Verify the selected database, schedule a write pause and validate a full backup by restoring it separately first. Never rerun the base scripts or full permissions reset on an installed system. The review helper only provisions new instances. The installed database in this workspace already contained both migrations at inspection.

## Boundaries

The application uses FastAPI, MySQL, HTTPX, Argon2id, JWTs, Pydantic, HTML, CSS and JavaScript. The supported operation is a single Company Lab resource `READ`. The server evaluates fixed approved fictional policies. Unknown, unsupported or legacy reports remain visible and cannot pass automated verification. There is no production connector, automatic repair, manual closure endpoint or guarantee about untested operations. See the [coverage matrix and limitations](docs/V1.1-report.md#coverage-and-limitations).
