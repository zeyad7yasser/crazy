import hashlib
import hmac
import time
from urllib.parse import urlencode

import pytest
from fastapi import HTTPException

from app import auth
from app.config import settings


def telegram_init_data(user: dict) -> str:
    import json

    fields = {
        "auth_date": str(int(time.time())),
        "user": json.dumps(user, separators=(",", ":")),
        "query_id": "test-query",
    }
    data_check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret_key = hmac.new(b"WebAppData", settings.bot_token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def test_reject_invalid_telegram_signature(monkeypatch):
    monkeypatch.setattr(settings, "bot_token", "test-token")
    with pytest.raises(HTTPException) as exc:
        auth.verify_telegram_init_data("auth_date=1&user=%7B%7D&hash=invalid")
    assert exc.value.status_code == 401


def test_accept_valid_telegram_signature(monkeypatch):
    monkeypatch.setattr(settings, "bot_token", "test-token")
    payload = telegram_init_data({"id": 99, "first_name": "Valid"})
    assert auth.verify_telegram_init_data(payload)["id"] == 99
