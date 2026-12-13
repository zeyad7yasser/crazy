import asyncio
import os
import random
import re
import unicodedata
from datetime import datetime, timezone
from typing import Any

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.database import Base, engine
from app.models import (
    BankAccount,
    BankTransaction,
    Marriage,
    MarriageProposal,
    User,
)
from bot.database import SessionLocal
from bot.services import (
    add_transaction,
    create_marriage_proposal,
    create_room,
    ensure_bank_account,
    ensure_user,
    find_active_marriage,
)


BOT_TOKEN = os.getenv("BOT_TOKEN", "")
MINI_APP_URL = os.getenv("PUBLIC_MINI_APP_URL", "http://localhost:5173")
dp = Dispatcher()
game_sessions: dict[int, dict[str, Any]] = {}

TRUTH = [
    "ما أكثر قرار تتمنى لو غيرته؟",
    "من هو الشخص الذي تثق به أكثر؟",
    "ما أغرب موقف تعرضت له؟",
    "ما السمة التي تحبها في أصدقائك؟",
]
DARE = [
    "أرسل أغرب إيموجي تعرفه.",
    "اعمل مثلًا من اختيار المجموعة.",
    "تكلم بدون توقف لمدة 10 ثوانٍ.",
    "اكتب شيئًا لطيفًا لشخص في الجروب.",
]
IMAGE_QUESTIONS = [
    ("ما الحيوان الظاهر؟", "أسد", ["lion"]),
    ("ما اسم الفاكهة الظاهرة؟", "تفاح", ["apple"]),
    ("ما العلم الظاهر؟", "مصر", ["egypt"]),
]
PUZZLES = [
    ("كم يساوي 8 × 7؟", "56", ["ستة وخمسون"]),
    ("ما عاصمة فرنسا؟", "باريس", ["paris"]),
]
WORD_POOL = ["تفاحة", "مدرسة", "قمر", "مكتبة", "جامعة"]


def game_keyboard(room_code: str | None = None) -> InlineKeyboardMarkup:
    url = MINI_APP_URL
    if room_code:
        url = f"{MINI_APP_URL}/?room={room_code}"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="فتح GameZone", web_app=WebAppInfo(url=url)),
    ]])


def normalize_answer(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^\w\u0600-\u06ff]+", "", text, flags=re.UNICODE)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return text.strip()


async def get_bot_user(message: Message) -> User:
    async with SessionLocal() as db:
        user = await ensure_user(
            db,
            message.from_user.id,
            message.from_user.first_name,
            message.from_user.username,
        )
        return user


async def cancel_session_after(chat_id: int, seconds: int) -> None:
    await asyncio.sleep(seconds)
    session = game_sessions.get(chat_id)
    if session and not session.get("answered"):
        session["answered"] = True


@dp.message(CommandStart())
async def start(message: Message):
    args = (message.text or "").split(maxsplit=1)
    room_code = args[1].strip().upper() if len(args) > 1 else None
    await get_bot_user(message)
    if room_code:
        await message.answer(
            f"تم العثور على دعوة الغرفة `{room_code}`.",
            reply_markup=game_keyboard(room_code),
            parse_mode="Markdown",
        )
    else:
        await message.answer(
            "مرحباً بك في GameZone.\nافتح التطبيق، أو اكتب المساعدة لمعرفة أوامر الجروبات.",
            reply_markup=game_keyboard(),
        )


@dp.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "الأوامر السريعة:\n"
        "شطرنج / ذئب / صور / صراحة / جرأة\n"
        "فكك / جمع / ترتيب / أسرع / عكس / حساب / لغز / أعلام / عاصمة / إيموجي\n"
        "بنك / رصيدي / راتب / يومية / إيداع / سحب / تحويل / هدية\n"
        "زوجني / قبول / رفض / طلاق / زوجتي / زوجي / زواجي / هدية",
        reply_markup=game_keyboard(),
    )


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"شطرنج", "chess"}))
async def chess_room(message: Message):
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        room = await create_room(db, user, "chess", "غرفة الشطرنج")
    await message.answer(
        f"♟ تم إنشاء غرفة الشطرنج!\nصاحب الغرفة: {message.from_user.first_name}\n"
        f"عدد اللاعبين: 1/{room.max_players}\nكود الغرفة: `{room.code}`",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="انضم للغرفة",
                                 web_app=WebAppInfo(url=f"{MINI_APP_URL}/?room={room.code}")),
        ]]),
        parse_mode="Markdown",
    )


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"ذئب", "werewolf"}))
async def werewolf_room(message: Message):
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        room = await create_room(db, user, "werewolf", "غرفة الذئب")
    await message.answer(
        f"🐺 تم إنشاء غرفة الذئب!\nصاحب الغرفة: {message.from_user.first_name}\n"
        f"عدد اللاعبين: 1/{room.max_players}\nكود الغرفة: `{room.code}`",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="انضم للغرفة",
                                 web_app=WebAppInfo(url=f"{MINI_APP_URL}/?room={room.code}")),
        ]]),
        parse_mode="Markdown",
    )


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"صور", "صوره"}))
async def image_game(message: Message):
    prompt, answer, alternatives = random.choice(IMAGE_QUESTIONS)
    chat_id = message.chat.id
    game_sessions[chat_id] = {
        "kind": "image",
        "answer": [answer, *alternatives],
        "answered": False,
        "solo_user_id": message.from_user.id,
        "reward": 250,
    }
    await message.answer(
        f"🖼️ {prompt}\n⏳ لديك 30 ثانية للإجابة.\n💰 الجائزة: 250 عملة.",
    )
    asyncio.create_task(cancel_session_after(chat_id, 30))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) == "صراحه"))
async def truth(message: Message):
    await message.answer("🎤 سؤال الصراحة:\n" + random.choice(TRUTH))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) == "جراه"))
async def dare(message: Message):
    await message.answer("🎯 تحدي آمن:\n" + random.choice(DARE))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"فكك", "جمع", "ترتيب"}))
async def word_scramble(message: Message):
    word = random.choice(WORD_POOL)
    shuffled = "".join(random.sample(word, len(word)))
    while shuffled == word and len(word) > 1:
        shuffled = "".join(random.sample(word, len(word)))
    chat_id = message.chat.id
    game_sessions[chat_id] = {
        "kind": "word",
        "answer": [word],
        "answered": False,
        "reward": 150,
    }
    await message.answer(f"🔤 رتّب الحروف لتكوين كلمة:\n`{shuffled}`\n⏳ لديك 30 ثانية.")
    asyncio.create_task(cancel_session_after(chat_id, 30))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"حساب", "لغز"}))
async def puzzle(message: Message):
    prompt, answer, alternatives = random.choice(PUZZLES)
    chat_id = message.chat.id
    game_sessions[chat_id] = {
        "kind": "puzzle",
        "answer": [answer, *alternatives],
        "answered": False,
        "reward": 200,
    }
    await message.answer(f"🧠 {prompt}\n⏳ لديك 30 ثانية للإجابة.")
    asyncio.create_task(cancel_session_after(chat_id, 30))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"اعلام", "عاصمه"}))
async def quiz(message: Message):
    is_flag = normalize_answer(message.text or "") == "اعلام"
    prompt = "ما اسم الدولة علمها يُمثل مصر؟" if is_flag else "ما عاصمة مصر؟"
    answer = "مصر" if is_flag else "القاهره"
    chat_id = message.chat.id
    game_sessions[chat_id] = {
        "kind": "quiz",
        "answer": [answer, "egypt"],
        "answered": False,
        "reward": 200,
    }
    await message.answer(f"🌍 {prompt}\n⏳ لديك 20 ثانية.")
    asyncio.create_task(cancel_session_after(chat_id, 20))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"صح غلط", "اختيارات", "اكمل"}))
async def quick_quiz(message: Message):
    kind = normalize_answer(message.text or "")
    if kind == "صح غلط":
        prompt, answer = "هل الماء يتبخر عند التسخين؟", "صح"
    elif kind == "اختيارات":
        prompt, answer = "اختر عاصمة اليابان:\n1- سيول\n2- طوكيو\n3- بكين", "طوكيو"
    else:
        prompt, answer = "أكمل المثل: العلم في الصغر كالنقش على...", "الحجر"
    chat_id = message.chat.id
    game_sessions[chat_id] = {"kind": "quiz", "answer": [answer], "answered": False, "reward": 100}
    await message.answer(f"❓ {prompt}\n⏳ لديك 20 ثانية.")
    asyncio.create_task(cancel_session_after(chat_id, 20))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"عكس", "اسرع", "ايموجي", "تحدي"}))
async def word_or_emoji_challenge(message: Message):
    word = random.choice(WORD_POOL)
    kind = normalize_answer(message.text or "")
    if kind == "عكس":
        prompt = f"اكتب كلمة بالعكس: {word[::-1]}"
    elif kind == "اسرع":
        prompt = f"اكتب الكلمة قبل انتهاء الوقت: {word}"
    elif kind == "ايموجي":
        prompt = "🐾🐯 ما الحيوان؟"
        word = "نمر"
    else:
        prompt = "تحدي سريع: اكتب الجملة «أنا أستحق المكافأة»"
        word = "انا استحق المكافاه"
    chat_id = message.chat.id
    game_sessions[chat_id] = {
        "kind": "word",
        "answer": [word],
        "answered": False,
        "reward": 150,
    }
    await message.answer(f"⚡ {prompt}\n⏳ لديك 20 ثانية.")
    asyncio.create_task(cancel_session_after(chat_id, 20))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"كت", "كلمه"}))
async def discussion(message: Message):
    await message.answer("💬 سؤال النقاش:\n" + random.choice([
        "ما هي أكثر عادة إيجابية تريد اكتسابها؟",
        "ما الشيء الذي يجعلك سعيداً؟",
        "لو أمكنك السفر لأي مكان، أين تذهب؟",
    ]))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"بنك", "رصيدي", "حسابي"}))
async def bank_balance(message: Message):
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        account = await ensure_bank_account(db, user)
    await message.answer(
        f"🏦 حسابك: `{account.account_number}`\n"
        f"💰 المحفظة: {user.coins}\n🏦 البنك: {account.bank_balance}\n"
        f"📈 الأرباح: {account.total_earnings}",
        parse_mode="Markdown",
    )


@dp.message(F.text.func(lambda text: text and normalize_answer(text) == "انشاء حساب"))
async def create_bank(message: Message):
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        account = await ensure_bank_account(db, user)
    await message.answer(f"✅ تم إنشاء حسابك البنكي رقم `{account.account_number}`.", parse_mode="Markdown")


async def add_salary(message: Message, amount: int, kind: str):
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        account = await ensure_bank_account(db, user)
        now = datetime.now(timezone.utc)
        last = account.last_salary_at
        if last and (now - last).total_seconds() < 24 * 60 * 60:
            remaining = int(24 * 60 * 60 - (now - last).total_seconds())
            await message.answer(f"انتظر {remaining // 3600} ساعة و{(remaining % 3600) // 60} دقيقة.")
            return
        user.coins += amount
        account.total_earnings += amount
        account.last_salary_at = now
        await db.commit()
        await add_transaction(db, user, amount, kind, "مكافأة مالية")
    await message.answer(f"💰 تمت إضافة {amount} عملة إلى محفظتك.")


@dp.message(F.text.func(lambda text: text and normalize_answer(text) == "راتب"))
async def salary(message: Message):
    await add_salary(message, 500, "salary")


@dp.message(F.text.func(lambda text: text and normalize_answer(text) == "يوميه"))
async def daily(message: Message):
    await add_salary(message, 250, "daily")


@dp.message(F.text.startswith("إيداع"))
@dp.message(F.text.startswith("ايداع"))
async def deposit(message: Message):
    match = re.search(r"(\d+)", message.text or "")
    if not match:
        await message.answer("استخدم: إيداع 500")
        return
    amount = int(match.group(1))
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        account = await ensure_bank_account(db, user)
        if amount <= 0 or user.coins < amount:
            await message.answer("الرصيد غير كافٍ.")
            return
        user.coins -= amount
        account.bank_balance += amount
        await db.commit()
        await add_transaction(db, user, amount, "deposit", "إيداع في البنك")
    await message.answer(f"تم إيداع {amount} عملة.")


@dp.message(F.text.startswith("سحب"))
async def withdraw(message: Message):
    match = re.search(r"(\d+)", message.text or "")
    if not match:
        await message.answer("استخدم: سحب 500")
        return
    amount = int(match.group(1))
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        account = await ensure_bank_account(db, user)
        if amount <= 0 or account.bank_balance < amount:
            await message.answer("الرصيد البنكي غير كافٍ.")
            return
        account.bank_balance -= amount
        user.coins += amount
        await db.commit()
        await add_transaction(db, user, amount, "withdraw", "سحب من البنك")
    await message.answer(f"تم سحب {amount} عملة.")


@dp.message(F.text.func(lambda text: text and normalize_answer(text).startswith("تحويل")))
async def transfer(message: Message):
    numbers = re.findall(r"\d+", message.text or "")
    if len(numbers) < 1:
        await message.answer("استخدم الرد على رسالة الشخص وكتابة: تحويل 500")
        return
    amount = int(numbers[0])
    target = message.reply_to_message.from_user if message.reply_to_message else None
    if not target:
        await message.answer("رد على رسالة الشخص الذي تريد التحويل إليه.")
        return
    async with SessionLocal() as db:
        sender = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                   message.from_user.username)
        receiver = await ensure_user(db, target.id, target.first_name, target.username)
        if amount <= 0 or sender.coins < amount:
            await message.answer("الرصيد غير كافٍ.")
            return
        sender.coins -= amount
        receiver.coins += amount
        await db.commit()
        await add_transaction(db, sender, -amount, "transfer", f"تحويل إلى {target.first_name}")
        await add_transaction(db, receiver, amount, "transfer", f"تحويل من {message.from_user.first_name}")
    await message.answer(f"تم تحويل {amount} عملة إلى {target.first_name}.")


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"زوجني", "زواج"}))
async def propose(message: Message):
    target = message.reply_to_message.from_user if message.reply_to_message else None
    if not target:
        await message.answer("رد على رسالة الشخص الذي تريد الزواج منه.")
        return
    if target.id == message.from_user.id:
        await message.answer("لا يمكنك إرسال طلب لنفسك.")
        return
    async with SessionLocal() as db:
        requester = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                      message.from_user.username)
        receiver = await ensure_user(db, target.id, target.first_name, target.username)
        if await find_active_marriage(db, requester.id) or await find_active_marriage(db, receiver.id):
            await message.answer("أحد الطرفين مرتبط بزواج افتراضي بالفعل.")
            return
        proposal = await create_marriage_proposal(db, requester.id, receiver.id)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="قبول", callback_data=f"marriage_accept:{proposal.id}"),
        InlineKeyboardButton(text="رفض", callback_data=f"marriage_reject:{proposal.id}"),
    ]])
    await message.answer(
        f"💍 طلب زواج افتراضي\n{message.from_user.first_name} 💞 {target.first_name}",
        reply_markup=keyboard,
    )


@dp.callback_query(F.data.startswith("marriage_"))
async def marriage_callback(callback: CallbackQuery):
    if not callback.data:
        return
    action, proposal_id_text = callback.data.rsplit(":", 1)
    proposal_id = int(proposal_id_text)
    async with SessionLocal() as db:
        proposal = await db.get(MarriageProposal, proposal_id)
        if not proposal or proposal.status != "pending":
            await callback.answer("انتهى هذا الطلب.", show_alert=True)
            return
        requester = await db.get(User, proposal.requester_id)
        target = await db.get(User, proposal.target_id)
        if callback.from_user.id != target.telegram_id:
            await callback.answer("هذا الطلب مخصص للطرف الآخر.", show_alert=True)
            return
        if action == "marriage_accept":
            first_id, second_id = sorted((proposal.requester_id, proposal.target_id))
            try:
                db.add(Marriage(first_user_id=first_id, second_user_id=second_id, status="active"))
                proposal.status = "accepted"
                await db.commit()
                await callback.answer("تم الزواج.")
                await callback.message.edit_text(
                    f"💍 تم الزواج افتراضياً بين {requester.first_name} و{target.first_name}."
                )
            except IntegrityError:
                await db.rollback()
                await callback.answer("حدث تعارض في بيانات الزواج.", show_alert=True)
        else:
            proposal.status = "rejected"
            await db.commit()
            await callback.answer("تم رفض الطلب.")
            await callback.message.edit_text("تم رفض طلب الزواج.")


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"طلاق", "فك الزواج"}))
async def divorce(message: Message):
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        marriage = await find_active_marriage(db, user.id)
        if not marriage:
            await message.answer("أنت لست مرتبطاً بزواج افتراضي.")
            return
        marriage.status = "ended"
        marriage.ended_at = datetime.now(timezone.utc)
        await db.commit()
    await message.answer("تم إنهاء الزواج الافتراضي.")


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"زوجتي", "زوجي", "زواجي"}))
async def marriage_info(message: Message):
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        marriage = await find_active_marriage(db, user.id)
        if not marriage:
            await message.answer("لست مرتبطاً بزواج افتراضي.")
            return
        partner_id = marriage.second_user_id if marriage.first_user_id == user.id else marriage.first_user_id
        partner = await db.get(User, partner_id)
    await message.answer(f"💞 شريكك الافتراضي: {partner.first_name}")


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"سجل العمليات", "سجل"}))
async def transaction_history(message: Message):
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        result = await db.execute(
            select(BankTransaction)
            .where(BankTransaction.user_id == user.id)
            .order_by(BankTransaction.created_at.desc())
            .limit(10)
        )
        transactions = list(result.scalars())
    if not transactions:
        await message.answer("لا توجد عمليات مسجلة بعد.")
        return
    lines = [f"{'+' if tx.amount >= 0 else ''}{tx.amount} — {tx.description}" for tx in transactions]
    await message.answer("📜 آخر العمليات:\n" + "\n".join(lines))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"توب الأغنياء", "توب اغنياء"}))
async def rich_top(message: Message):
    async with SessionLocal() as db:
        result = await db.execute(select(User).order_by(User.coins.desc()).limit(10))
        users = list(result.scalars())
    if not users:
        await message.answer("لا توجد قائمة بعد.")
        return
    lines = [f"{index}. {user.first_name} — {user.coins} عملة"
             for index, user in enumerate(users, start=1)]
    await message.answer("🏆 توب الأغنياء:\n" + "\n".join(lines))


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"توب المتزوجين", "توب متزوجين"}))
async def married_top(message: Message):
    async with SessionLocal() as db:
        result = await db.execute(select(Marriage).where(Marriage.status == "active").limit(20))
        marriages = list(result.scalars())
        names = []
        for marriage in marriages:
            first = await db.get(User, marriage.first_user_id)
            second = await db.get(User, marriage.second_user_id)
            names.append(f"💞 {first.first_name} & {second.first_name}")
    if names:
        await message.answer("💍 توب المتزوجين:\n" + "\n".join(names))
    else:
        await message.answer("لا توجد زيجات نشطة بعد.")


@dp.message(F.text.func(lambda text: text and normalize_answer(text) in {"حظ", "حظي"}))
async def lucky(message: Message):
    reward = random.choice([50, 100, 150, 250])
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        user.coins += reward
        await db.commit()
        await add_transaction(db, user, reward, "luck", "مكافأة الحظ")
    await message.answer(f"🍀 حظك اليومي: حصلت على {reward} عملة.")


@dp.message(F.text.func(lambda text: text and normalize_answer(text).startswith("استثمار")))
async def invest(message: Message):
    numbers = re.findall(r"\d+", message.text or "")
    amount = int(numbers[0]) if numbers else 100
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        if amount <= 0 or user.coins < amount:
            await message.answer("الرصيد غير كافٍ للاستثمار.")
            return
        profit = round(amount * random.choice([0.1, 0.2, 0.25]))
        user.coins += profit
        await db.commit()
        await add_transaction(db, user, profit, "investment", "عائد استثمار")
    await message.answer(f"📈 عائد استثمارك: +{profit} عملة.")


@dp.message(F.text.func(lambda text: text and normalize_answer(text).startswith("هدية")))
async def gift(message: Message):
    target = message.reply_to_message.from_user if message.reply_to_message else None
    numbers = re.findall(r"\d+", message.text or "")
    if not target or not numbers:
        await message.answer("رد على رسالة الشخص واكتب: هدية 100")
        return
    amount = int(numbers[0])
    async with SessionLocal() as db:
        sender = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                   message.from_user.username)
        receiver = await ensure_user(db, target.id, target.first_name, target.username)
        if amount <= 0 or sender.coins < amount:
            await message.answer("الرصيد غير كافٍ.")
            return
        sender.coins -= amount
        receiver.coins += amount
        await db.commit()
        await add_transaction(db, sender, -amount, "gift", f"هدية إلى {target.first_name}")
        await add_transaction(db, receiver, amount, "gift", f"هدية من {message.from_user.first_name}")
    await message.answer(f"🎁 تم إرسال هدية بقيمة {amount} إلى {target.first_name}.")


@dp.message(F.text.func(lambda text: bool(text)))
async def game_answers(message: Message):
    session = game_sessions.get(message.chat.id)
    if not session or session.get("answered"):
        return
    if session.get("solo_user_id") and session["solo_user_id"] != message.from_user.id:
        return
    supplied = normalize_answer(message.text or "")
    answers = [normalize_answer(answer) for answer in session["answer"]]
    if supplied not in answers:
        return
    session["answered"] = True
    async with SessionLocal() as db:
        user = await ensure_user(db, message.from_user.id, message.from_user.first_name,
                                 message.from_user.username)
        reward = session["reward"]
        user.coins += reward
        user.xp += 20
        await db.commit()
        await add_transaction(db, user, reward, "game_reward", "مكافأة لعبة كتابية")
    await message.answer(f"✅ إجابة صحيحة يا {message.from_user.first_name}!\n💰 فزت بـ {reward} عملة.")


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is required")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    bot = Bot(token=BOT_TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
