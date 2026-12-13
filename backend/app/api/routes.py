import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import create_access_token, get_current_user, verify_telegram_init_data
from app.database import get_db
from app.config import settings
from app.models import Room, RoomMember, User, ChessMatch, WerewolfMatch, BilliardsMatch, Friendship, Notification, ChatMessage, ShopItem, UserInventory, AdminRole, AuditLog, UserReport, UserBan, ExtraGameMatch
from app.schemas import AuthResponse, BanCreate, BilliardsStrike, ChatMessageCreate, ChessMove, ChessMatchResponse, DevLogin, ExtraGameAction, FriendRequestCreate, ReportCreate, RoomCreate, RoomResponse, UserResponse, TelegramLogin, WerewolfAction, WerewolfVote
from app.services.room_service import create_room, get_room, join_room, set_ready, start_room
from app.services.chess_service import board_response, create_chess_match, make_chess_move
from app.services.werewolf_service import (
    advance_werewolf_phase,
    create_werewolf_match,
    match_response,
    werewolf_action,
    werewolf_vote,
)
from app.services.billiards_service import create_billiards_match, make_billiards_strike
from app.websocket.manager import manager
from app.services.extra_games_service import apply_action, create_extra_match

router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.post("/auth/telegram", response_model=AuthResponse)
async def telegram_login(payload: TelegramLogin, db: AsyncSession = Depends(get_db)):
    telegram = verify_telegram_init_data(payload.init_data)
    telegram_id = int(telegram["id"])
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            telegram_id=telegram_id,
            first_name=telegram.get("first_name", "Player"),
            username=telegram.get("username"),
            photo_url=telegram.get("photo_url"),
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    else:
        user.first_name = telegram.get("first_name", user.first_name)
        user.username = telegram.get("username")
        if telegram.get("photo_url"):
            user.photo_url = telegram["photo_url"]
        await db.commit()

    return AuthResponse(access_token=create_access_token(telegram_id), user=UserResponse.model_validate(user))


@router.post("/auth/dev", response_model=AuthResponse)
async def dev_login(payload: DevLogin, db: AsyncSession = Depends(get_db)):
    if not settings.dev_auth:
        raise HTTPException(status_code=404, detail="Development login is disabled")
    result = await db.execute(select(User).where(User.telegram_id == payload.telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            telegram_id=payload.telegram_id,
            first_name=payload.first_name,
            username=payload.username,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    return AuthResponse(access_token=create_access_token(payload.telegram_id),
                         user=UserResponse.model_validate(user))


@router.get("/users/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)):
    return user


@router.post("/rooms", response_model=RoomResponse, status_code=201)
async def create(payload: RoomCreate, db: AsyncSession = Depends(get_db),
                 user: User = Depends(get_current_user)):
    return await create_room(db, user, payload.name, payload.game_type,
                             payload.max_players, payload.is_private)


@router.get("/rooms", response_model=list[RoomResponse])
async def list_rooms(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Room).where(Room.is_private == False).options(
            selectinload(Room.members).selectinload(RoomMember.user)
        ).order_by(Room.created_at.desc()).limit(50)
    )
    return list(result.scalars())


@router.get("/rooms/{code}", response_model=RoomResponse)
async def room_detail(code: str, db: AsyncSession = Depends(get_db)):
    return await get_room(db, code.upper())


@router.post("/rooms/{code}/join", response_model=RoomResponse)
async def join(code: str, db: AsyncSession = Depends(get_db),
               user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    return await join_room(db, room, user)


@router.post("/rooms/{code}/ready", response_model=RoomResponse)
async def ready(code: str, ready: bool = True, db: AsyncSession = Depends(get_db),
                user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    return await set_ready(db, room, user, ready)


@router.post("/rooms/{code}/start", response_model=RoomResponse)
async def start(code: str, db: AsyncSession = Depends(get_db),
                user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    started = await start_room(db, room, user)
    if started.game_type == "chess":
        await create_chess_match(db, started)
    elif started.game_type == "werewolf":
        await create_werewolf_match(db, started)
    elif started.game_type == "billiards":
        await create_billiards_match(db, started)
    elif started.game_type in {"uno","ludo","domino","connect4","xo","checkers","backgammon","cards","memory","racing","trivia"}:
        await create_extra_match(db, started)
    return started


@router.get("/rooms/{code}/chess", response_model=ChessMatchResponse)
async def get_chess(code: str, db: AsyncSession = Depends(get_db),
                    user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(ChessMatch).where(ChessMatch.room_code == room.code))
    if not match:
        match = await create_chess_match(db, room)
    return board_response(match)


@router.post("/rooms/{code}/chess/move", response_model=ChessMatchResponse)
async def chess_move(code: str, payload: ChessMove, db: AsyncSession = Depends(get_db),
                     user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(ChessMatch).where(ChessMatch.room_code == room.code))
    if not match:
        raise HTTPException(status_code=409, detail="Chess match has not started")
    match = await make_chess_move(
        db, match, user.id, payload.from_square, payload.to_square, payload.promotion
    )
    return board_response(match)


@router.get("/rooms/{code}/werewolf")
async def get_werewolf(code: str, db: AsyncSession = Depends(get_db),
                       user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(WerewolfMatch).where(WerewolfMatch.room_code == room.code))
    if not match:
        match = await create_werewolf_match(db, room)
    return match_response(match, user.id)


@router.post("/rooms/{code}/werewolf/action")
async def werewolf_night_action(code: str, payload: WerewolfAction,
                                db: AsyncSession = Depends(get_db),
                                user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(WerewolfMatch).where(WerewolfMatch.room_code == room.code))
    if not match:
        raise HTTPException(status_code=409, detail="Werewolf match has not started")
    match = await werewolf_action(db, match, user.id, payload.target_user_id)
    return match_response(match, user.id)


@router.post("/rooms/{code}/werewolf/vote")
async def werewolf_day_vote(code: str, payload: WerewolfVote,
                            db: AsyncSession = Depends(get_db),
                            user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(WerewolfMatch).where(WerewolfMatch.room_code == room.code))
    if not match:
        raise HTTPException(status_code=409, detail="Werewolf match has not started")
    match = await werewolf_vote(db, match, user.id, payload.target_user_id)
    return match_response(match, user.id)


@router.post("/rooms/{code}/werewolf/advance")
async def werewolf_advance(code: str, db: AsyncSession = Depends(get_db),
                           user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    if room.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Only the room owner can advance phases")
    match = await db.scalar(select(WerewolfMatch).where(WerewolfMatch.room_code == room.code))
    if not match:
        raise HTTPException(status_code=409, detail="Werewolf match has not started")
    match = await advance_werewolf_phase(db, match)
    return match_response(match, user.id)


@router.get("/rooms/{code}/billiards")
async def get_billiards(code: str, db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(BilliardsMatch).where(BilliardsMatch.room_code == room.code))
    if not match:
        match = await create_billiards_match(db, room)
    return {
        "room_code": match.room_code,
        "player_one_id": match.player_one_id,
        "player_two_id": match.player_two_id,
        "current_player_id": match.current_player_id,
        "balls": json.loads(match.balls_json),
        "status": match.status,
        "winner_user_id": match.winner_user_id,
    }


@router.post("/rooms/{code}/billiards/strike")
async def billiards_strike(code: str, payload: BilliardsStrike,
                           db: AsyncSession = Depends(get_db),
                           user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(BilliardsMatch).where(BilliardsMatch.room_code == room.code))
    if not match:
        raise HTTPException(status_code=409, detail="Billiards match has not started")
    match = await make_billiards_strike(db, match, user.id, payload.angle, payload.power)
    return {
        "room_code": match.room_code,
        "player_one_id": match.player_one_id,
        "player_two_id": match.player_two_id,
        "current_player_id": match.current_player_id,
        "balls": json.loads(match.balls_json),
        "status": match.status,
        "winner_user_id": match.winner_user_id,
    }


@router.post("/friends/request")
async def friend_request(payload: FriendRequestCreate, db: AsyncSession = Depends(get_db),
                         user: User = Depends(get_current_user)):
    if payload.user_id == user.id:
        raise HTTPException(status_code=400, detail="Cannot add yourself")
    target = await db.get(User, payload.user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    existing = await db.scalar(
        select(Friendship).where(
            ((Friendship.requester_id == user.id) & (Friendship.addressee_id == target.id))
            | ((Friendship.requester_id == target.id) & (Friendship.addressee_id == user.id))
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="Friend request already exists")
    friendship = Friendship(requester_id=user.id, addressee_id=target.id)
    db.add(friendship)
    db.add(Notification(user_id=target.id, kind="friend_request",
                        title="طلب صداقة", body=f"أرسل لك {user.first_name} طلب صداقة"))
    await db.commit()
    return {"status": "pending", "target_user_id": target.id}


@router.post("/friends/{requester_id}/accept")
async def accept_friend(requester_id: int, db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    friendship = await db.scalar(
        select(Friendship).where(
            Friendship.requester_id == requester_id,
            Friendship.addressee_id == user.id,
            Friendship.status == "pending",
        )
    )
    if not friendship:
        raise HTTPException(status_code=404, detail="Friend request not found")
    friendship.status = "accepted"
    await db.commit()
    return {"status": "accepted"}


@router.get("/friends")
async def friends(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    result = await db.execute(
        select(Friendship).where(
            Friendship.status == "accepted",
            ((Friendship.requester_id == user.id) | (Friendship.addressee_id == user.id)),
        )
    )
    friendships = list(result.scalars())
    ids = {
        friendship.requester_id if friendship.requester_id != user.id else friendship.addressee_id
        for friendship in friendships
    }
    if not ids:
        return []
    result = await db.execute(select(User).where(User.id.in_(ids)))
    return [UserResponse.model_validate(friend) for friend in result.scalars()]


@router.get("/notifications")
async def notifications(db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    result = await db.execute(
        select(Notification).where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc()).limit(50)
    )
    return [
        {"id": item.id, "kind": item.kind, "title": item.title,
         "body": item.body, "is_read": item.is_read}
        for item in result.scalars()
    ]


@router.post("/rooms/{code}/chat")
async def room_chat(code: str, payload: ChatMessageCreate,
                    db: AsyncSession = Depends(get_db),
                    user: User = Depends(get_current_user)):
    message = ChatMessage(room_code=code.upper(), user_id=user.id, text=payload.text)
    db.add(message)
    await db.commit()
    await db.refresh(message)
    await manager.broadcast(code.upper(), {
        "type": "chat_message",
        "message": {"id": message.id, "user_id": user.id,
                    "first_name": user.first_name, "text": message.text},
    })
    return {"id": message.id, "text": message.text}


@router.post("/shop/{item_code}/buy")
async def buy_item(item_code: str, db: AsyncSession = Depends(get_db),
                   user: User = Depends(get_current_user)):
    item = await db.scalar(select(ShopItem).where(ShopItem.code == item_code))
    if not item:
        raise HTTPException(status_code=404, detail="Shop item not found")
    existing = await db.scalar(
        select(UserInventory).where(UserInventory.user_id == user.id,
                                    UserInventory.item_id == item.id)
    )
    if existing:
        raise HTTPException(status_code=409, detail="Item already purchased")
    if user.coins < item.price:
        raise HTTPException(status_code=409, detail="Insufficient coins")
    user.coins -= item.price
    db.add(UserInventory(user_id=user.id, item_id=item.id))
    await db.commit()
    return {"code": item.code, "name": item.name, "coins": user.coins}


@router.post("/reports")
async def report_user(payload: ReportCreate, db: AsyncSession = Depends(get_db),
                     user: User = Depends(get_current_user)):
    target = await db.get(User, payload.reported_user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    db.add(UserReport(reporter_id=user.id, reported_id=target.id, reason=payload.reason))
    await db.commit()
    return {"status": "submitted"}


async def require_admin(db: AsyncSession, user: User) -> None:
    role = await db.scalar(select(AdminRole).where(AdminRole.user_id == user.id))
    if not role:
        raise HTTPException(status_code=403, detail="Admin role required")


@router.get("/admin/stats")
async def admin_stats(db: AsyncSession = Depends(get_db),
                      user: User = Depends(get_current_user)):
    await require_admin(db, user)
    users = await db.scalar(select(func.count(User.id)))
    rooms = await db.scalar(select(func.count(Room.id)))
    reports = await db.scalar(
        select(func.count(UserReport.id)).where(UserReport.status == "open")
    )
    return {"users": users or 0, "rooms": rooms or 0, "open_reports": reports or 0}


@router.post("/admin/users/{telegram_id}/ban")
async def admin_ban(telegram_id: int, payload: BanCreate,
                    db: AsyncSession = Depends(get_db),
                    user: User = Depends(get_current_user)):
    await require_admin(db, user)
    target = await db.scalar(select(User).where(User.telegram_id == telegram_id))
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    existing = await db.scalar(select(UserBan).where(UserBan.user_id == target.id))
    if existing:
        existing.active = True
        existing.reason = payload.reason
    else:
        db.add(UserBan(user_id=target.id, reason=payload.reason,
                       banned_by_id=user.id, active=True))
    db.add(AuditLog(actor_user_id=user.id, action="ban_user",
                    target_type="user", target_id=str(target.id), details=payload.reason))
    await db.commit()
    return {"status": "banned", "telegram_id": telegram_id}


@router.get("/rooms/{code}/extra")
async def get_extra_game(code: str, db: AsyncSession = Depends(get_db),
                         user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(ExtraGameMatch).where(ExtraGameMatch.room_code == room.code))
    if not match:
        match = await create_extra_match(db, room)
    return {
        "room_code": match.room_code,
        "game_type": match.game_type,
        "state": json.loads(match.state_json),
        "current_player_id": match.current_player_id,
        "status": match.status,
        "winner_user_id": match.winner_user_id,
    }


@router.post("/rooms/{code}/extra/action")
async def extra_game_action(code: str, payload: ExtraGameAction,
                            db: AsyncSession = Depends(get_db),
                            user: User = Depends(get_current_user)):
    room = await get_room(db, code.upper())
    match = await db.scalar(select(ExtraGameMatch).where(ExtraGameMatch.room_code == room.code))
    if not match:
        match = await create_extra_match(db, room)
    match = await apply_action(db, match, user.id, payload.action)
    await manager.broadcast(code.upper(), {
        "type": "extra_game_update",
        "game_type": match.game_type,
        "state": json.loads(match.state_json),
        "current_player_id": match.current_player_id,
        "status": match.status,
        "winner_user_id": match.winner_user_id,
    })
    return {
        "room_code": match.room_code,
        "game_type": match.game_type,
        "state": json.loads(match.state_json),
        "current_player_id": match.current_player_id,
        "status": match.status,
        "winner_user_id": match.winner_user_id,
    }
