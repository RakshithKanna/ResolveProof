"""Provision private Windows demo instances without reading the installed .env."""
import argparse
import io
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess as sp
import sys
import time
import zipfile

from argon2 import PasswordHasher
from dotenv import dotenv_values
import mysql.connector

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(os.getenv("MYSQL_BIN", r"C:\Program Files\MySQL\MySQL Server 8.0\bin"))
PORTS = {"v10": (13310, 8000), "v11": (13311, 8110), "test": (13312, 8210)}
parser = argparse.ArgumentParser()
parser.add_argument("instance", choices=PORTS)
parser.add_argument("action", choices=["init", "start", "stop", "sync", "serve", "test"])
args, extra = parser.parse_known_args()
port, web = PORTS[args.instance]
home = ROOT / ".review" / args.instance
src = home / "src"
data = home / "mysql"
legacy = args.instance == "v10"
origin = 8001 if args.instance == "test" else web + 1


def copy_source():
    if legacy:
        archive = sp.check_output(["git", "archive", "--format=zip", "v1.0.0"], cwd=ROOT)
        with zipfile.ZipFile(io.BytesIO(archive)) as files:
            files.extractall(src)
    else:
        for folder in ("company_lab", "helpdesk", "database", "tests", "scripts"):
            shutil.copytree(ROOT / folder, src / folder, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.csv", ".env*", "*.log"))


def admin():
    return mysql.connector.connect(host="127.0.0.1", port=port, user="root",
                                   password=(home / "admin").read_text(), autocommit=True)


def start(first=False):
    command = [BIN / "mysqld.exe", "--no-defaults", f"--datadir={data}",
               "--bind-address=127.0.0.1", "--mysqlx=OFF", f"--port={port}", "--console"]
    with (home / "server.log").open("ab") as log:
        if first:
            sp.run(command + ["--initialize-insecure"], check=True, stdout=log, stderr=log)
            command.append(f"--init-file={home / 'bootstrap.sql'}")
        process = sp.Popen(command, stdout=log, stderr=log, creationflags=sp.CREATE_NO_WINDOW)
    for _ in range(100):
        time.sleep(.2)
        if process.poll() is not None:
            break
        try:
            with admin() as db, db.cursor() as q:
                q.execute("SELECT @@datadir")
                if Path(q.fetchone()[0]).resolve() != data.resolve():
                    raise RuntimeError("Wrong instance")
                return
        except mysql.connector.Error:
            continue
    raise RuntimeError(f"Check {home / 'server.log'}")


def backup(q):
    options = [f"--defaults-file={home / 'client.ini'}", "--protocol=tcp", f"--port={port}"]
    with (home / "before.sql").open("xb") as dump:
        sp.run([BIN / "mysqldump.exe", *options, "--single-transaction", "--skip-add-drop-table",
                "resolveproof_db"], stdout=dump, check=True)
    q.execute("CREATE DATABASE restore_check")
    with (home / "before.sql").open("rb") as dump:
        sp.run([BIN / "mysql.exe", *options, "restore_check"], stdin=dump, check=True)
    q.execute("SHOW TABLES FROM resolveproof_db")
    for (table,) in q.fetchall():
        q.execute(f"CHECKSUM TABLE resolveproof_db.{table}, restore_check.{table}")
        a, b = q.fetchall()
        if a[1] is None or a[1] != b[1]:
            raise RuntimeError("Restore mismatch " + table)
    print("Verified Helpdesk restore before migrations")


def seed(q, config):
    from helpdesk.core.contract_catalog import REQUIRED_CHECKS, build_definition

    def script(name):
        sql = (src / "database" / (name + ".sql")).read_text(encoding="utf-8-sig")
        for statement in sql.split(";"):
            if statement.strip():
                q.execute(statement)

    for schema in ("resolveproof_db", "company_lab_db"):
        q.execute(f"CREATE DATABASE {schema}")
    for account, key in [("resolveproof_app", "HELPDESK_DB_PASSWORD"),
                         ("company_lab_app", "COMPANY_DB_PASSWORD"),
                         ("company_lab_demo", "COMPANY_DB_DEMO_PASSWORD")]:
        q.execute("CREATE USER %s@'127.0.0.1' IDENTIFIED BY %s", (account, config[key]))
    for name in ("foundation", "contracts", "tickets", "verification", "audit", "permissions"):
        script("resolveproof_" + name)
    hasher = PasswordHasher()
    for user, role in zip(("arun", "priya", "meera", "vikram", "helpdesk_admin"),
                          ("employee", "employee", "engineer", "engineer", "admin")):
        q.execute("INSERT INTO users(full_name,username,password_hash,role) VALUES (%s,%s,%s,%s)",
                  (user.title(), user, hasher.hash(config["REVIEW_PASSWORD"]), role))
    q.execute("INSERT INTO engineer_specializations VALUES (3,1),(3,2),(4,2),(4,3)")
    q.execute("INSERT INTO assets(asset_name,base_url) VALUES ('Company Lab',%s)",
              (f"http://127.0.0.1:{origin}",))
    for index, code in enumerate(("ACCESS", "APPLICATION", "DATABASE", "ACCESS")):
        category = list(REQUIRED_CHECKS)[index % 3]
        checks = REQUIRED_CHECKS[category] + (["anonymous_resource_denied"] if index == 3 else [])
        q.execute("""INSERT INTO resolution_contracts
            (contract_code,version_number,contract_name,category_id,asset_id,contract_definition,approved_by)
            VALUES (%s,%s,%s,%s,1,%s,5)""", (code + "_RECOVERY", 1 + index // 3,
            code.title() + " recovery", index % 3 + 1, json.dumps(build_definition(category, checks))))
    script("company_lab_schema")
    for account, grant in (("app", ""), ("demo", ",CREATE")):
        q.execute(f"GRANT SELECT,INSERT,UPDATE,DELETE{grant} ON `company\\_lab\\_db`.* TO 'company_lab_{account}'@'127.0.0.1'")
    q.execute("INSERT INTO lab_roles(role_name) VALUES ('Employee'),('HR'),('Admin')")
    q.execute("""INSERT INTO lab_permissions(permission_code)
                 VALUES ('notices.read'),('employees.read'),('salary.read'),('settings.read')""")
    q.execute("INSERT INTO lab_role_permissions VALUES (1,1),(2,1),(2,2),(2,3),(3,1),(3,2),(3,3),(3,4)")
    for i, user in enumerate(("arun", "priya", "karthik"), 1):
        q.execute("INSERT INTO lab_users(full_name,username,password_hash,role_id) VALUES (%s,%s,%s,%s)",
                  (user.title(), user, hasher.hash(config.get(f"COMPANY_TEST_{user.upper()}_PASSWORD",
                                                           secrets.token_hex(32))), i))
    q.execute("""INSERT INTO lab_resources(resource_key,resource_name,resource_content,required_permission_id)
        VALUES ('company_notices','Company Notices','Welcome to the company portal.',1),
        ('employee_records','Employee Records','Sample employee records.',2),
        ('salary_records','Salary Records','Sample salary information.',3),
        ('system_settings','System Settings','Sample internal system configuration.',4)""")
    if not legacy:
        backup(q)
        q.execute("USE resolveproof_db")
        for migration in ("001_incident_scope", "002_employee_identity_mappings", "002_mapping_grants"):
            script("migrations/v1_1/" + migration)


def initialize():
    home.mkdir(parents=True)
    copy_source()
    secret = secrets.token_hex(32)
    (home / "admin").write_text(secret)
    (home / "bootstrap.sql").write_text(f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{secret}';\n")
    (home / "client.ini").write_text(f"[client]\nhost=127.0.0.1\nuser=root\npassword={secret}\n")
    config = dict(DB_HOST="127.0.0.1", DB_PORT=port, HELPDESK_DB_NAME="resolveproof_db",
                  COMPANY_DB_NAME="company_lab_db", HELPDESK_DB_USER="resolveproof_app",
                  COMPANY_DB_USER="company_lab_app", COMPANY_DB_FAULT_MODE="healthy",
                  HELPDESK_PORT=web, COMPANY_PORT=origin)
    for key in ("HELPDESK_DB_PASSWORD", "COMPANY_DB_PASSWORD", "COMPANY_DB_DEMO_PASSWORD",
                "HELPDESK_JWT_SECRET", "COMPANY_JWT_SECRET", "COMPANY_DIAGNOSTIC_API_KEY",
                "COMPANY_TEST_PRIYA_PASSWORD", "COMPANY_TEST_ARUN_PASSWORD", "REVIEW_PASSWORD"):
        config[key] = secrets.token_hex(32)
    (src / ".env").write_text("".join(f"{k}={v}\n" for k, v in config.items()))
    sys.path.insert(0, str(src))
    start(True)
    with admin() as db, db.cursor() as q:
        seed(q, config)
    (home / "ready").touch()


if args.action == "init":
    initialize()
elif args.action == "stop":
    with admin() as db, db.cursor() as q:
        q.execute("SHUTDOWN")
elif not (home / "ready").exists():
    parser.error("Initialize this instance first")
elif args.action == "start":
    start()
elif args.action == "sync" and not legacy:
    copy_source()
elif args.action == "test" and args.instance == "test":
    copy_source()
    cfg = dotenv_values(src / ".env")
    if cfg["DB_HOST"] != "127.0.0.1" or cfg["DB_PORT"] != str(port):
        parser.error("Unsafe test configuration")
    sys.exit(sp.call([sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider",
                      "tests", "-q", "--basetemp", str(home / secrets.token_hex(8)), *extra], cwd=src))
elif args.action == "serve" and args.instance != "test":
    lab = sp.Popen([sys.executable, "-B", "-m", "uvicorn", "company_lab.main:app",
                    "--host", "127.0.0.1", "--port", str(origin)], cwd=src)
    try:
        time.sleep(2)
        if lab.poll() is not None:
            raise RuntimeError("Lab failed to start")
        sp.run([sys.executable, "-B", "-m", "uvicorn", "helpdesk.main:app",
                "--host", "127.0.0.1", "--port", str(web)], cwd=src, check=True)
    finally:
        if lab.poll() is None:
            lab.terminate()
else:
    parser.error("Unsupported action for this instance")
