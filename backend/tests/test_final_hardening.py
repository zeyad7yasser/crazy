import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.redis_state import get_json, set_json


@pytest.mark.asyncio
async def test_redis_state_fallback():
    await set_json("test:key", {"ok": True}, ttl_seconds=5)
    value = await get_json("test:key")
    assert value == {"ok": True}


def test_websocket_rejects_missing_token():
    with TestClient(app) as client:
        with pytest.raises(Exception):
            with client.websocket_connect("/ws/rooms/ABC123"):
                pass
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_friend_request_notification_and_report(db_session):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.post("/api/auth/dev", json={
            "telegram_id": 80001, "first_name": "Player One"
        })
        second = await client.post("/api/auth/dev", json={
            "telegram_id": 80002, "first_name": "Player Two"
        })
        first_token = first.json()["access_token"]
        second_token = second.json()["access_token"]
        second_id = second.json()["user"]["id"]

        request = await client.post(
            "/api/friends/request",
            json={"user_id": second_id},
            headers={"Authorization": f"Bearer {first_token}"},
        )
        assert request.status_code == 200

        notifications = await client.get(
            "/api/notifications",
            headers={"Authorization": f"Bearer {second_token}"},
        )
        assert notifications.status_code == 200
        assert any(item["kind"] == "friend_request" for item in notifications.json())
