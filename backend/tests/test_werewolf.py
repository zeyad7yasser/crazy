import json
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.models import WerewolfMatch
from app.services.werewolf_service import advance_werewolf_phase, match_response


@pytest_asyncio.fixture
async def werewolf_db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_werewolf_role_visibility(werewolf_db_session):
    match = WerewolfMatch(
        room_code="WOLF123",
        roles_json='{"10":"wolf","11":"villager","12":"doctor","13":"seer","14":"guard","15":"witch"}',
        alive_json="[10,11,12,13,14,15]",
        night_actions_json="{}",
        votes_json="{}",
        event_log_json='["The night begins"]',
    )
    werewolf_db_session.add(match)
    await werewolf_db_session.commit()

    wolf_view = match_response(match, 10)
    villager_view = match_response(match, 11)
    assert wolf_view["your_role"] == "wolf"
    assert wolf_view["wolf_ids"] == [10]
    assert villager_view["your_role"] == "villager"
    assert villager_view["wolf_ids"] == []


@pytest.mark.asyncio
async def test_werewolf_advances_and_finds_winner(werewolf_db_session):
    match = WerewolfMatch(
        room_code="WOLF456",
        roles_json='{"10":"wolf","11":"villager","12":"villager"}',
        alive_json="[10,11,12]",
        night_actions_json='{"10":{"role":"wolf","target":11}}',
        votes_json="{}",
        event_log_json="[]",
        phase="night",
    )
    werewolf_db_session.add(match)
    await werewolf_db_session.commit()

    match = await advance_werewolf_phase(werewolf_db_session, match)
    assert match.phase == "day"
    assert 11 not in json.loads(match.alive_json)
