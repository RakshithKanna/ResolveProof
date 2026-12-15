import mysql.connector

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path
)

from helpdesk.routers.auth import require_roles

from helpdesk.schemas.contract import (
    ContractCreate,
    ContractRead
)

from helpdesk.repositories import contract_repository

from helpdesk.core.contract_catalog import (
    CHECKS,
    PARAMETERS,
    REQUIRED_CHECKS
)


router = APIRouter(
    prefix="/contracts",
    tags=["Resolution Contracts"]
)


@router.get("/catalog")
def read_catalog(
    user: dict = Depends(
        require_roles("admin", "engineer")
    )
):
    return {
        "supported_checks": CHECKS,
        "ticket_parameters": PARAMETERS,
        "required_checks": REQUIRED_CHECKS
    }


@router.post(
    "",
    response_model=ContractRead,
    status_code=201
)
def register_contract(
    data: ContractCreate,
    user: dict = Depends(require_roles("admin"))
):

    try:
        return contract_repository.create_contract(
            data,
            approved_by=user["user_id"]
        )

    except contract_repository.ContractError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )

    except mysql.connector.IntegrityError as error:

        if error.errno == 1062:
            raise HTTPException(
                status_code=409,
                detail="Contract version already exists"
            )

        raise


@router.get(
    "",
    response_model=list[ContractRead]
)
def read_contracts(
    user: dict = Depends(
        require_roles("admin", "engineer")
    )
):
    return contract_repository.list_contracts()


@router.get(
    "/{contract_version_id}",
    response_model=ContractRead
)
def read_contract(
    contract_version_id: int = Path(
        gt=0,
        le=2147483647
    ),
    user: dict = Depends(
        require_roles("admin", "engineer")
    )
):

    contract = contract_repository.get_contract(
        contract_version_id
    )

    if contract is None:
        raise HTTPException(
            status_code=404,
            detail="Contract version not found"
        )

    return contract