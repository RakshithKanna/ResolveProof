from pathlib import Path
import secrets

import mysql.connector
from dotenv import dotenv_values


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"

FAULT_MODES = (
    "healthy",
    "broken",
    "insecure"
)


def get_connection():

    config = dotenv_values(ENV_PATH)

    mode = config.get("COMPANY_DB_FAULT_MODE") or "healthy"

    if mode not in FAULT_MODES:
        raise RuntimeError("Invalid database fault mode")

    username = config["COMPANY_DB_USER"]
    password = config.get("COMPANY_DB_PASSWORD")

    if mode == "broken":
        username = "company_lab_fault_missing"
        password = secrets.token_hex(32)

    elif mode == "insecure":
        username = "company_lab_demo"
        password = config.get("COMPANY_DB_DEMO_PASSWORD")

    if not password:
        raise RuntimeError("Company database password is missing")

    return mysql.connector.connect(
        host=config["DB_HOST"],
        port=int(config["DB_PORT"]),
        user=username,
        password=password,
        database=config["COMPANY_DB_NAME"],
        connection_timeout=5
    )