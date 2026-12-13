import chess
import chess.pgn
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChessMatch, Room


START_FEN = chess.STARTING_FEN


def board_response(match: ChessMatch) -> dict:
    board = chess.Board(match.fen)
    turn = "white" if board.turn == chess.WHITE else "black"
    return {
        "room_code": match.room_code,
        "white_user_id": match.white_user_id,
        "black_user_id": match.black_user_id,
        "fen": match.fen,
        "pgn": match.pgn,
        "status": match.status,
        "winner_user_id": match.winner_user_id,
        "legal_moves": [move.uci() for move in board.legal_moves],
        "check": board.is_check(),
        "checkmate": board.is_checkmate(),
        "stalemate": board.is_stalemate(),
        "turn": turn,
    }


async def create_chess_match(db: AsyncSession, room: Room) -> ChessMatch:
    existing = await db.scalar(select(ChessMatch).where(ChessMatch.room_code == room.code))
    if existing:
        return existing
    players = sorted(room.members, key=lambda member: member.id)
    if len(players) < 2:
        raise HTTPException(status_code=409, detail="A chess match requires two players")
    match = ChessMatch(
        room_code=room.code,
        white_user_id=players[0].user_id,
        black_user_id=players[1].user_id,
        fen=START_FEN,
    )
    db.add(match)
    await db.commit()
    await db.refresh(match)
    return match


async def make_chess_move(db: AsyncSession, match: ChessMatch, user_id: int,
                          from_square: str, to_square: str, promotion: str | None) -> ChessMatch:
    if match.status != "playing":
        raise HTTPException(status_code=409, detail="Match is already finished")
    board = chess.Board(match.fen)
    expected_user_id = match.white_user_id if board.turn == chess.WHITE else match.black_user_id
    if expected_user_id != user_id:
        raise HTTPException(status_code=403, detail="It is not your turn")

    try:
        source = chess.parse_square(from_square)
        target = chess.parse_square(to_square)
        move = chess.Move(source, target)
        if promotion:
            move.promotion = {"q": chess.QUEEN, "r": chess.ROOK, "b": chess.BISHOP, "n": chess.KNIGHT}[promotion]
    except (KeyError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid chess move")

    if move not in board.legal_moves:
        raise HTTPException(status_code=400, detail="Illegal chess move")
    board.push(move)
    match.fen = board.fen()
    match.pgn = ((match.pgn + " ") if match.pgn else "") + move.uci()

    if board.is_checkmate():
        match.status = "checkmate"
        match.winner_user_id = expected_user_id
    elif board.is_stalemate():
        match.status = "stalemate"
    elif board.is_insufficient_material():
        match.status = "draw"
    elif board.is_seventyfive_moves():
        match.status = "draw"
    elif board.is_fivefold_repetition():
        match.status = "draw"

    await db.commit()
    await db.refresh(match)
    return match
