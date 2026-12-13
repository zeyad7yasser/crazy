import asyncio

from app.database import Base, SessionLocal, engine
from app.models import Achievement, ShopItem
from sqlalchemy import select


async def seed() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with SessionLocal() as db:
        items = [
            ShopItem(code="avatar_frame_gold", name="إطار ذهبي", category="avatar", price=500),
            ShopItem(code="chess_neon", name="شطرنج نيون", category="chess", price=800),
            ShopItem(code="pool_classic", name="طاولة كلاسيك", category="billiards", price=650),
        ]
        achievements = [
            Achievement(code="first_win", name="أول فوز", description="اربح مباراتك الأولى", reward_coins=100),
            Achievement(code="social_5", name="اجتماعي", description="أضف خمسة أصدقاء", reward_coins=200),
        ]
        for item in items:
            if not await db.scalar(select(ShopItem).where(ShopItem.code == item.code)):
                db.add(item)
        for achievement in achievements:
            if not await db.scalar(select(Achievement).where(Achievement.code == achievement.code)):
                db.add(achievement)
        await db.commit()


if __name__ == "__main__":
    asyncio.run(seed())
