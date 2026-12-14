import hmac

import mysql.connector

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Response
)

from fastapi.security import APIKeyHeader

from company_lab.services.diagnostic_service import (
    get_diagnostic_key,
    get_user_access_snapshot,
    check_database
)


router = APIRouter(
    prefix="/diagnostics",
    tags=["Authorized Diagnostics"]
)


api_key_header = APIKeyHeader(
    name="X-Diagnostic-Key",
    auto_error=False
)


def require_diagnostic_key(
    supplied_key: str = Depends(api_key_header)
):
    if supplied_key is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing diagnostic API key",
            headers={"WWW-Authenticate": "APIKey"}
        )

    try:
        expected_key = get_diagnostic_key()

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="Diagnostic service unavailable"
        )

    if not hmac.compare_digest(
        supplied_key.encode("utf-8"),
        expected_key.encode("utf-8")
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing diagnostic API key",
            headers={"WWW-Authenticate": "APIKey"}
        )


@router.get(
    "/health",
    dependencies=[Depends(require_diagnostic_key)]
)
def diagnostic_health():
    return {
        "service": "company_lab_diagnostics",
        "status": "available"
    }


@router.get(
    "/users/{user_id}/access",
    dependencies=[Depends(require_diagnostic_key)]
)
def user_access(
    response: Response,
    user_id: int = Path(gt=0)
):
    try:
        result = get_user_access_snapshot(user_id)

    except mysql.connector.Error:
        raise HTTPException(
            status_code=503,
            detail="Diagnostic database unavailable"
        )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/database",
    dependencies=[Depends(require_diagnostic_key)]
)
def database_diagnostics(response: Response):
    try:
        result = check_database()

    except mysql.connector.Error:
        raise HTTPException(
            status_code=503,
            detail="Database diagnostic failed"
        )

    response.headers["Cache-Control"] = "no-store"

    return result