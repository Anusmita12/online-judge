from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AppSettings, CurrentUser, DbSession
from app.models import User
from app.schemas import SignupRequest, TokenOut, UserOut
from app.security import DUMMY_HASH, create_access_token, hash_password, verify_password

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
    form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession, settings: AppSettings
) -> TokenOut:
    """The "username" field accepts either a username or an email."""
    name = form.username.strip().lower()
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
