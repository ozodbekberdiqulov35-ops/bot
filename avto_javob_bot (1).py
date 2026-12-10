"""
Telegram + Instagram avto-javob boti (AI kalitsiz, kalit so'zlarga asoslangan).

Kerakli muhit o'zgaruvchilari:
    TELEGRAM_TOKEN   - BotFather tokeni
    IG_VERIFY_TOKEN  - istalgan so'z (Instagram uchun)
    IG_PAGE_TOKEN    - Instagram page access token (Instagram uchun)

Javoblarni o'zgartirish uchun pastdagi QOIDALAR ro'yxatini tahrirlang.
"""
import os
import httpx
from fastapi import FastAPI, HTTPException, Query, Request

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
IG_PAGE_TOKEN = os.environ.get("IG_PAGE_TOKEN", "")
IG_VERIFY_TOKEN = os.environ.get("IG_VERIFY_TOKEN", "")

# ====== SHU YERNI O'ZINGIZGA MOSLAB O'ZGARTIRING ======
# Har bir qoida: (kalit so'zlar ro'yxati, javob)
# Xabarda kalit so'zlardan biri uchrasa, javob yuboriladi.
QOIDALAR = [
    (["salom", "assalom", "hello", "привет", "здравствуйте"],
     "Assalomu alaykum! Xush kelibsiz. Savolingizni yozing."),
    (["narx", "qancha", "necha pul", "цена", "сколько", "price"],
     "Narxlar: Atirgul buketi 250 000 so'm, Tulpan buketi 180 000 so'm."),
    (["manzil", "qayerda", "adres", "адрес", "где", "location"],
     "Manzil: Toshkent, Chilonzor 5."),
    (["ish vaqti", "soat", "ochiq", "часы", "работаете", "open"],
     "Ish vaqti: har kuni 09:00 dan 20:00 gacha."),
    (["yetkaz", "dostavka", "доставка", "delivery"],
     "Yetkazib berish: shahar bo'ylab 30 000 so'm, 2 soat ichida."),
    (["telefon", "raqam", "aloqa", "номер", "phone"],
     "Telefon: +998 90 000 00 00"),
]
STANDART_JAVOB = (
    "Xabaringiz uchun rahmat! Operatorimiz tez orada siz bilan bog'lanadi."
)
# =====================================================

app = FastAPI()


def javob_top(matn: str) -> str:
    t = matn.lower()
    for kalitlar, javob in QOIDALAR:
        if any(k in t for k in kalitlar):
            return javob
    return STANDART_JAVOB


# ---------------- Telegram ----------------
@app.post("/telegram")
async def telegram_webhook(request: Request):
    update = await request.json()
    msg = update.get("message") or {}
    text = msg.get("text")
    chat_id = (msg.get("chat") or {}).get("id")
    if not text or not chat_id:
        return {"ok": True}

    async with httpx.AsyncClient(timeout=20) as http:
        await http.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={"chat_id": chat_id, "text": javob_top(text)},
        )
    return {"ok": True}


# ---------------- Instagram ----------------
@app.get("/instagram")
async def instagram_verify(
    mode: str = Query(None, alias="hub.mode"),
    token: str = Query(None, alias="hub.verify_token"),
    challenge: str = Query(None, alias="hub.challenge"),
):
    if mode == "subscribe" and token == IG_VERIFY_TOKEN:
        return int(challenge)
    raise HTTPException(403, "Verify token noto'g'ri")


@app.post("/instagram")
async def instagram_webhook(request: Request):
    data = await request.json()
    for entry in data.get("entry", []):
        for ev in entry.get("messaging", []):
            message = ev.get("message") or {}
            text = message.get("text")
            sender = (ev.get("sender") or {}).get("id")
            if not text or not sender or message.get("is_echo"):
                continue
            async with httpx.AsyncClient(timeout=20) as http:
                await http.post(
                    "https://graph.facebook.com/v21.0/me/messages",
                    params={"access_token": IG_PAGE_TOKEN},
                    json={"recipient": {"id": sender},
                          "message": {"text": javob_top(text)}},
                )
    return {"ok": True}


@app.get("/")
async def health():
    return {"status": "ishlayapti"}
