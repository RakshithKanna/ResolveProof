from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query
)

from helpdesk.routers.auth import require_roles

from helpdesk.schemas.ticket import (
    TicketCreate,
    TicketRead
)

from helpdesk.repositories import ticket_repository


router = APIRouter(
    prefix="/tickets",
    tags=["Incident Tickets"]
)


@router.post(
    "",
    response_model=TicketRead,
    status_code=201
)
def report_incident(
    data: TicketCreate,
    user: dict = Depends(require_roles("employee"))
):

    try:
        return ticket_repository.create_ticket(
            title=data.title,
            description=data.description,
            asset_id=data.asset_id,
            reported_by=user["user_id"],
            incident_scope=data.incident_scope
        )

    except ticket_repository.InvalidScopeError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    except ticket_repository.AssetUnavailableError:
        raise HTTPException(
            status_code=404,
            detail="Active asset not found"
        )


@router.get(
    "",
    response_model=list[TicketRead]
)
def read_tickets(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(
        require_roles("employee", "engineer", "admin")
    )
):

    return ticket_repository.list_tickets(
        user_id=user["user_id"],
        role=user["role"],
        limit=limit,
        offset=offset
    )


@router.get(
    "/{ticket_id}",
    response_model=TicketRead
)
def read_ticket(
    ticket_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(
        require_roles("employee", "engineer", "admin")
    )
):

    ticket = ticket_repository.get_ticket(
        ticket_id=ticket_id,
        user_id=user["user_id"],
        role=user["role"]
    )

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found"
        )

    return ticket


@router.post(
    "/{ticket_id}/classify",
    response_model=TicketRead
)
def classify_ticket(
    ticket_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(require_roles("admin"))
):

    try:
        return ticket_repository.classify_existing_ticket(
            ticket_id,
            user["user_id"]
        )

    except ticket_repository.TicketNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found"
        )

    except ticket_repository.AssetUnavailableError:
        raise HTTPException(
            status_code=404,
            detail="Active asset not found"
        )

    except ticket_repository.TicketStateError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )
