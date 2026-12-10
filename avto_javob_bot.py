"""
Telegram + Instagram uchun AI avto-javob boti (bitta fayl).

O'rnatish:
    pip install fastapi uvicorn httpx anthropic

Muhit o'zgaruvchilari (.env yoki serverda export qiling):
    ANTHROPIC_API_KEY   - console.anthropic.com dan
    TELEGRAM_TOKEN      - Telegram @BotFather dan
    IG_PAGE_TOKEN       - Instagram (Meta) page access token
    IG_VERIFY_TOKEN     - o'zingiz o'ylab topgan istalgan maxfiy so'z
    CLAUDE_MODEL        - (ixtiyoriy) default: claude-sonnet-5-5

Ishga tushirish:
    uvicorn avto_javob_bot:app --host 0.0.0.0 --port 8000

Webhook (HTTPS kerak, masalan ngrok yoki o'z serveringiz):
    Telegram:
      https://api.telegram.org/bot<TOKEN>/setWebhook?url=https://SIZNING-DOMEN/telegram
    Instagram (Meta Developers -> Webhooks -> Instagram -> messages):
      Callback URL: https://SIZNING-DOMEN/instagram
      Verify token: IG_VERIFY_TOKEN qiymati
"""
import os
from collections import defaultdict, deque

import httpx
from anthropic import AsyncAnthropic
from fastapi import FastAPI, HTTPException, Query, Request

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
IG_PAGE_TOKEN = os.environ.get("IG_PAGE_TOKEN", "")
IG_VERIFY_TOKEN = os.environ.get("IG_VERIFY_TOKEN", "")
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")

# Biznesingizga moslab o'zgartiring
SYSTEM_PROMPT = """Siz [BIZNES NOMI] kompaniyasining mijozlar bilan ishlash yordamchisisiz.
- Mijoz qaysi tilda yozsa (o'zbek, rus, ingliz), o'sha tilda javob bering.
- Qisqa, xushmuomala va aniq javob bering.
- Narxlar, ish vaqti, manzil: [SHU YERGA MA'LUMOT YOZING].
- Bilmagan narsangizni to'qimang; "operatorimiz tez orada bog'lanadi" deng.
"""

client = AsyncAnthropic()
app = FastAPI()

# Har bir suhbat uchun oxirgi 10 ta xabar xotirada saqlanadi
history: dict[str, deque] = defaultdict(lambda: deque(maxlen=10))


async def ai_reply(chat_key: str, text: str) -> str:
    history[chat_key].append({"role": "user", "content": text})
    # Xabarlar user bilan boshlanishi shart
    msgs = list(history[chat_key])
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    try:
        resp = await client.messages.create(
            model=MODEL,
            max_tokens=500,
            system=SYSTEM_PROMPT,
            messages=msgs,
        )
        answer = "".join(b.text for b in resp.content if b.type == "text").strip()
    except Exception as e:
        print("AI xatosi:", e)
        answer = "Kechirasiz, hozir javob bera olmayapman. Birozdan so'ng urinib ko'ring."
    history[chat_key].append({"role": "assistant", "content": answer})
    return answer


# ---------------- Telegram ----------------
@app.post("/telegram")
async def telegram_webhook(request: Request):
    update = await request.json()
    msg = update.get("message") or {}
    text = msg.get("text")
    chat_id = (msg.get("chat") or {}).get("id")
    if not text or not chat_id:
        return {"ok": True}

    answer = await ai_reply(f"tg:{chat_id}", text)
    async with httpx.AsyncClient(timeout=20) as http:
        await http.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={"chat_id": chat_id, "text": answer},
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
            # O'zimizning xabarlarimizga (echo) javob bermaymiz
            if not text or not sender or message.get("is_echo"):
                continue

            answer = await ai_reply(f"ig:{sender}", text)
            async with httpx.AsyncClient(timeout=20) as http:
                await http.post(
                    "https://graph.facebook.com/v21.0/me/messages",
                    params={"access_token": IG_PAGE_TOKEN},
                    json={"recipient": {"id": sender}, "message": {"text": answer}},
                )
    return {"ok": True}


@app.get("/")
async def health():
    return {"status": "ishlayapti"}
