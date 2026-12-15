from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query
)

from helpdesk.routers.auth import require_roles

from helpdesk.repositories import activity_repository

from helpdesk.schemas.activity import (
    NotificationRead,
    AuditRead
)


router = APIRouter(tags=["Notifications and Audit"])


@router.get(
    "/notifications",
    response_model=list[NotificationRead]
)
def read_notifications(
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(
        require_roles("employee", "engineer", "admin")
    )
):

    return activity_repository.list_notifications(
        user["user_id"],
        unread_only,
        limit,
        offset
    )


@router.patch(
    "/notifications/{notification_id}/read",
    response_model=NotificationRead
)
def mark_notification_read(
    notification_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(
        require_roles("employee", "engineer", "admin")
    )
):

    try:

        return activity_repository.mark_read(
            notification_id,
            user["user_id"]
        )

    except activity_repository.ActivityError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


@router.get(
    "/tickets/{ticket_id}/audit",
    response_model=list[AuditRead]
)
def read_ticket_audit(
    ticket_id: int = Path(gt=0, le=2147483647),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(
        require_roles("engineer", "admin")
    )
):

    try:

        return activity_repository.list_audit(
            ticket_id,
            user,
            limit,
            offset
        )

    except activity_repository.ActivityError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )