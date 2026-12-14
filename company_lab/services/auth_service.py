from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from dotenv import dotenv_values

from company_lab.database import get_connection
from company_lab.security import hash_password, verify_password


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"

ALGORITHM = "HS256"
ISSUER = "company-lab"
AUDIENCE = "company-lab-api"
TOKEN_MINUTES = 30

DUMMY_HASH = hash_password("DummyAccountPassword")


def get_secret():
    secret = dotenv_values(ENV_PATH).get(
        "COMPANY_JWT_SECRET"
    )

    if not secret or len(secret) < 32:
        raise RuntimeError("Invalid Company Lab JWT secret")

    return secret


def authenticate_user(username, password):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT user_id, password_hash, is_active
            FROM lab_users
            WHERE username = %s
            """,
            (username,)
        )

        user = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    stored_hash = user["password_hash"] if user else DUMMY_HASH
    valid_password = verify_password(password, stored_hash)

    if not user or not valid_password or not user["is_active"]:
        return None

    return user["user_id"]


def create_access_token(
    user_id,
    lifetime=timedelta(minutes=TOKEN_MINUTES)
):
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + lifetime
    }

    return jwt.encode(
        payload,
        get_secret(),
        algorithm=ALGORITHM
    )


def decode_access_token(token):
    try:
        payload = jwt.decode(
            token,
            get_secret(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={
                "require": ["sub", "iss", "aud", "iat", "exp"]
            }
        )

        user_id = int(payload["sub"])

        return user_id if user_id > 0 else None

    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None


def get_active_user(user_id):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                u.user_id,
                u.full_name,
                u.username,
                r.role_name AS role
            FROM lab_users u
            JOIN lab_roles r
                ON u.role_id = r.role_id
            WHERE u.user_id = %s
                AND u.is_active = TRUE
            """,
            (user_id,)
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()