from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # type: ignore

import backend.models  # type: ignore
from backend.models.base import Base  # type: ignore

DATABASE_URL = "sqlite+aiosqlite:///./interviewai.db"

engine = create_async_engine(DATABASE_URL, future=True, echo=False)
AsyncSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)


async def get_db_session():
    async with AsyncSessionLocal() as session:
        yield session


async def init_db():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await _run_startup_migrations(connection)


async def _run_startup_migrations(connection):
    async def ensure_column(table_name: str, column_name: str, column_sql: str):
        rows = await connection.exec_driver_sql(f"PRAGMA table_info({table_name})")
        existing_columns = {row[1] for row in rows.fetchall()}
        if column_name not in existing_columns:
            await connection.exec_driver_sql(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_sql}")

    await ensure_column("candidates", "resume_text", "TEXT")

    await ensure_column("interviews", "candidate_id", "INTEGER")
    await ensure_column("interviews", "status", "VARCHAR(30) DEFAULT 'pending'")
    await ensure_column("interviews", "details", "JSON")
    await ensure_column("interviews", "notes", "TEXT")

    await ensure_column("questions", "interview_id", "INTEGER")
    await ensure_column("questions", "meta", "JSON")

    await ensure_column("answers", "interview_id", "INTEGER")
    await ensure_column("answers", "question_id", "INTEGER")
    await ensure_column("answers", "meta", "JSON")
