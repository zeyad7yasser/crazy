import json
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.models import BilliardsMatch
from app.services.billiards_service import make_billiards_strike


@pytest_asyncio.fixture
async def billiards_db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_billiards_strike_updates_server_state(billiards_db_session):
    balls = [
        {"id": 0, "x": 220, "y": 200, "vx": 0, "vy": 0, "pocketed": False},
        {"id": 1, "x": 560, "y": 200, "vx": 0, "vy": 0, "pocketed": False},
    ]
    match = BilliardsMatch(
        room_code="POOL123",
        player_one_id=1,
        player_two_id=2,
        current_player_id=1,
        balls_json=json.dumps(balls),
    )
    billiards_db_session.add(match)
    await billiards_db_session.commit()

    updated = await make_billiards_strike(
        billiards_db_session, match, user_id=1, angle=0, power=60
    )
    state = json.loads(updated.balls_json)
    assert len(state) == 2
    assert updated.status in {"playing", "finished"}
