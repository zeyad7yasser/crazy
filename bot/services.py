import secrets
import string
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    BankAccount,
    BankTransaction,
    Marriage,
    MarriageProposal,
    Room,
    RoomMember,
    User,
)


async def ensure_user(db: AsyncSession, telegram_id: int, first_name: str,
                      username: str | None = None) -> User:
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if user:
        user.first_name = first_name
        user.username = username
        await db.commit()
        return user
    user = User(telegram_id=telegram_id, first_name=first_name, username=username)
    db.add(user)
    await db.flush()
    account = BankAccount(
        user_id=user.id,
        account_number="GZ" + secrets.choice(string.digits) + "".join(
            secrets.choice(string.digits) for _ in range(9)
        ),
        bank_balance=0,
    )
    db.add(account)
    await db.commit()
    await db.refresh(user)
    return user


async def ensure_bank_account(db: AsyncSession, user: User) -> BankAccount:
    account = await db.scalar(select(BankAccount).where(BankAccount.user_id == user.id))
    if account:
        return account
    account = BankAccount(
        user_id=user.id,
        account_number="GZ" + "".join(secrets.choice(string.digits) for _ in range(10)),
        bank_balance=0,
    )
    db.add(account)
    await db.commit()
    await db.refresh(account)
    return account


async def add_transaction(db: AsyncSession, user: User, amount: int,
                          kind: str, description: str) -> None:
    db.add(BankTransaction(
        user_id=user.id,
        amount=amount,
        kind=kind,
        description=description,
    ))
    await db.commit()


async def create_room(db: AsyncSession, owner: User, game_type: str,
                      name: str, max_players: int = 10) -> Room:
    code = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
    while await db.scalar(select(Room.id).where(Room.code == code)):
        code = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
    room = Room(code=code, name=name, game_type=game_type,
                owner_id=owner.id, max_players=max_players)
    db.add(room)
    await db.flush()
    db.add(RoomMember(room_id=room.id, user_id=owner.id, ready=False))
    await db.commit()
    result = await db.execute(
        select(Room).where(Room.id == room.id).options(
            selectinload(Room.members).selectinload(RoomMember.user)
        )
    )
    return result.scalar_one()


async def find_active_marriage(db: AsyncSession, user_id: int) -> Marriage | None:
    return await db.scalar(
        select(Marriage).where(
            Marriage.status == "active",
            ((Marriage.first_user_id == user_id) | (Marriage.second_user_id == user_id)),
        )
    )


async def create_marriage_proposal(db: AsyncSession, requester_id: int,
                                   target_id: int) -> MarriageProposal:
    await db.execute(
        update(MarriageProposal)
        .where(MarriageProposal.requester_id == requester_id,
               MarriageProposal.target_id == target_id,
               MarriageProposal.status == "pending")
        .values(status="expired")
    )
    proposal = MarriageProposal(requester_id=requester_id, target_id=target_id)
    db.add(proposal)
    await db.commit()
    await db.refresh(proposal)
    return proposal
