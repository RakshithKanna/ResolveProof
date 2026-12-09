from pathlib import Path

import mysql.connector
from dotenv import dotenv_values


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def get_connection():
    config = dotenv_values(ENV_PATH)

    if not config.get("HELPDESK_DB_PASSWORD"):
        raise RuntimeError("Helpdesk database password is missing")

    return mysql.connector.connect(
        host=config["DB_HOST"],
        port=int(config["DB_PORT"]),
        user=config["HELPDESK_DB_USER"],
        password=config["HELPDESK_DB_PASSWORD"],
        database=config["HELPDESK_DB_NAME"],
        connection_timeout=5
    )