import json
import random
from collections import Counter

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Room, WerewolfMatch


ROLES = ["wolf", "wolf", "doctor", "seer", "guard", "witch", "hunter", "villager"]


def json_load(value: str, default):
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def match_response(match: WerewolfMatch, viewer_user_id: int) -> dict:
    roles = json_load(match.roles_json, {})
    alive = json_load(match.alive_json, [])
    response = {
        "room_code": match.room_code,
        "phase": match.phase,
        "round": match.round,
        "alive": alive,
        "status": match.status,
        "winner_team": match.winner_team,
        "event_log": json_load(match.event_log_json, []),
        "your_role": roles.get(str(viewer_user_id)),
        "votes_count": len(json_load(match.votes_json, {})),
    }
    if roles.get(str(viewer_user_id)) != "wolf":
        response["wolf_ids"] = []
    else:
        response["wolf_ids"] = [
            int(user_id) for user_id, role in roles.items() if role == "wolf"
        ]
    return response


async def create_werewolf_match(db: AsyncSession, room: Room) -> WerewolfMatch:
    existing = await db.scalar(select(WerewolfMatch).where(WerewolfMatch.room_code == room.code))
    if existing:
        return existing
    player_ids = [member.user_id for member in room.members]
    if len(player_ids) < 6:
        raise HTTPException(status_code=409, detail="Werewolf needs at least 6 players")
    roles = (ROLES[:]) + ["villager"] * max(0, len(player_ids) - len(ROLES))
    roles = roles[:len(player_ids)]
    random.shuffle(roles)
    role_map = {str(player_id): role for player_id, role in zip(player_ids, roles)}
    match = WerewolfMatch(
        room_code=room.code,
        roles_json=json.dumps(role_map),
        alive_json=json.dumps(player_ids),
        night_actions_json="{}",
        votes_json="{}",
        event_log_json=json.dumps(["The night begins"]),
    )
    db.add(match)
    await db.commit()
    await db.refresh(match)
    return match


async def werewolf_action(db: AsyncSession, match: WerewolfMatch, user_id: int,
                          target_user_id: int) -> WerewolfMatch:
    if match.status != "playing" or match.phase != "night":
        raise HTTPException(status_code=409, detail="Night actions are not available")
    roles = json_load(match.roles_json, {})
    alive = json_load(match.alive_json, [])
    role = roles.get(str(user_id))
    if user_id not in alive or target_user_id not in alive:
        raise HTTPException(status_code=409, detail="Only living players can act")
    if role not in {"wolf", "doctor", "seer", "guard", "witch", "hunter"}:
        raise HTTPException(status_code=403, detail="Your role cannot perform this night action")
    actions = json_load(match.night_actions_json, {})
    actions[str(user_id)] = {"role": role, "target": target_user_id}
    match.night_actions_json = json.dumps(actions)
    await db.commit()
    await db.refresh(match)
    return match


async def werewolf_vote(db: AsyncSession, match: WerewolfMatch, user_id: int,
                        target_user_id: int) -> WerewolfMatch:
    if match.status != "playing" or match.phase != "day":
        raise HTTPException(status_code=409, detail="Voting is only available during the day")
    alive = json_load(match.alive_json, [])
    if user_id not in alive or target_user_id not in alive:
        raise HTTPException(status_code=409, detail="Only living players can vote")
    votes = json_load(match.votes_json, {})
    votes[str(user_id)] = target_user_id
    match.votes_json = json.dumps(votes)
    await db.commit()
    await db.refresh(match)
    return match


async def advance_werewolf_phase(db: AsyncSession, match: WerewolfMatch) -> WerewolfMatch:
    alive = json_load(match.alive_json, [])
    roles = json_load(match.roles_json, {})
    events = json_load(match.event_log_json, [])

    if match.phase == "night":
        actions = json_load(match.night_actions_json, {})
        wolf_targets = [action["target"] for action in actions.values()
                        if action["role"] == "wolf"]
        eliminated = Counter(wolf_targets).most_common(1)[0][0] if wolf_targets else None
        protected = {action["target"] for action in actions.values()
                     if action["role"] in {"doctor", "guard"}}
        if eliminated in protected:
            eliminated = None
        if eliminated is not None:
            alive = [user_id for user_id in alive if user_id != eliminated]
            events.append(f"Player {eliminated} was eliminated at night")
        match.phase = "day"
        match.night_actions_json = "{}"
        match.votes_json = "{}"
    else:
        votes = json_load(match.votes_json, {})
        if votes:
            target_counts = Counter(votes.values())
            eliminated = target_counts.most_common(1)[0][0]
            alive = [user_id for user_id in alive if user_id != eliminated]
            events.append(f"Player {eliminated} was eliminated by vote")
        match.phase = "night"
        match.round += 1
        match.votes_json = "{}"
        match.night_actions_json = "{}"

    wolf_count = sum(roles.get(str(user_id)) == "wolf" for user_id in alive)
    villager_count = len(alive) - wolf_count
    if wolf_count == 0:
        match.status = "finished"
        match.winner_team = "villagers"
    elif wolf_count >= villager_count:
        match.status = "finished"
        match.winner_team = "wolves"

    match.alive_json = json.dumps(alive)
    match.event_log_json = json.dumps(events[-50:])
    await db.commit()
    await db.refresh(match)
    return match
