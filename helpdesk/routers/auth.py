from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from pydantic import BaseModel, Field

from helpdesk.services.auth_service import (
    authenticate_user,
    create_access_token,
    decode_access_token,
    get_active_user
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

bearer_scheme = HTTPBearer(auto_error=False)

VALID_ROLES = {
    "employee",
    "engineer",
    "admin"
}


class LoginRequest(BaseModel):
    username: str = Field(
        min_length=1,
        max_length=100
    )

    password: str = Field(
        min_length=1,
        max_length=256
    )


def unauthorized():
    return HTTPException(
        status_code=401,
        detail="Invalid credentials or authentication token",
        headers={"WWW-Authenticate": "Bearer"}
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    )
):
    if credentials is None:
        raise unauthorized()

    user_id = decode_access_token(
        credentials.credentials
    )

    if user_id is None:
        raise unauthorized()

    user = get_active_user(user_id)

    if user is None:
        raise unauthorized()

    return user


def require_roles(*allowed_roles: str):

    allowed = set(allowed_roles)

    if not allowed or not allowed.issubset(VALID_ROLES):
        raise ValueError("Invalid authorization roles")

    def check_role(
        user: dict = Depends(get_current_user)
    ):
        if user["role"] not in allowed:
            raise HTTPException(
                status_code=403,
                detail="Insufficient role permissions"
            )

        return user

    return check_role


@router.post("/login")
def login(data: LoginRequest, response: Response):

    user_id = authenticate_user(
        data.username,
        data.password
    )

    if user_id is None:
        raise unauthorized()

    response.headers["Cache-Control"] = "no-store"

    return {
        "access_token": create_access_token(user_id),
        "token_type": "bearer"
    }


@router.get("/me")
def get_profile(
    response: Response,
    user: dict = Depends(get_current_user)
):
    response.headers["Cache-Control"] = "no-store"

    return user