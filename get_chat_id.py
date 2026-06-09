import os
import requests
from dotenv import load_dotenv

load_dotenv()

token = os.getenv("TELEGRAM_BOT_TOKEN")

if not token:
    raise ValueError("No TELEGRAM_BOT_TOKEN in .env")

url = f"https://api.telegram.org/bot{token}/getUpdates"
response = requests.get(url, timeout=10)
response.raise_for_status()
data = response.json()

if not data.get("result"):
    print("No updates yet. Send any message to your bot in Telegram, then run this again.")
else:
    for update in data["result"]:
        message = update.get("message") or update.get("channel_post") or {}
        chat = message.get("chat", {})
        if chat:
            print(f"chat_id={chat.get('id')} title={chat.get('title') or chat.get('username') or chat.get('first_name')}")
