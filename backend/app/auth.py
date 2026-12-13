import hashlib
import hmac
import json
import time
from urllib.parse import parse_qs

from fastapi import Depends, Header, HTTPException, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import User, UserBan


def verify_telegram_init_data(init_data: str) -> dict:
    if not settings.bot_token:
        raise HTTPException(status_code=503, detail="BOT_TOKEN is not configured")

    parsed = parse_qs(init_data, keep_blank_values=True)
    received_hash = parsed.pop("hash", [None])[0]
    if not received_hash:
        raise HTTPException(status_code=401, detail="Missing Telegram hash")

    data_check_string = "\n".join(
        f"{key}={parsed[key][0]}" for key in sorted(parsed)
    )
    secret_key = hmac.new(b"WebAppData", settings.bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise HTTPException(status_code=401, detail="Invalid Telegram initData")

    auth_date = int(parsed.get("auth_date", ["0"])[0])
    if time.time() - auth_date > 24 * 60 * 60:
        raise HTTPException(status_code=401, detail="Expired Telegram initData")

    try:
        telegram_user = json.loads(parsed["user"][0])
    except (KeyError, json.JSONDecodeError):
        raise HTTPException(status_code=401, detail="Invalid Telegram user")
    return telegram_user


def create_access_token(telegram_id: int) -> str:
    return jwt.encode({"sub": str(telegram_id)}, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def get_current_user(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        telegram_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    ban = await db.scalar(select(UserBan).where(UserBan.user_id == user.id,
                                                UserBan.active == True))
    if ban:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is banned")
    return user
