"""Add games, social, and administration tables.

Revision ID: 002_games_social
Revises: 001_initial
"""
from alembic import op
import sqlalchemy as sa

revision = "002_games_social"
down_revision = "001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "extra_game_matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_code", sa.String(12), nullable=False),
        sa.Column("game_type", sa.String(50), nullable=False),
        sa.Column("state_json", sa.Text(), nullable=False),
        sa.Column("current_player_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="playing"),
        sa.Column("winner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.UniqueConstraint("room_code", name="uq_extra_room"),
    )
    op.create_index("ix_extra_game_matches_room_code", "extra_game_matches", ["room_code"], unique=True)
    op.create_index("ix_extra_game_matches_game_type", "extra_game_matches", ["game_type"])

    op.create_table(
        "chess_matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_code", sa.String(12), nullable=False),
        sa.Column("white_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("black_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fen", sa.Text(), nullable=False),
        sa.Column("pgn", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(30), nullable=False, server_default="playing"),
        sa.Column("winner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("white_time_ms", sa.Integer(), nullable=False, server_default="300000"),
        sa.Column("black_time_ms", sa.Integer(), nullable=False, server_default="300000"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("room_code", name="uq_chess_room"),
    )
    op.create_index("ix_chess_matches_room_code", "chess_matches", ["room_code"], unique=True)
    op.create_index("ix_chess_matches_status", "chess_matches", ["status"])

    op.create_table(
        "werewolf_matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_code", sa.String(12), nullable=False),
        sa.Column("phase", sa.String(20), nullable=False, server_default="night"),
        sa.Column("round", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("roles_json", sa.Text(), nullable=False),
        sa.Column("alive_json", sa.Text(), nullable=False),
        sa.Column("night_actions_json", sa.Text(), nullable=False),
        sa.Column("votes_json", sa.Text(), nullable=False),
        sa.Column("event_log_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="playing"),
        sa.Column("winner_team", sa.String(20), nullable=True),
        sa.UniqueConstraint("room_code", name="uq_werewolf_room"),
    )
    op.create_index("ix_werewolf_matches_room_code", "werewolf_matches", ["room_code"], unique=True)

    op.create_table(
        "billiards_matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_code", sa.String(12), nullable=False),
        sa.Column("player_one_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("player_two_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("current_player_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("balls_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="playing"),
        sa.Column("winner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.UniqueConstraint("room_code", name="uq_billiards_room"),
    )
    op.create_index("ix_billiards_matches_room_code", "billiards_matches", ["room_code"], unique=True)

    op.create_table(
        "friendships",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("requester_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("addressee_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("requester_id", "addressee_id", name="uq_friendship_pair"),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.String(500), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_code", sa.String(12), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "achievements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.String(300), nullable=False),
        sa.Column("reward_coins", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "user_achievements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("achievement_id", sa.Integer(), sa.ForeignKey("achievements.id", ondelete="CASCADE"), nullable=False),
        sa.Column("earned_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),
    )
    op.create_table(
        "shop_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
    )
    op.create_table(
        "user_inventory",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_id", sa.Integer(), sa.ForeignKey("shop_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("purchased_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "item_id", name="uq_user_item"),
    )
    op.create_table(
        "admin_roles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(30), nullable=False, server_default="moderator"),
        sa.UniqueConstraint("user_id", name="uq_admin_user"),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(50), nullable=False),
        sa.Column("target_id", sa.String(100), nullable=False),
        sa.Column("details", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "user_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reporter_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reported_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "user_bans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("banned_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", name="uq_ban_user"),
    )


def downgrade() -> None:
    for table in [
        "user_bans", "user_reports", "audit_logs", "admin_roles", "user_inventory",
        "shop_items", "user_achievements", "achievements", "chat_messages", "notifications", "friendships",
        "billiards_matches", "werewolf_matches", "chess_matches",
        "extra_game_matches",
    ]:
        op.drop_table(table)
