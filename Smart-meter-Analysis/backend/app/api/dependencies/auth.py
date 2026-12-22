import enum
import hmac

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_user_from_access_token
from app.database.connection import get_db
from app.models.user import User, UserRole


class Permission(str, enum.Enum):
    UTILITY_ANALYTICS_VIEW = "utility_analytics:view"
    UTILITY_ANALYTICS_DETAIL = "utility_analytics:detail"
    METER_READ = "meter:read"
    METER_MANAGE = "meter:manage"
    DATASET_MANAGE = "dataset:manage"
    ANALYTICS_EXECUTE = "analytics:execute"
    USERS_MANAGE = "users:manage"
    CONSUMER_SELF = "consumer:self"
    CONSUMER_MANAGE = "consumer:manage"
    FIELD_SELF = "field:self"
    FIELD_MANAGE = "field:manage"


ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.ADMIN: frozenset(Permission),
    UserRole.ANALYST: frozenset({
        Permission.UTILITY_ANALYTICS_VIEW,
        Permission.UTILITY_ANALYTICS_DETAIL,
        Permission.METER_READ,
        Permission.DATASET_MANAGE,
        Permission.ANALYTICS_EXECUTE,
    }),
    UserRole.OFFICER: frozenset({
        Permission.UTILITY_ANALYTICS_VIEW,
    }),
    UserRole.CONSUMER: frozenset({
        Permission.CONSUMER_SELF,
    }),
    UserRole.FIELD_PERSON: frozenset({
        Permission.FIELD_SELF,
    }),
}


def require_allowed_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin not in get_settings().cors_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed",
        )


def require_csrf_token(request: Request) -> None:
    require_allowed_origin(request)
    cookie_token = request.cookies.get("gridwise_csrf")
    header_token = request.headers.get("x-csrf-token")
    if (
        not cookie_token
        or not header_token
        or not hmac.compare_digest(cookie_token, header_token)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    token = request.cookies.get(get_settings().auth_cookie_name)
    user = get_user_from_access_token(token, db) if token else None
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return user


def require_permission(permission: Permission):
    def permission_dependency(user: User = Depends(get_current_user)) -> User:
        if permission not in ROLE_PERMISSIONS.get(user.role, frozenset()):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return user

    return permission_dependency


def require_authenticated_user(
    request: Request,
    user: User = Depends(get_current_user),
) -> User:
    if request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
        require_csrf_token(request)
    return user
