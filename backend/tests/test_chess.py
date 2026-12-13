import chess
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.models import ChessMatch
from app.services.chess_service import make_chess_move


@pytest_asyncio.fixture
async def chess_db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_chess_legal_move_and_turn(chess_db_session):
    match = ChessMatch(
        room_code="TEST123",
        white_user_id=1,
        black_user_id=2,
        fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    )
    chess_db_session.add(match)
    await chess_db_session.commit()

    updated = await make_chess_move(
        chess_db_session, match, user_id=1,
        from_square="e2", to_square="e4", promotion=None,
    )
    board = chess.Board(updated.fen)
    assert board.piece_at(chess.E4).symbol() == "P"


@pytest.mark.asyncio
async def test_chess_rejects_move_for_wrong_player(chess_db_session):
    from fastapi import HTTPException

    match = ChessMatch(
        room_code="TEST456",
        white_user_id=1,
        black_user_id=2,
        fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    )
    chess_db_session.add(match)
    await chess_db_session.commit()

    with pytest.raises(HTTPException) as exc:
        await make_chess_move(
            chess_db_session, match, user_id=2,
            from_square="e7", to_square="e5", promotion=None,
        )
    assert exc.value.status_code == 403
