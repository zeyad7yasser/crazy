from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import User, UserBan

from app.websocket.manager import manager

router = APIRouter()


@router.websocket("/ws/rooms/{code}")
async def room_websocket(websocket: WebSocket, code: str):
    code = code.upper()
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008)
        return
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        telegram_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        await websocket.close(code=1008)
        return
    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(User.telegram_id == telegram_id))
        if not user:
            await websocket.close(code=1008)
            return
        ban = await db.scalar(select(UserBan).where(UserBan.user_id == user.id,
                                                   UserBan.active == True))
        if ban:
            await websocket.close(code=1008)
            return
    await manager.connect(code, websocket)
    await manager.broadcast(code, {"type": "player_connected", "room_code": code})
    try:
        while True:
            message = await websocket.receive_json()
            event = {"room_code": code, **message}
            await manager.broadcast(code, event)
    except WebSocketDisconnect:
        manager.disconnect(code, websocket)
        await manager.broadcast(code, {"type": "player_disconnected", "room_code": code})
