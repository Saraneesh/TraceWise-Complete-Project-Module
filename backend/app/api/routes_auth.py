"""User registration, login, and profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import AuthResponseOut, UserLoginIn, UserOut, UserRegisterIn
from ..security import (
    create_session_token,
    get_current_user_optional,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponseOut, status_code=201)
def register_user(payload: UserRegisterIn, db: Session = Depends(get_db)) -> AuthResponseOut:
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_session_token(user.id, user.email)
    return AuthResponseOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponseOut)
def login_user(payload: UserLoginIn, db: Session = Depends(get_db)) -> AuthResponseOut:
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_session_token(user.id, user.email)
    return AuthResponseOut(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(user: User | None = Depends(get_current_user_optional)) -> UserOut:
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return UserOut.model_validate(user)
