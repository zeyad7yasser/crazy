import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.models import ExtraGameMatch
from app.services.extra_games_service import apply_action


@pytest_asyncio.fixture
async def extra_db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_xo_win(extra_db_session):
    import json

    match = ExtraGameMatch(
        room_code="XO123",
        game_type="xo",
        state_json='{"board":["X","X",null,null,null,null,null,null,null],"player_ids":[1,2]}',
        current_player_id=1,
    )
    extra_db_session.add(match)
    await extra_db_session.commit()
    match = await apply_action(extra_db_session, match, 1, {"index": 2, "symbol": "X"})
    assert match.status == "finished"
    assert match.winner_user_id == 1
