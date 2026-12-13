import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.models import User
from bot.services import create_room, ensure_bank_account, ensure_user


@pytest_asyncio.fixture
async def bot_db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_bot_user_has_room_and_bank(bot_db_session):
    user = await ensure_user(
        bot_db_session,
        telegram_id=70001,
        first_name="Bot Player",
        username="bot_player",
    )
    account = await ensure_bank_account(bot_db_session, user)
    room = await create_room(
        bot_db_session,
        owner=user,
        game_type="chess",
        name="غرفة الشطرنج",
    )

    assert user.telegram_id == 70001
    assert account.account_number.startswith("GZ")
    assert room.owner_id == user.id
    assert room.members[0].user_id == user.id
