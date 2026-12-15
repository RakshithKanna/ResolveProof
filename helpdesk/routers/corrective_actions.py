from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query
)

from helpdesk.routers.auth import require_roles

from helpdesk.schemas.corrective_action import (
    CorrectiveActionCreate,
    CorrectiveActionRead,
    CorrectiveActionSubmission
)

from helpdesk.repositories import (
    corrective_action_repository
)

from helpdesk.repositories.investigation_repository import (
    InvestigationError
)


router = APIRouter(
    prefix="/tickets",
    tags=["Corrective Actions"]
)


@router.post(
    "/{ticket_id}/corrective-actions",
    response_model=CorrectiveActionSubmission,
    status_code=201
)
def record_corrective_action(
    data: CorrectiveActionCreate,
    ticket_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(
        require_roles("engineer")
    )
):

    try:

        return corrective_action_repository.record_action(
            ticket_id,
            user,
            data.action_description
        )

    except InvestigationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )


@router.get(
    "/{ticket_id}/corrective-actions",
    response_model=list[CorrectiveActionRead]
)
def read_corrective_actions(
    ticket_id: int = Path(gt=0, le=2147483647),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(
        require_roles("engineer", "admin")
    )
):

    try:

        return corrective_action_repository.list_actions(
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