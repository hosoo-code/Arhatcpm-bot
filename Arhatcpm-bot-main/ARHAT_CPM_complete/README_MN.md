# ARHAT CPM — Vercel + Supabase PostgreSQL + Wire.mn/QPay

## Багцад багтсан
- Flask дэлгүүр, Admin panel, Wire hosted checkout болон signed webhook
- Төлбөр баталгаажсаны дараа нэг захиалгад нэг хугацаагүй KEY олгоно
- Telegram ID-тай холбосон KEY activation adapter
- PostgreSQL (Supabase) — Website болон Bot нэг DATABASE_URL ашиглана
- Vercel Python Function entrypoint (`api/index.py`, `vercel.json`)

## 1. Supabase
1. Supabase дээр project үүсгэнэ.
2. Project Settings → Database → Connection string → URI-г хуулна.
3. URI доторх `[YOUR-PASSWORD]`-ийг project-ийн database password-аар солино.
4. Энэ URI-г `DATABASE_URL` нэрээр Vercel болон Bot hosting-ийн Environment Variables-д ижил утгаар тохируулна.
5. Код анх ажиллахдаа шаардлагатай хүснэгтүүдийг үүсгэнэ.

## 2. Vercel deploy
1. Энэ хавтсыг GitHub repository-д push хийнэ.
2. Vercel → Add New → Project → GitHub repository сонгоно.
3. Root Directory-г `ARHAT_CPM_complete` (repository дотор энэ хавтас хэвээр байвал) болгоно; хэрэв файлуудыг root-д байрлуулсан бол `.` хэвээр үлдээнэ.
4. Python runtime-ийг `requirements.txt` болон `api/index.py`-оос автоматаар танина.
5. Environment Variables-д `DATABASE_URL`, `APP_SECRET`, `ADMIN_PASSWORD`, `BOT_TOKEN`, `BOT_USERNAME`, `PUBLIC_BASE_URL`, `WIRE_API_KEY`, `WIRE_WEBHOOK_SECRET` нэмнэ.
6. `PUBLIC_BASE_URL`-ийг Vercel-ийн HTTPS домэйнтэй яг тааруулна.

## 3. Telegram bot hosting
Telegram bot нь тасралтгүй ажилладаг процесс тул Vercel Function дээр bot polling ажиллуулахгүй. Bot-ийг үргэлж асаалттай Python worker дэмждэг hosting дээр байрлуулна. Тэнд `DATABASE_URL`-ийг Vercel-тэй яг ижил Supabase URI болгоно. `bot_access_adapter.py`-г bot кодод холбохдоо өмнөх `patch_bot.py` зааврыг дагана.

## 4. Wire/QPay
Wire dashboard дээр QPay connector-ийг эрх бүхий merchant account-аар идэвхжүүлж, webhook URL-ийг `https://YOUR_DOMAIN/webhooks/wire` гэж бүртгэнэ. Үүссэн webhook secret-ийг `WIRE_WEBHOOK_SECRET` болгон хадгална. Эхлээд test орчинд шалгана.

## Чухал
- Database password, API key, Bot token-ийг GitHub руу commit хийхгүй, чатанд явуулахгүй.
- Supabase-ийн transaction pooler ашиглавал URI-г Supabase-ийн санал болгосон pooler connection string-ээр ав; session шаардлагатай үед direct connection боломжтой эсэхийг шалга.
- Database schema init нь хүснэгт үүсгэнэ; хуучин SQLite мэдээллийг автоматаар импортлохгүй.
- Bot hosting, Supabase, Wire merchant, домэйн тохиргоо хийгдээгүй тул бодит төлбөр end-to-end туршигдаагүй.
- Merchant KYC/DAN болон гэрээний ажлыг насанд хүрсэн эрх бүхий эзэмшигч гүйцэтгэнэ.


## 5. Telegram Bot-ийг Vercel Webhook-оор ажиллуулах
Энэ хувилбар нь хуучин polling bot-ийг импортлохгүй. Vercel дээр зөвхөн `/start`, `/help`, `/key KEY` команд болон Supabase store-key activation ажиллана. Хуучин `kadircpm.py`-ийн account-operation функцуудыг энэ webhook-д оруулаагүй.

Vercel Environment Variables-д `BOT_TOKEN`, `DATABASE_URL`, `TELEGRAM_WEBHOOK_SECRET` тохируулж дахин deploy хийнэ. Дараа нь HTTPS домэйнээ ашиглан webhook-ийг нэг удаа бүртгэнэ:

```bash
curl -X POST "https://api.telegram.org/bot< BOT_TOKEN >/setWebhook" \
  -d "url=https://YOUR_DOMAIN/api/telegram/webhook" \
  -d "secret_token=YOUR_TELEGRAM_WEBHOOK_SECRET"
```
`< BOT_TOKEN >` болон secret-ийг жишээ утгаар биш өөрийн Environment Variables-ийн бодит утгаар орлуулна. Token-оо чат эсвэл GitHub-д бүү оруул.

Тэмдэглэл: Telegram-д KEY идэвхжүүлэлт хийгдэнэ; энэ нь хуучин CPM tool-ийн бүх командыг Vercel-д шилжүүлсэн гэсэн үг биш.
