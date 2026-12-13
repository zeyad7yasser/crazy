# GameZone

منصة ألعاب اجتماعية داخل Telegram مبنية على FastAPI وAiogram وReact.

## الحالة الحالية

تم تنفيذ المرحلة الأولى فعلياً:

- إنشاء Bot وFastAPI وواجهة Mini App عربية RTL.
- تحقق خادم Telegram initData وتسجيل دخول تطويري محلي.
- حساب موحد وبيانات رصيد/XP/نتائج.
- إنشاء الغرف والظهور في القائمة والانضمام وتغيير الجاهزية وبدء المباراة.
- WebSocket لتحديث الغرف.
- SQLite للتشغيل المحلي وPostgreSQL عبر Docker للإنتاج.
- اختبارات تسجيل الدخول والغرف.
- تنفيذ المرحلة الثانية للبوت:
  - إنشاء الغرف من الأوامر العربية.
  - الصراحة والجرأة والألغاز والاختبارات النصية.
  - محفظة وحساب بنكي وتحويل وإيداع وسحب ومكافآت.
  - طلبات الزواج وقبولها ورفضها والطلاق وعرض الشريك.
  - مكافآت لعبة نصية ومنع الفوز المتكرر لنهاية الجلسة.
- تنفيذ نواة المراحل الثالثة والخامسة والاجتماعية والإدارية:
  - محرك شطرنج حقيقي باستخدام python-chess والتحقق من النقلات على الخادم.
  - مراحل الذئب الليل والنهار، الأدوار، التصويت، والشروط الأساسية للفوز.
  - محرك بلياردو ثنائي الأبعاد وحالة الكرات والتحقق من الدور على الخادم.
  - الصداقة والإشعارات ومحادثة الغرف والمتجر والإنجازات.
  - الإبلاغ والحظر والأدوار الإدارية وسجل التدقيق.
- نواة الألعاب الإضافية: UNO وLudo وDomino وConnect Four وXO وCheckers وBackgammon وCards وMemory وRacing وTrivia.
- أصول SVG أصلية مرفقة لقطع الشطرنج وبطاقات أدوار الذئب.

الملفات والصوتيات والأصول الرسومية المرخصة لا تُستورد تلقائياً؛ يجب إضافة الأصول المرخصة قبل الإنتاج.

## المتطلبات

- Python 3.12+
- Node.js 22+
- Docker Desktop (اختياري)
- حساب Telegram

## التشغيل على Windows

افتح PowerShell داخل مجلد المشروع:

```powershell
copy .env.example .env
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
cd frontend
npm install
npm run build
npm run dev
```

في terminal منفصل شغّل Backend من جذر المشروع:

```powershell
$env:PYTHONPATH="backend"
uvicorn app.main:app --reload --port 8000
```

افتح `http://localhost:5173`.

تشغيل البوت محلياً:

```powershell
$env:BOT_TOKEN="ضع_التوكن_هنا"
$env:PUBLIC_MINI_APP_URL="https://اسم-النطاق-العام"
python bot/main.py
```

لا تضع التوكن داخل Git أو الكود. ضع قيمته فقط في `.env` عند استخدام Docker.

## تشغيل Docker

```powershell
copy .env.example .env
docker compose up --build
```

الخدمات:

- Mini App: `http://localhost:5173`
- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- PostgreSQL: `localhost:5432`
- Redis: `localhost:6379`

## إعداد البوت في BotFather

1. أرسل `/newbot` واتبع التعليمات.
2. احفظ Bot Token في `.env` داخل `BOT_TOKEN`.
3. أرسل `/setdomain` واختر البوت وحدد نطاق HTTPS للـ Mini App.
4. أرسل `/setprivacy` واختر `Disable` إذا كانت الألعاب الكتابية العربية في الجروبات تحتاج قراءة كل الرسائل.
   إعادة تفعيل `Enable` ترجع البوت للوضع الذي لا يرى فيه إلا الأوامر والإشارات حسب سياسته.
5. يمكنك استخدام `/setinline` و`/setcommands` حسب الحاجة.

تثبيت أوامر البوت الاختياري:

```text
start - فتح GameZone
help - التعليمات
```

ربط زر `/start` بصفحة Mini App يتم عبر الزر داخل كود البوت الذي يحدد `web_app.url`.
يجب أن يكون رابط Mini App HTTPS في Telegram الحقيقي.

## المصادقة

في Telegram، ترسل الواجهة `Telegram.WebApp.initData` إلى `/api/auth/telegram`.
السيرفر يعيد حساب WebAppData HMAC ويثبته ضد BOT_TOKEN، ويتحقق من auth_date، ثم ينشئ JWT داخلي.

لا تثق أبداً بـ Telegram user id القادم من واجهة المتصفح مباشرة.
تعطيل `DEV_AUTH=false` عند التشغيل العام.

## قاعدة البيانات

تشغيل Migrations:

```powershell
$env:PYTHONPATH="backend"
alembic upgrade head
```

التشغيل المحلي يستخدم SQLite افتراضياً. PostgreSQL مدعوم بتغيير:

```env
DATABASE_URL=postgresql+asyncpg://gamezone:gamezone@localhost:5432/gamezone
```

## الاختبارات

```powershell
$env:PYTHONPATH="backend"
pytest -q backend/tests
cd frontend
npm run build
```

## تشغيل البنية الكاملة بصيغة Docker

بعد إعداد `.env`، شغّل PostgreSQL وRedis والـBackend والواجهة والبوت:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f backend bot
```

لا تشغّل البوت في الإنتاج ما لم تضع `BOT_TOKEN` حقيقيًا في `.env`.
لربط Mini App، استخدم `PUBLIC_MINI_APP_URL=https://your-domain.example`.
يجب أن يستخدم النطاق شهادة HTTPS صالحة، ولا تستخدم `http://localhost` داخل Telegram الحقيقي.

## Telegram للانتقال للإنتاج

- أنشئ البوت بـ BotFather باستخدام `/newbot`.
- ضع التوكن في `BOT_TOKEN` فقط ولا تضعه في Git أو واجهات البرمجة.
- عرّف HTTPS domain للبوت عبر `/setdomain`.
- عطّل Group Privacy عبر `/setprivacy` ثم `Disable` فقط إذا كان البوت يحتاج قراءة الرسائل العربية في الجروبات.
- استخدم أزرار `WebAppInfo` للـMini App وروابط الدعوة المخصصة لكل غرفة.
- Telegram لا يسمح بزر عائم دائم داخل محادثات خارج Mini App؛ استخدم أزرارًا وInline Buttons رسمية.

## النسخ الاحتياطي

```powershell
python scripts/backup_postgres.py
```

يشغّل السكربت `pg_dump` داخل حاوية PostgreSQL وينتج ملف `.dump` تاريخيًا في مجلد المشروع.

## Telegram Web limitations

Telegram لا يسمح بزر عائم دائم فوق محادثات التطبيق الخارجة عن واجهته.
لذلك تستخدم المناقشة داخل شات Telegram أزرار inline ورسائل وروابط Mini App الرسمية، بينما الزر العائم يعمل داخل Mini App نفسه فقط.
