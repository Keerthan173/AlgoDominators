from fastapi import APIRouter, Depends, HTTPException  # type: ignore
from pydantic import BaseModel  # type: ignore
from sqlalchemy import select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore

from backend.api.deps import get_current_user  # type: ignore
from backend.db import get_db_session  # type: ignore
from backend.models.entities import User  # type: ignore
from backend.services.auth_service import create_access_token, hash_password, verify_password  # type: ignore

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/register")
async def register(payload: RegisterRequest, session: AsyncSession = Depends(get_db_session)):
    result = await session.execute(select(User).where(User.email == payload.email))
    existing = result.scalars().first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        name=payload.name,
        email=payload.email,
        data={"password_hash": hash_password(payload.password)},
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    token = create_access_token({"sub": user.email, "uid": user.id})
    return {"access_token": token, "token_type": "bearer"}


@router.post("/login")
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_db_session)):
    result = await session.execute(select(User).where(User.email == payload.email))
    user = result.scalars().first()
    if not user or not isinstance(user.data, dict):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    password_hash = str(user.data.get("password_hash", ""))
    if not password_hash or not verify_password(payload.password, password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"sub": user.email, "uid": user.id})
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "name": current_user.name, "email": current_user.email}
