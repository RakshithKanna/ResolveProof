from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path
)

from helpdesk.routers.auth import require_roles

from helpdesk.schemas.investigation import (
    InvestigationConfirm,
    InvestigationRead
)

from helpdesk.core.recovery_profiles import PROFILES

from helpdesk.repositories import (
    investigation_repository
)


router = APIRouter(
    tags=["Engineer Investigation"]
)


@router.get("/investigation/profiles")
def read_profiles(
    user: dict = Depends(
        require_roles("engineer", "admin")
    )
):

    return PROFILES


@router.post(
    "/tickets/{ticket_id}/investigation/start",
    response_model=InvestigationRead
)
def start_investigation(
    ticket_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(
        require_roles("engineer")
    )
):

    try:

        return investigation_repository.start_investigation(
            ticket_id,
            user
        )

    except investigation_repository.InvestigationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )


@router.post(
    "/tickets/{ticket_id}/investigation/confirm",
    response_model=InvestigationRead
)
def confirm_investigation(
    data: InvestigationConfirm,
    ticket_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(
        require_roles("engineer")
    )
):

    try:

        return investigation_repository.confirm_investigation(
            ticket_id,
            user,
            data
        )

    except investigation_repository.InvestigationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )


@router.get(
    "/tickets/{ticket_id}/investigation",
    response_model=InvestigationRead
)
def read_investigation(
    ticket_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(
        require_roles("engineer", "admin")
    )
):

    try:

        return investigation_repository.read_investigation(
            ticket_id,
            user
        )

    except investigation_repository.InvestigationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )