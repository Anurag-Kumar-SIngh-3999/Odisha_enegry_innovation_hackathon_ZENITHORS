import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    get_current_user,
    require_allowed_origin,
    require_csrf_token,
)
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    verify_password,
    verify_unknown_user_password,
)
from app.database.connection import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, UserResponse


router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserResponse:
    require_allowed_origin(request)
    user = db.query(User).filter(User.email == payload.email).first()
    password_matches = (
        verify_password(payload.password, user.hashed_password)
        if user is not None
        else False
    )
    if user is None:
        verify_unknown_user_password(payload.password)
    if user is None or not user.is_active or not password_matches:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    settings = get_settings()
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=create_access_token(user),
        max_age=settings.auth_access_token_minutes * 60,
        httponly=True,
        secure=settings.secure_auth_cookie,
        samesite=settings.auth_cookie_samesite,
        path="/",
    )
    response.set_cookie(
        key="gridwise_csrf",
        value=secrets.token_urlsafe(32),
        max_age=settings.auth_access_token_minutes * 60,
        httponly=False,
        secure=settings.secure_auth_cookie,
        samesite=settings.auth_cookie_samesite,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return UserResponse.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request) -> Response:
    require_csrf_token(request)
    settings = get_settings()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/",
        secure=settings.secure_auth_cookie,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )
    response.delete_cookie(
        key="gridwise_csrf",
        path="/",
        secure=settings.secure_auth_cookie,
        httponly=False,
        samesite=settings.auth_cookie_samesite,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/me", response_model=UserResponse)
def current_user(response: Response, user: User = Depends(get_current_user)) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return UserResponse.model_validate(user)
