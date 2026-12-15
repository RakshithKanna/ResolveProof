from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query
)

from helpdesk.routers.auth import require_roles

from helpdesk.schemas.diagnostic import (
    DiagnosticRequest,
    DiagnosticRead
)

from helpdesk.repositories import (
    diagnostic_repository
)

from helpdesk.engines import diagnostic_engine


router = APIRouter(
    prefix="/tickets",
    tags=["Ticket Diagnostics"]
)


@router.post(
    "/{ticket_id}/diagnostics",
    response_model=list[DiagnosticRead],
    status_code=201
)
def run_diagnostics(
    data: DiagnosticRequest,
    ticket_id: int = Path(
        gt=0,
        le=2147483647
    ),
    user: dict = Depends(
        require_roles("engineer", "admin")
    )
):

    try:

        context = diagnostic_repository.get_context(
            ticket_id,
            user
        )

        is_access_incident = (
            context["category_code"]
            == "ACCESS_PERMISSION"
        )

        if (
            is_access_incident
            and data.company_user_id is None
        ):

            raise HTTPException(
                status_code=422,
                detail=(
                    "Company Lab user ID is required "
                    "for access permission diagnostics"
                )
            )

        if (
            not is_access_incident
            and data.company_user_id is not None
        ):

            raise HTTPException(
                status_code=422,
                detail=(
                    "Company Lab user ID is not required "
                    "for this incident category"
                )
            )

        results = diagnostic_engine.collect_diagnostics(
            base_url=context["base_url"],
            company_user_id=data.company_user_id
        )

        return diagnostic_repository.save_results(
            context,
            user,
            results
        )

    except diagnostic_repository.DiagnosticError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )

    except diagnostic_engine.DiagnosticConfigurationError:

        raise HTTPException(
            status_code=503,
            detail="Diagnostic configuration unavailable"
        )


@router.get(
    "/{ticket_id}/diagnostics",
    response_model=list[DiagnosticRead]
)
def read_diagnostics(
    ticket_id: int = Path(
        gt=0,
        le=2147483647
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=100
    ),
    offset: int = Query(
        default=0,
        ge=0
    ),
    user: dict = Depends(
        require_roles("engineer", "admin")
    )
):

    try:

        return diagnostic_repository.list_results(
            ticket_id,
            user,
            limit,
            offset
        )

    except diagnostic_repository.DiagnosticError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )