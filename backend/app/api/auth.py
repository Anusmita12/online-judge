import logging
from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from redis.exceptions import RedisError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AppSettings, CurrentUser, DbSession, Limiter
from app.models import User
from app.schemas import SignupRequest, TokenOut, UserOut
from app.security import DUMMY_HASH, create_access_token, hash_password, verify_password

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest, db: DbSession) -> User:
    # Role is never read from the request: everyone signs up as a normal user.
    user = User(
        username=body.username,
        email=body.email,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    try:
        # Let the unique indexes decide. Checking with a SELECT first would leave a gap
        # where two simultaneous signups both see the name as free.
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Username or email is already taken"
        ) from error
    return user


@router.post("/login", response_model=TokenOut)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DbSession,
    settings: AppSettings,
    limiter: Limiter,
) -> TokenOut:
    """The "username" field accepts either a username or an email."""
    name = form.username.strip().lower()
    try:
        # Slows down password guessing. Counted whether or not the account exists, so this
        # doesn't reveal which ones do. A hash of the name keeps the Redis key short and safe.
        limiter.check("login", sha256(name.encode()).hexdigest(), settings.logins_per_minute)
    except RedisError:
        # Without Redis nobody can be counted, but locking everyone out would be worse.
        logger.exception("Login rate limit unavailable")
    user = db.scalar(
        select(User).where(or_(func.lower(User.username) == name, func.lower(User.email) == name))
    )
    password_ok = verify_password(form.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not password_ok:
        # Same message for both cases, so it doesn't reveal which accounts exist.
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenOut(access_token=create_access_token(user.id, settings))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
