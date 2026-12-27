# KAI CPM — Вэб хувилбар (Vercel)

Telegram ботын үйлчилгээг вэб сайт болгосон хувилбар. Хэрэглэгч CPM имэйл/нууц үгээрээ нэвтэрч,
coin багц авч (Wire-ээр төлөөд автоматаар нэмэгдэнэ), үйлчилгээнүүдийг ашиглана. Админ хуудсаар үнэ, багц, key удирдана.

## Юу багтсан
- `/` — нэвтрэх, аккаунтын мэдээлэл, 🪙 Coin багц (9 багц), ⚙️ Үйлчилгээ, 🔑 Key идэвхжүүлэх
- `/admin` — үйлчилгээний үнэ, coin багцын үнэ/хэмжээ, key үүсгэх/устгах, захиалга, хэрэглэгч (үнэгүй/хаах)
- Төлбөр: Wire hosted checkout. Төлбөрийг сервер Wire API-аар шалгана (хөтөч дээрх дүгнэлтэд найдахгүй) + Wire webhook
- Төлсөн үйлчилгээ алдаатай дууссан бол эрх **автоматаар буцна**
- Coin нэмэх алдаа гарвал төлбөр "paid" төлөвтэй үлдэж, "Дахин оролдох" товч (хэрэглэгч эсвэл админ) coin-г **давхар нэмэхгүйгээр** дуусгана

## Одоогоор ороогүй (урт ажиллагаатай тул Vercel-ийн хугацаанд багтахгүй)
Unlock Cars, Clone Account, CPM2 King Rank. Эдгээрийг Termux ботод хэвээр үлдээнэ.

## 1. Өгөгдлийн сан (үнэгүй)
Supabase эсвэл Neon дээр PostgreSQL үүсгээд connection string-ийг (`postgresql://...`) аваарай.
Хүснэгтүүд анх ажиллахад өөрөө үүснэ. Supabase-ийн **pooler** хаяг ашиглаж болно.

## 2. Vercel
1. Энэ хавтсыг GitHub repository-д оруулна (`.env` оруулахгүй).
2. Vercel → Add New → Project → repository-гоо сонгоно (Root Directory = энэ хавтас).
3. Environment Variables (`.env.example` харна уу):
   `APP_SECRET`, `ADMIN_PASSWORD`, `DATABASE_URL`, `PUBLIC_BASE_URL` (https://танай-домэйн), `WIRE_API_KEY`, `WIRE_WEBHOOK_SECRET`
   Нэмэлт: `ADMIN_EMAILS` — таны CPM имэйл (бүх үйлчилгээг үнэгүй ашиглана).
4. Deploy. Дараа нь `PUBLIC_BASE_URL`-г жинхэнэ домэйнтэй тааруулаад redeploy хийнэ.

## 3. Wire webhook (заавал биш, гэхдээ зөвлөж байна)
Wire dashboard → webhook URL: `https://ТАНАЙ-ДОМЭЙН/webhooks/wire`, secret-ийг `WIRE_WEBHOOK_SECRET` болгоно.
Webhook байхгүй ч сайт төлбөрийг өөрөө шалгана (хэрэглэгч сайтаа нээлттэй байх үед).

## 4. Эхний туршилт
1. `/admin`-д нэвтэрч, үйлчилгээний үнэ тохируулна.
2. Өөрийн CPM аккаунтаар нэвтэрч, хамгийн бага багц (4,500₮) авч coin орж байгааг шалгана.
3. Wire-ийн бодит API-тай одоо болтол **туршаагүй** — эхлээд бага дүнгээр шалгаарай.

## Аюулгүй байдал
- CPM нууц үг `APP_SECRET`-ээс гаргасан түлхүүрээр шифрлэгдэж хадгалагдана. `APP_SECRET`-ийг сольвол хуучин нэвтрэлтүүд хүчингүй болно (хэрэглэгч дахин нэвтэрнэ).
- API key, DB нууц үг, Telegram токеныг GitHub-д оруулахгүй, чатад бүү илгээ.
- Хэрэглэгчийн CPM нууц үгийг цуглуулдаг тул нууцлалын тухай тэмдэглэл сайтад байлгахыг зөвлөе.
- `cpm_engine.py` нь таны `kadircpm.py`-ийн CPM хэсгийг хуулсан (Telegram/токенгүй). Токен хадгалалтыг `webnuker.py` дарна.

## Нууц мэдээлэл (Environment variables)
Код болон GitHub-д **нууц утга бичихгүй**. Бүгдийг Vercel → Project → Settings → Environment Variables дээр оруулна (Production, Preview хоёуланд).

| Нэр | Тайлбар |
|---|---|
| `APP_SECRET` | 32+ тэмдэгт санамсаргүй мөр. Session болон CPM нууц үгийн шифрлэлтэд хэрэглэгдэнэ. **Хэзээ ч солихгүй** (сольбол хадгалсан нууц үгс уншигдахаа болино) |
| `ADMIN_PASSWORD` | Админ нууц үг (10+ тэмдэгт) |
| `DATABASE_URL` | PostgreSQL холболтын URL |
| `PUBLIC_BASE_URL` | https://танай-домэйн |
| `CPM1_FIREBASE_API_KEY` | CPM1 Firebase API key |
| `CPM2_FIREBASE_API_KEY` | CPM2 Firebase API key |
| `CPM2_OG_API_KEY` | CPM2 rating service key |
| `CPM2_KEY_ADD`, `CPM2_IV_ADD` | CPM2 шифрлэлтийн нэмэлт утгууд |
| `WIRE_API_KEY`, `WIRE_WEBHOOK_SECRET` | Wire төлбөр |
| `QPAY_USERNAME`, `QPAY_PASSWORD`, `QPAY_INVOICE_CODE` | QPay (заавал биш) |
| `BOT_TOKEN`, `ADMIN_IDS` | Telegram bot (заавал биш) |

- Дутуу variable байвал Vercel Logs-д `Missing environment variables` гэж бичигдэж, Admin хуудсанд улбар шар анхааруулга гарна (зөвхөн нэр, утга биш).
- Env variable өөрчилсний дараа **Redeploy** хийнэ.
- Commit хийхийн өмнө `python check_secrets.py` ажиллуулж, нууц утга үлдсэн эсэхийг шалгана.
- `.env` файл `.gitignore`-д орсон. Локал дээр `.env.example`-г `.env` болгон хуулж утгыг нь бөглөнө.
