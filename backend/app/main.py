from contextlib import asynccontextmanager
import time
from collections import defaultdict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import settings
from app.database import engine
from app.database import Base
from app.database import SessionLocal
from app.models import Achievement, ShopItem
from sqlalchemy import select
from app.websocket.routes import router as websocket_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with SessionLocal() as db:
        for code, name, category, price in [
            ("avatar_frame_gold", "إطار ذهبي", "avatar", 500),
            ("chess_neon", "شطرنج نيون", "chess", 800),
            ("pool_classic", "طاولة كلاسيك", "billiards", 650),
        ]:
            if not await db.scalar(select(ShopItem).where(ShopItem.code == code)):
                db.add(ShopItem(code=code, name=name, category=category, price=price))
        for code, name, description, reward in [
            ("first_win", "أول فوز", "اربح مباراتك الأولى", 100),
            ("social_5", "اجتماعي", "أضف خمسة أصدقاء", 200),
        ]:
            if not await db.scalar(select(Achievement).where(Achievement.code == code)):
                db.add(Achievement(code=code, name=name, description=description,
                                   reward_coins=reward))
        await db.commit()
    yield
    await engine.dispose()


app = FastAPI(title="GameZone API", version="0.1.0", lifespan=lifespan)
rate_windows: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/auth/dev"):
        return await call_next(request)
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    events = [timestamp for timestamp in rate_windows[client_ip] if now - timestamp < 60]
    events.append(now)
    rate_windows[client_ip] = events
    if len(events) > 180:
        return JSONResponse(status_code=429, content={"detail": "Too many requests"})
    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix="/api")
app.include_router(websocket_router)
