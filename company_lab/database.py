from pathlib import Path

import mysql.connector
from dotenv import dotenv_values


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def get_connection():
    config = dotenv_values(ENV_PATH)

    if not config.get("COMPANY_DB_PASSWORD"):
        raise RuntimeError("Company database password is missing")

    return mysql.connector.connect(
        host=config["DB_HOST"],
        port=int(config["DB_PORT"]),
        user=config["COMPANY_DB_USER"],
        password=config["COMPANY_DB_PASSWORD"],
        database=config["COMPANY_DB_NAME"],
        connection_timeout=5
    )