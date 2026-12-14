from fastapi import APIRouter, Depends, HTTPException

from company_lab.routers.auth import get_current_user

from company_lab.services.authorization_service import (
    get_effective_permissions,
    has_permission
)


router = APIRouter(
    prefix="/permissions",
    tags=["Authorization"]
)


def require_permission(permission_code: str):

    def check_permission(
        user: dict = Depends(get_current_user)
    ):
        if not has_permission(
            user["user_id"],
            permission_code
        ):
            raise HTTPException(
                status_code=403,
                detail="Insufficient permissions"
            )

        return user

    return check_permission


@router.get("/me")
def my_permissions(
    user: dict = Depends(get_current_user)
):
    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "role": user["role"],
        "permissions": get_effective_permissions(
            user["user_id"]
        )
    }