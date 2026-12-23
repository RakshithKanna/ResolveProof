"""Read-only comparison of the two private review installations."""
from pathlib import Path
from subprocess import check_output
import io
import zipfile

from dotenv import dotenv_values
import mysql.connector

root = Path(__file__).resolve().parents[1]
configs = []
servers = set()
for name, port, web in (("v10", 13310, 8000), ("v11", 13311, 8110)):
    src = root / ".review" / name / "src"
    cfg = dotenv_values(src / ".env")
    configs.append(cfg)
    assert cfg["DB_HOST"] == "127.0.0.1" and int(cfg["DB_PORT"]) == port
    assert int(cfg["HELPDESK_PORT"]) == web and int(cfg["COMPANY_PORT"]) == web + 1
    for service in ("HELPDESK", "COMPANY"):
        with mysql.connector.connect(host="127.0.0.1", port=port,
                user=cfg[service+"_DB_USER"], password=cfg[service+"_DB_PASSWORD"],
                database=cfg[service+"_DB_NAME"]) as db, db.cursor() as q:
            q.execute("SELECT @@server_uuid, @@datadir")
            uuid, folder = q.fetchone()
            servers.add(uuid)
            assert Path(folder).resolve() == src.parent / "mysql"
            if service == "HELPDESK":
                q.execute("SELECT base_url FROM assets")
                assert {url for url, in q} == {f"http://127.0.0.1:{web+1}"}
                q.execute("SHOW TABLES LIKE 'employee_identity_mappings'")
                assert bool(q.fetchall()) == (name == "v11")
                q.execute("SHOW COLUMNS FROM tickets LIKE 'scope_revision'")
                assert bool(q.fetchall()) == (name == "v11")
    if name == "v10":
        archive = check_output(["git", "archive", "--format=zip", "v1.0.0"], cwd=root)
        with zipfile.ZipFile(io.BytesIO(archive)) as files:
            for file in files.namelist():
                if not file.endswith("/"):
                    assert (src / file).read_bytes() == files.read(file), file
    print(name, "verified", port, web, web+1)
assert len(servers) == 2
for key in configs[0]:
    if key.endswith(("PASSWORD", "SECRET", "_KEY")):
        assert configs[0][key] and configs[0][key] != configs[1][key]
print("Distinct servers, data directories, credentials, signing secrets and endpoints verified")
