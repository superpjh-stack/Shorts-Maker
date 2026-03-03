"""Database connection and session management."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from shorts_maker.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=(settings.app_env == "development"),
)

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session for dependency injection."""
    async with async_session() as session:
        yield session


async def init_db() -> None:
    """Create all tables."""
    from shorts_maker.models import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
