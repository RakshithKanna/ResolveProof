from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query
)

from helpdesk.routers.auth import require_roles

from helpdesk.repositories import verification_repository

from helpdesk.repositories.investigation_repository import (
    InvestigationError
)

from helpdesk.schemas.verification import (
    VerificationAttemptRead,
    VerificationDetail
)


router = APIRouter(
    prefix="/tickets",
    tags=["Resolution Verification"]
)


@router.post(
    "/{ticket_id}/verification",
    response_model=VerificationDetail,
    status_code=201
)
def verify_resolution(
    ticket_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(
        require_roles("engineer")
    )
):

    try:

        return verification_repository.run_verification(
            ticket_id,
            user
        )

    except InvestigationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )


@router.get(
    "/{ticket_id}/verification",
    response_model=list[VerificationAttemptRead]
)
def read_verification_history(
    ticket_id: int = Path(gt=0, le=2147483647),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(
        require_roles("engineer", "admin")
    )
):

    try:

        return verification_repository.list_attempts(
            ticket_id,
            user,
            limit,
            offset
        )

    except InvestigationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )


@router.get(
    "/{ticket_id}/verification/{attempt_id}",
    response_model=VerificationDetail
)
def read_verification_attempt(
    ticket_id: int = Path(gt=0, le=2147483647),
    attempt_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(
        require_roles("engineer", "admin")
    )
):

    try:

        return verification_repository.read_attempt(
            ticket_id,
            attempt_id,
            user
        )

    except InvestigationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )