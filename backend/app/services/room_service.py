import secrets
import string

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Room, RoomMember, RoomStatus, User
from app.websocket.manager import manager


def generate_room_code(length: int = 8) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


async def get_room(db: AsyncSession, code: str) -> Room:
    result = await db.execute(
        select(Room).where(Room.code == code).options(selectinload(Room.members).selectinload(RoomMember.user))
    )
    room = result.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    return room


async def create_room(db: AsyncSession, owner: User, name: str, game_type: str,
                      max_players: int, is_private: bool) -> Room:
    code = generate_room_code()
    while await db.scalar(select(Room.id).where(Room.code == code)):
        code = generate_room_code()
    room = Room(code=code, name=name, game_type=game_type, owner_id=owner.id,
                max_players=max_players, is_private=is_private)
    db.add(room)
    await db.flush()
    db.add(RoomMember(room_id=room.id, user_id=owner.id, ready=False))
    await db.commit()
    created = await get_room(db, code)
    await broadcast_room(created)
    return created


async def join_room(db: AsyncSession, room: Room, user: User) -> Room:
    if room.status != RoomStatus.waiting.value:
        raise HTTPException(status_code=409, detail="Room is not accepting players")
    if room.is_private and room.owner_id != user.id:
        existing_member = any(member.user_id == user.id for member in room.members)
        if not existing_member:
            raise HTTPException(status_code=403, detail="Private room requires an invitation")
    if len(room.members) >= room.max_players:
        raise HTTPException(status_code=409, detail="Room is full")
    if any(member.user_id == user.id for member in room.members):
        return room
    db.add(RoomMember(room_id=room.id, user_id=user.id, ready=False))
    await db.commit()
    updated = await get_room(db, room.code)
    await broadcast_room(updated)
    return updated


async def set_ready(db: AsyncSession, room: Room, user: User, ready: bool) -> Room:
    membership = next((member for member in room.members if member.user_id == user.id), None)
    if not membership:
        raise HTTPException(status_code=403, detail="You are not a member of this room")
    membership.ready = ready
    await db.commit()
    updated = await get_room(db, room.code)
    await broadcast_room(updated)
    return updated


async def start_room(db: AsyncSession, room: Room, user: User) -> Room:
    if room.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Only the room owner can start")
    if len(room.members) < 2:
        raise HTTPException(status_code=409, detail="At least two players are required")
    room.status = RoomStatus.playing.value
    await db.commit()
    await db.refresh(room)
    updated = await get_room(db, room.code)
    await broadcast_room(updated)
    return updated


async def broadcast_room(room: Room) -> None:
    await manager.broadcast(room.code, {
        "type": "room_update",
        "room": {
            "id": room.id,
            "code": room.code,
            "name": room.name,
            "game_type": room.game_type,
            "max_players": room.max_players,
            "is_private": room.is_private,
            "status": room.status,
            "owner_id": room.owner_id,
            "members": [
                {
                    "ready": member.ready,
                    "user": {
                        "id": member.user.id,
                        "telegram_id": member.user.telegram_id,
                        "first_name": member.user.first_name,
                        "username": member.user.username,
                        "photo_url": member.user.photo_url,
                        "coins": member.user.coins,
                        "xp": member.user.xp,
                        "level": member.user.level,
                        "games_played": member.user.games_played,
                        "wins": member.user.wins,
                        "losses": member.user.losses,
                    },
                }
                for member in room.members
            ],
        },
    })

