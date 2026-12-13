from pydantic import BaseModel, Field


class TelegramLogin(BaseModel):
    init_data: str = Field(min_length=1)


class DevLogin(BaseModel):
    telegram_id: int = Field(gt=0)
    first_name: str = Field(default="Local Player", min_length=1, max_length=100)
    username: str | None = None


class UserResponse(BaseModel):
    id: int
    telegram_id: int
    first_name: str
    username: str | None
    photo_url: str | None
    coins: int
    xp: int
    level: int
    games_played: int
    wins: int
    losses: int

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    game_type: str = Field(default="werewolf", pattern="^[a-zA-Z0-9_-]{1,50}$")
    max_players: int = Field(default=10, ge=2, le=20)
    is_private: bool = False


class RoomMemberResponse(BaseModel):
    user: UserResponse
    ready: bool

    model_config = {"from_attributes": True}


class RoomResponse(BaseModel):
    id: int
    code: str
    name: str
    game_type: str
    max_players: int
    is_private: bool
    status: str
    owner_id: int
    members: list[RoomMemberResponse] = []

    model_config = {"from_attributes": True}


class ChessMove(BaseModel):
    from_square: str = Field(pattern="^[a-h][1-8]$")
    to_square: str = Field(pattern="^[a-h][1-8]$")
    promotion: str | None = Field(default=None, pattern="^[qrbn]$")


class ChessMatchResponse(BaseModel):
    room_code: str
    white_user_id: int
    black_user_id: int
    fen: str
    pgn: str
    status: str
    winner_user_id: int | None
    legal_moves: list[str]
    check: bool
    checkmate: bool
    stalemate: bool
    turn: str


class WerewolfAction(BaseModel):
    target_user_id: int


class WerewolfVote(BaseModel):
    target_user_id: int


class BilliardsStrike(BaseModel):
    angle: float = Field(ge=-6.283185307179586, le=6.283185307179586)
    power: float = Field(ge=1, le=100)


class FriendRequestCreate(BaseModel):
    user_id: int = Field(gt=0)


class ChatMessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class ReportCreate(BaseModel):
    reported_user_id: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=500)


class BanCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ExtraGameAction(BaseModel):
    action: dict = Field(default_factory=dict)
