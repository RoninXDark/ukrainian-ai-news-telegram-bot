from __future__ import annotations

import os

import requests


def split_telegram_message(text: str, limit: int = 3800) -> list[str]:
    chunks: list[str] = []
    remaining = text.strip()

    while len(remaining) > limit:
        split_at = remaining.rfind("\n\n", 0, limit)
        if split_at < 800:
            split_at = limit
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()

    if remaining:
        chunks.append(remaining)
    return chunks


def send_telegram_message(text: str) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError("TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is missing")

    chunks = split_telegram_message(text)
    for index, chunk in enumerate(chunks, start=1):
        if len(chunks) > 1:
            chunk = f"({index}/{len(chunks)})\n{chunk}"
        response = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": chunk,
                "disable_web_page_preview": True,
            },
            timeout=15,
        )
        response.raise_for_status()

