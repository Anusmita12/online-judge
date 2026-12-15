"""Shared route dependencies: the database session and who is calling."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import User, UserRole
from app.rate_limit import RateLimiter, get_rate_limiter
from app.security import read_access_token

# Reads the "Authorization: Bearer <token>" header; also adds the Authorize button in /docs.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
# The same, but a missing token is allowed.
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Limiter = Annotated[RateLimiter, Depends(get_rate_limiter)]


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], db: DbSession, settings: AppSettings
) -> User:
    """Who are you? 401 if the token is missing, invalid, or its user no longer exists."""
    user_id = read_access_token(token, settings)
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(
    token: Annotated[str | None, Depends(optional_oauth2_scheme)],
    db: DbSession,
    settings: AppSettings,
) -> User | None:
    """For pages that anyone can open, but that show more to someone logged in. An expired or
    invalid token counts as not logged in: it must not lock anyone out of a public page."""
    user_id = read_access_token(token, settings) if token else None
    return db.get(User, user_id) if user_id is not None else None


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_admin(user: CurrentUser) -> User:
    """Are you allowed? 403 for a valid login without the admin role."""
    if user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
