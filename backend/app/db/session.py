
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import DATABASE_URL


# Tao Engine
engine: AsyncEngine = create_async_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)


# Tao SessionLocal
SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autoflush=False,
    expire_on_commit=False,
)


# Tao Base cho cac Model
class Base(DeclarativeBase):
    pass


# Ham cung cap Database Session
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as db:
        yield db
