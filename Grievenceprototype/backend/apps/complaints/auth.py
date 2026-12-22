from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from ninja.security import HttpBearer


ROLE_GROUPS = {"consumer", "officer", "administrator"}


def role_for(user):
    if user.is_superuser:
        return "administrator"
    roles = set(user.groups.filter(name__in=ROLE_GROUPS).values_list("name", flat=True))
    if "administrator" in roles or user.is_staff:
        return "administrator"
    if "officer" in roles:
        return "officer"
    return "consumer"


def create_access_token(user):
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_MINUTES)
    return jwt.encode(
        {"sub": str(user.pk), "iat": now, "exp": expires},
        settings.JWT_SECRET,
        algorithm="HS256",
    )


class JWTAuth(HttpBearer):
    def authenticate(self, request, token):
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
            user_id = payload.get("sub")
            if not user_id:
                return None
            user = get_user_model().objects.get(pk=user_id, is_active=True)
        except (jwt.InvalidTokenError, get_user_model().DoesNotExist, ValueError):
            return None
        return user
