from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .models import NewsItem
from .text_utils import normalize_url


def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def load_seen_links(
    path: Path,
    now: datetime,
    memory_days: int,
) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Seen memory ignored: {path} ({exc})")
        return {}

    raw_links = data.get("links", {})
    if isinstance(raw_links, list):
        raw_links = {normalize_url(url): {"first_seen": "", "title": ""} for url in raw_links}
    if not isinstance(raw_links, dict):
        return {}

    cutoff = now.astimezone(timezone.utc) - timedelta(days=memory_days)
    fresh_memory: dict[str, dict[str, str]] = {}
    for url, payload in raw_links.items():
        if not isinstance(url, str):
            continue
        if not isinstance(payload, dict):
            payload = {"first_seen": "", "title": ""}
        first_seen = parse_iso_datetime(payload.get("first_seen"))
        if first_seen and first_seen < cutoff:
            continue
        fresh_memory[normalize_url(url)] = {
            "first_seen": payload.get("first_seen", ""),
            "title": payload.get("title", ""),
            "source": payload.get("source", ""),
        }
    return fresh_memory


def filter_seen_items(
    items: list[NewsItem],
    seen_links: dict[str, dict[str, str]],
) -> tuple[list[NewsItem], list[NewsItem]]:
    fresh_items: list[NewsItem] = []
    skipped_items: list[NewsItem] = []

    for item in items:
        if normalize_url(item.url) in seen_links:
            skipped_items.append(item)
        else:
            fresh_items.append(item)

    return fresh_items, skipped_items


def save_seen_links(
    path: Path,
    seen_links: dict[str, dict[str, str]],
    sent_items: list[NewsItem],
    now: datetime,
    memory_days: int,
) -> None:
    now_utc = now.astimezone(timezone.utc)
    timestamp = now_utc.isoformat(timespec="seconds")

    for item in sent_items:
        seen_links[normalize_url(item.url)] = {
            "first_seen": timestamp,
            "title": item.title,
            "source": item.source,
        }

    cutoff = now_utc - timedelta(days=memory_days)
    trimmed: dict[str, dict[str, str]] = {}
    for url, payload in seen_links.items():
        first_seen = parse_iso_datetime(payload.get("first_seen"))
        if first_seen and first_seen < cutoff:
            continue
        trimmed[url] = payload

    data = {
        "version": 1,
        "updated_at": timestamp,
        "memory_days": memory_days,
        "links": dict(sorted(trimmed.items())),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")

