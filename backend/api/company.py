from typing import Any

from fastapi import APIRouter, Depends  # type: ignore
from pydantic import BaseModel, Field  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore

from backend.db import get_db_session  # type: ignore
from backend.services.config_service import get_company_config, upsert_company_config  # type: ignore

router = APIRouter(prefix="/api/company", tags=["company"])


class CompanyConfigRequest(BaseModel):
    role_title: str | None = None
    role_requirements: list[str] = Field(default_factory=list)
    must_have_skills: list[str] = Field(default_factory=list)
    dealbreakers: list[str] = Field(default_factory=list)
    proof_expectations: list[str] = Field(default_factory=list)
    nice_to_have: list[str] = Field(default_factory=list)
    evaluation_weights: dict[str, Any] = Field(default_factory=dict)


@router.post("/config")
async def set_company_config(payload: CompanyConfigRequest, session: AsyncSession = Depends(get_db_session)):
    saved = await upsert_company_config(session, payload.model_dump())
    return {"company_requirements": saved}


@router.get("/config")
async def read_company_config(session: AsyncSession = Depends(get_db_session)):
    config = await get_company_config(session)
    return {"company_requirements": config}
