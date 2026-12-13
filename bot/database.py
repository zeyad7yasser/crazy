import os

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

database_url = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./gamezone.db")
engine = create_async_engine(database_url, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
