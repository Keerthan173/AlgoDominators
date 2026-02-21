from typing import Any

from sqlalchemy import select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore

from backend.models.entities import CompanyConfig  # type: ignore


DEFAULT_COMPANY_CONFIG = {
    "role_title": None,
    "role_requirements": [],
    "must_have_skills": [],
    "dealbreakers": [],
    "proof_expectations": [],
    "nice_to_have": [],
    "evaluation_weights": {},
}


async def get_company_config(session: AsyncSession) -> dict[str, Any]:
    result = await session.execute(select(CompanyConfig).order_by(CompanyConfig.id.desc()))
    row = result.scalars().first()
    if not row or not isinstance(row.config, dict):
        return DEFAULT_COMPANY_CONFIG
    return row.config


async def upsert_company_config(session: AsyncSession, config: dict[str, Any]) -> dict[str, Any]:
    result = await session.execute(select(CompanyConfig).order_by(CompanyConfig.id.desc()))
    row = result.scalars().first()
    if row:
        row.config = config
    else:
        row = CompanyConfig(config=config)
        session.add(row)

    await session.commit()
    await session.refresh(row)
    return row.config or DEFAULT_COMPANY_CONFIG
