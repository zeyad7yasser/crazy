import json
import math
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BilliardsMatch, Room

TABLE_W, TABLE_H = 800, 400
BALL_R = 10
POCKETS = [(0, 0), (TABLE_W / 2, 0), (TABLE_W, 0),
           (0, TABLE_H), (TABLE_W / 2, TABLE_H), (TABLE_W, TABLE_H)]


def initial_balls() -> list[dict]:
    balls = [{"id": 0, "x": 220, "y": TABLE_H / 2, "vx": 0, "vy": 0, "pocketed": False}]
    start_x, start_y = 560, TABLE_H / 2
    number = 1
    for row in range(5):
        for column in range(row + 1):
            balls.append({
                "id": number,
                "x": start_x + row * 18,
                "y": start_y + (column - row / 2) * 20,
                "vx": 0,
                "vy": 0,
                "pocketed": False,
            })
            number += 1
            if number == 16:
                break
        if number == 16:
            break
    return balls


def simulate_step(balls: list[dict]) -> bool:
    pocketed = False
    for ball in balls:
        if ball["pocketed"]:
            continue
        ball["x"] += ball["vx"]
        ball["y"] += ball["vy"]
        ball["vx"] *= 0.985
        ball["vy"] *= 0.985
        if abs(ball["vx"]) < 0.02:
            ball["vx"] = 0
        if abs(ball["vy"]) < 0.02:
            ball["vy"] = 0

        if ball["x"] - BALL_R < 0:
            ball["x"] = BALL_R
            ball["vx"] = -ball["vx"]
        if ball["x"] + BALL_R > TABLE_W:
            ball["x"] = TABLE_W - BALL_R
            ball["vx"] = -ball["vx"]
        if ball["y"] - BALL_R < 0:
            ball["y"] = BALL_R
            ball["vy"] = -ball["vy"]
        if ball["y"] + BALL_R > TABLE_H:
            ball["y"] = TABLE_H - BALL_R
            ball["vy"] = -ball["vy"]

        for pocket_x, pocket_y in POCKETS:
            if math.hypot(ball["x"] - pocket_x, ball["y"] - pocket_y) < 24:
                ball["pocketed"] = True
                ball["vx"] = 0
                ball["vy"] = 0
                pocketed = True

    for first_index, first in enumerate(balls):
        if first["pocketed"]:
            continue
        for second in balls[first_index + 1:]:
            if second["pocketed"]:
                continue
            dx, dy = second["x"] - first["x"], second["y"] - first["y"]
            distance = math.hypot(dx, dy)
            if distance == 0 or distance >= BALL_R * 2:
                continue
            nx, ny = dx / distance, dy / distance
            overlap = BALL_R * 2 - distance
            first["x"] -= nx * overlap / 2
            first["y"] -= ny * overlap / 2
            second["x"] += nx * overlap / 2
            second["y"] += ny * overlap / 2
            relative = (second["vx"] - first["vx"]) * nx + (second["vy"] - first["vy"]) * ny
            first["vx"] += relative * nx
            first["vy"] += relative * ny
            second["vx"] -= relative * nx
            second["vy"] -= relative * ny
    return pocketed


async def create_billiards_match(db: AsyncSession, room: Room) -> BilliardsMatch:
    existing = await db.scalar(select(BilliardsMatch).where(BilliardsMatch.room_code == room.code))
    if existing:
        return existing
    players = [member.user_id for member in room.members]
    if len(players) < 2:
        raise HTTPException(status_code=409, detail="Billiards needs two players")
    match = BilliardsMatch(
        room_code=room.code,
        player_one_id=players[0],
        player_two_id=players[1],
        current_player_id=players[0],
        balls_json=json.dumps(initial_balls()),
    )
    db.add(match)
    await db.commit()
    await db.refresh(match)
    return match


async def make_billiards_strike(db: AsyncSession, match: BilliardsMatch,
                                user_id: int, angle: float, power: float) -> BilliardsMatch:
    if match.status != "playing":
        raise HTTPException(status_code=409, detail="Match is finished")
    if match.current_player_id != user_id:
        raise HTTPException(status_code=403, detail="It is not your turn")
    balls = json.loads(match.balls_json)
    cue = next((ball for ball in balls if ball["id"] == 0 and not ball["pocketed"]), None)
    if cue is None:
        cue = next((ball for ball in balls if ball["id"] == 0), None)
        if cue:
            cue["pocketed"] = False
            cue["x"], cue["y"] = 220, TABLE_H / 2
    if not cue:
        raise HTTPException(status_code=409, detail="Cue ball is unavailable")

    speed = power / 4
    cue["vx"] = math.cos(angle) * speed
    cue["vy"] = math.sin(angle) * speed

    pocketed_ids = set()
    for _ in range(600):
        pocketed_now = simulate_step(balls)
        if pocketed_now:
            pocketed_ids.update(ball["id"] for ball in balls if ball["pocketed"])
        if all(ball["vx"] == 0 and ball["vy"] == 0 for ball in balls if not ball["pocketed"]):
            break

    other_player = (match.player_two_id if match.current_player_id == match.player_one_id
                    else match.player_one_id)
    foul = 0 in pocketed_ids
    if foul:
        cue = next((ball for ball in balls if ball["id"] == 0), None)
        if cue:
            cue["pocketed"] = False
            cue["x"], cue["y"] = 220, TABLE_H / 2

    if 8 in pocketed_ids:
        match.status = "finished"
        match.winner_user_id = None if foul else match.current_player_id

    if foul or not any(ball_id in pocketed_ids for ball_id in range(1, 8)):
        match.current_player_id = other_player

    match.balls_json = json.dumps(balls)
    await db.commit()
    await db.refresh(match)
    return match
