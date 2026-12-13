import json
import random
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ExtraGameMatch, Room


SUPPORTED = {
    "uno", "ludo", "domino", "connect4", "xo", "checkers",
    "backgammon", "cards", "memory", "racing", "trivia",
}


def initial_state(game_type: str) -> dict:
    if game_type == "xo":
        return {"board": [None] * 9}
    if game_type == "connect4":
        return {"board": [[None for _ in range(7)] for _ in range(6)]}
    if game_type == "memory":
        cards = list(range(8)) * 2
        random.shuffle(cards)
        return {"cards": cards, "revealed": [], "matched": []}
    if game_type == "uno":
        colors = ["red", "yellow", "green", "blue"]
        return {"deck": [(random.choice(colors), random.randint(0, 9)) for _ in range(40)],
                "discard": None}
    if game_type == "ludo":
        return {"pieces": [0, 0, 0, 0], "dice": None}
    if game_type == "domino":
        return {"tiles": [{"a": i, "b": j} for i in range(7) for j in range(i, 7)], "chain": []}
    if game_type == "checkers":
        board = [[None for _ in range(8)] for _ in range(8)]
        for row in range(3):
            for column in range(8):
                if (row + column) % 2:
                    board[row][column] = "black"
        for row in range(5, 8):
            for column in range(8):
                if (row + column) % 2:
                    board[row][column] = "white"
        return {"board": board}
    if game_type == "backgammon":
        return {"dice": [1, 1], "points": [0] * 24}
    if game_type == "cards":
        deck = [f"{rank}-{suit}" for suit in ["clubs", "diamonds", "hearts", "spades"]
                for rank in ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]]
        random.shuffle(deck)
        return {"deck": deck, "hands": {}, "table": []}
    if game_type == "racing":
        return {"positions": {}, "lane": 1, "finished": []}
    if game_type == "trivia":
        return {"question": "ما عاصمة فرنسا؟", "answer": "باريس", "answered": []}
    return {}


async def create_extra_match(db: AsyncSession, room: Room) -> ExtraGameMatch:
    if room.game_type not in SUPPORTED:
        raise HTTPException(status_code=400, detail="Unsupported extra game")
    existing = await db.scalar(select(ExtraGameMatch).where(ExtraGameMatch.room_code == room.code))
    if existing:
        return existing
    players = [member.user_id for member in room.members]
    if len(players) < 2:
        raise HTTPException(status_code=409, detail="Extra games need at least two players")
    match = ExtraGameMatch(
        room_code=room.code,
        game_type=room.game_type,
        state_json=json.dumps({
            **initial_state(room.game_type),
            "player_ids": players,
        }),
        current_player_id=players[0],
    )
    db.add(match)
    await db.commit()
    await db.refresh(match)
    return match


def win_xo(board: list, symbol: str) -> bool:
    lines = [
        [0, 1, 2], [3, 4, 5], [6, 7, 8],
        [0, 3, 6], [1, 4, 7], [2, 5, 8],
        [0, 4, 8], [2, 4, 6],
    ]
    return any(all(board[index] == symbol for index in line) for line in lines)


def win_connect4(board: list[list], symbol: str) -> bool:
    for row in range(6):
        for column in range(7):
            for dr, dc in ((1, 0), (0, 1), (1, 1), (1, -1)):
                cells = [(row + dr * step, column + dc * step) for step in range(4)]
                if all(0 <= r < 6 and 0 <= c < 7 and board[r][c] == symbol for r, c in cells):
                    return True
    return False


async def apply_action(db: AsyncSession, match: ExtraGameMatch, user_id: int,
                       action: dict) -> ExtraGameMatch:
    if match.status != "playing":
        raise HTTPException(status_code=409, detail="Game is finished")
    if match.current_player_id != user_id:
        raise HTTPException(status_code=403, detail="It is not your turn")

    state = json.loads(match.state_json)
    game = match.game_type
    symbol = action.get("symbol", "X")
    if game in {"xo", "connect4"}:
        player_ids = state.get("player_ids", [])
        if player_ids:
            position = player_ids.index(match.current_player_id) if match.current_player_id in player_ids else 0
            symbol = "X" if position == 0 else "O"

    if game == "xo":
        index = action.get("index")
        if not isinstance(index, int) or not 0 <= index < 9:
            raise HTTPException(status_code=400, detail="Invalid board index")
        if state["board"][index] is not None:
            raise HTTPException(status_code=400, detail="Square is occupied")
        state["board"][index] = symbol
        if win_xo(state["board"], symbol):
            match.status = "finished"
            match.winner_user_id = user_id
    elif game == "connect4":
        column = action.get("column")
        if not isinstance(column, int) or not 0 <= column < 7:
            raise HTTPException(status_code=400, detail="Invalid column")
        open_rows = [row for row in range(5, -1, -1) if state["board"][row][column] is None]
        if not open_rows:
            raise HTTPException(status_code=400, detail="Column is full")
        state["board"][open_rows[0]][column] = symbol
        if win_connect4(state["board"], symbol):
            match.status = "finished"
            match.winner_user_id = user_id
    elif game == "ludo":
        state["dice"] = random.randint(1, 6)
        piece = action.get("piece", 0)
        if isinstance(piece, int) and 0 <= piece < 4:
            state["pieces"][piece] = min(40, state["pieces"][piece] + state["dice"])
            if all(position >= 40 for position in state["pieces"]):
                match.status = "finished"
                match.winner_user_id = user_id
    elif game == "racing":
        positions = state["positions"]
        positions[str(user_id)] = positions.get(str(user_id), 0) + random.randint(1, 3)
        if positions[str(user_id)] >= 30:
            match.status = "finished"
            match.winner_user_id = user_id
    elif game == "memory":
        card_index = action.get("index")
        if not isinstance(card_index, int) or not 0 <= card_index < len(state["cards"]):
            raise HTTPException(status_code=400, detail="Invalid card index")
        state["revealed"].append(card_index)
        if len(state["revealed"]) == 2:
            first, second = state["revealed"]
            if state["cards"][first] == state["cards"][second]:
                state["matched"].extend(state["revealed"])
            state["revealed"] = []
        if len(state["matched"]) == len(state["cards"]):
            match.status = "finished"
            match.winner_user_id = user_id
    elif game == "uno":
        deck = state["deck"]
        if deck:
            state["discard"] = deck.pop(random.randrange(len(deck)))
    elif game == "domino":
        tile = action.get("tile")
        if isinstance(tile, dict) and {"a", "b"} <= tile.keys():
            state["chain"].append(tile)
    elif game == "checkers":
        state["last_action"] = action
    elif game == "backgammon":
        state["dice"] = [random.randint(1, 6), random.randint(1, 6)]
    elif game == "cards":
        card = action.get("card")
        if card:
            state["table"].append(card)
    elif game == "trivia":
        answer = str(action.get("answer", "")).strip()
        if answer.lower() in {"باريس", "paris"}:
            match.status = "finished"
            match.winner_user_id = user_id

    match.state_json = json.dumps(state)
    player_ids = state.get("player_ids", [])
    if player_ids:
        index = player_ids.index(match.current_player_id) if match.current_player_id in player_ids else 0
        match.current_player_id = player_ids[(index + 1) % len(player_ids)]
    await db.commit()
    await db.refresh(match)
    return match
