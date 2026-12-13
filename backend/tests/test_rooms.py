import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_dev_auth_and_room_lifecycle(db_session):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        login = await client.post("/api/auth/dev", json={
            "telegram_id": 42,
            "first_name": "Test Player",
        })
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        created = await client.post("/api/rooms", json={
            "name": "Chess Room",
            "game_type": "chess",
            "max_players": 2,
            "is_private": False,
        }, headers=headers)
        assert created.status_code == 201
        room = created.json()
        assert room["members"][0]["user"]["telegram_id"] == 42

        ready = await client.post(f"/api/rooms/{room['code']}/ready?ready=true", headers=headers)
        assert ready.status_code == 200
        assert ready.json()["members"][0]["ready"] is True
