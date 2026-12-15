from datetime import datetime, timedelta, timezone
from pathlib import Path
from string import hexdigits

import jwt
from dotenv import dotenv_values

from helpdesk.core.security import (
    hash_password,
    verify_password
)

from helpdesk.repositories.user_repository import (
    find_login_user,
    get_active_user
)


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"

ALGORITHM = "HS256"
ISSUER = "resolveproof"
AUDIENCE = "resolveproof-api"
TOKEN_MINUTES = 30

DUMMY_HASH = hash_password("DummyAccountPassword")


def get_secret():
    config = dotenv_values(ENV_PATH)

    secret = config.get("HELPDESK_JWT_SECRET")

    if (
        not secret
        or len(secret) != 64
        or any(char not in hexdigits for char in secret)
    ):
        raise RuntimeError("Invalid Helpdesk JWT secret")

    if secret == config.get("COMPANY_JWT_SECRET"):
        raise RuntimeError(
            "Helpdesk and Company Lab JWT secrets must differ"
        )

    return secret


def authenticate_user(username: str, password: str):

    user = find_login_user(username)

    stored_hash = (
        user["password_hash"] if user else DUMMY_HASH
    )

    valid_password = verify_password(
        password,
        stored_hash
    )

    if not user or not valid_password or not user["is_active"]:
        return None

    return user["user_id"]


def create_access_token(
    user_id: int,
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


def decode_access_token(token: str):

    try:
        payload = jwt.decode(
            token,
            get_secret(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={
                "require": [
                    "sub", "iss", "aud", "iat", "exp"
                ]
            }
        )

        user_id = int(payload["sub"])

        if not 1 <= user_id <= 2147483647:
            return None

        return user_id

    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None