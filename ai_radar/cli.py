from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from .config import Settings, load_settings, print_available_modes
from .digest import build_digest_with_groq, build_fallback_digest, build_no_new_digest
from .memory import filter_seen_items, load_seen_links, save_seen_links
from .models import NewsItem
from .sources import (
    collect_rss_items,
    collect_search_items,
    dedupe_items,
    enrich_items,
    rank_items_for_digest,
)
from .telegram import send_telegram_message


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect fresh AI news, summarize it, and send a Telegram digest."
    )
    parser.add_argument("--dry-run", action="store_true", help="Print digest only.")
    parser.add_argument(
        "--no-telegram",
        action="store_true",
        help="Do not send to Telegram, even if credentials exist.",
    )
    parser.add_argument(
        "--mode",
        help="Digest mode: ai, tech, weird, startup. Aliases like ai+tech also work.",
    )
    parser.add_argument(
        "--list-modes",
        action="store_true",
        help="Print available digest modes and exit.",
    )
    parser.add_argument(
        "--ignore-seen",
        action="store_true",
        help="Ignore seen_links.json for this run.",
    )
    parser.add_argument("--limit", type=int, help="Number of digest items.")
    parser.add_argument("--lookback-days", type=int, help="RSS freshness window.")
    parser.add_argument(
        "--max-search-results",
        type=int,
        help="DuckDuckGo results per query.",
    )
    return parser.parse_args()


def get_current_time(timezone_name: str) -> datetime:
    try:
        tz = ZoneInfo(timezone_name)
    except Exception:
        print(f"Warning: unknown timezone {timezone_name!r}. Using UTC.")
        tz = timezone.utc
    return datetime.now(tz)


def build_digest(items: list[NewsItem], settings: Settings, now: datetime) -> tuple[str, list[NewsItem]]:
    try:
        digest = build_digest_with_groq(items, settings, now)
    except Exception as exc:
        digest = build_fallback_digest(items, settings, now, reason=str(exc))
    return digest, items[: settings.max_candidates_for_llm]


def main() -> int:
    load_dotenv()
    args = parse_args()
    if args.list_modes:
        print_available_modes()
        return 0

    try:
        settings = load_settings(args)
    except ValueError as exc:
        print(exc)
        return 2

    now = get_current_time(settings.timezone_name)

    rss_items = collect_rss_items(settings, now)
    search_items = collect_search_items(settings)
    items = rank_items_for_digest(dedupe_items([*search_items, *rss_items]), now)

    seen_links: dict[str, dict[str, str]] = {}
    skipped_seen_items: list[NewsItem] = []
    if settings.seen_links_enabled:
        seen_links = load_seen_links(
            settings.seen_links_path,
            now,
            settings.seen_memory_days,
        )
        items, skipped_seen_items = filter_seen_items(items, seen_links)

    enrich_items(items, settings)

    print(
        f"Mode: {settings.mode_label}. Collected {len(items)} fresh unique items "
        f"({len(rss_items)} RSS, {len(search_items)} search, "
        f"{len(skipped_seen_items)} skipped as seen)."
    )

    if settings.seen_links_enabled and not items:
        digest = build_no_new_digest(
            settings,
            now,
            collected_count=len(rss_items) + len(search_items),
            skipped_count=len(skipped_seen_items),
        )
        memory_items: list[NewsItem] = []
    else:
        digest, memory_items = build_digest(items, settings, now)

    should_print = args.dry_run or args.no_telegram
    telegram_ready = os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID")
    if should_print or not telegram_ready:
        print("\n" + digest)
        if not telegram_ready and not args.dry_run:
            print("\nTelegram credentials are missing; digest was printed only.")
        return 0

    send_telegram_message(digest)
    if settings.seen_links_enabled and memory_items:
        save_seen_links(
            settings.seen_links_path,
            seen_links,
            memory_items,
            now,
            settings.seen_memory_days,
        )
        print(f"Seen memory updated: {settings.seen_links_path}")
    print("Digest sent to Telegram.")
    return 0
