from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from time import sleep
from typing import Iterable

import feedparser
import requests
from bs4 import BeautifulSoup

from .config import Settings
from .models import NewsItem
from .text_utils import clean_text, normalize_url, parse_feed_datetime, source_from_url

try:
    from ddgs import DDGS
except ImportError:  # pragma: no cover - fallback for the older package name.
    from duckduckgo_search import DDGS


REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0 Safari/537.36"
    )
}


def collect_rss_items(settings: Settings, now: datetime) -> list[NewsItem]:
    cutoff = now.astimezone(timezone.utc) - timedelta(days=settings.lookback_days)
    items: list[NewsItem] = []

    for feed_url in settings.rss_feeds:
        try:
            response = requests.get(
                feed_url,
                headers=REQUEST_HEADERS,
                timeout=settings.request_timeout,
            )
            response.raise_for_status()
            feed = feedparser.parse(response.content)
        except Exception as exc:
            print(f"RSS skipped: {feed_url} ({exc})")
            continue

        for entry in feed.entries[:20]:
            title = clean_text(entry.get("title", ""))
            url = normalize_url(entry.get("link", ""))
            if not title or not url:
                continue

            published = parse_feed_datetime(entry)
            if published and published < cutoff:
                continue

            snippet = clean_text(
                entry.get("summary", "")
                or entry.get("description", "")
                or entry.get("subtitle", "")
            )
            items.append(
                NewsItem(
                    title=title,
                    url=url,
                    source=source_from_url(url),
                    snippet=snippet,
                    published=published,
                    published_label=entry.get("published", "") or entry.get("updated", ""),
                )
            )

    return items


def collect_search_items(settings: Settings) -> list[NewsItem]:
    items: list[NewsItem] = []
    for query in settings.search_queries:
        try:
            with DDGS() as ddgs:
                results = ddgs.text(
                    query,
                    region=settings.ddg_region,
                    safesearch="moderate",
                    timelimit=settings.ddg_timelimit,
                    max_results=settings.max_search_results,
                )
                rows = list(results or [])
        except Exception as exc:
            print(f"Search skipped: {query!r} ({exc})")
            continue

        for row in rows:
            url = normalize_url(row.get("href") or row.get("url") or "")
            title = clean_text(row.get("title", ""))
            if not title or not url:
                continue
            items.append(
                NewsItem(
                    title=title,
                    url=url,
                    source=source_from_url(url),
                    snippet=clean_text(row.get("body", "")),
                    query=query,
                )
            )

    return items


def dedupe_items(items: Iterable[NewsItem]) -> list[NewsItem]:
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    unique: list[NewsItem] = []

    for item in items:
        title_key = re.sub(r"[^a-z0-9]+", "", item.title.lower())[:90]
        if item.url in seen_urls or title_key in seen_titles:
            continue
        seen_urls.add(item.url)
        seen_titles.add(title_key)
        unique.append(item)

    return unique


def rank_items_for_digest(items: list[NewsItem], now: datetime) -> list[NewsItem]:
    official_sources = (
        "openai.com",
        "anthropic.com",
        "deepmind.google",
        "blog.google",
        "huggingface.co",
    )
    trusted_media = (
        "techcrunch.com",
        "theverge.com",
        "venturebeat.com",
        "simonwillison.net",
        "arxiv.org",
    )
    now_utc = now.astimezone(timezone.utc)

    def score(item: NewsItem) -> float:
        value = 0.0
        if item.query:
            value += 45.0
        if any(item.source.endswith(source) for source in official_sources):
            value += 10.0
        if any(item.source.endswith(source) for source in trusted_media):
            value += 6.0
        if item.snippet:
            value += 2.0
        if item.published:
            age_hours = max(0.0, (now_utc - item.published).total_seconds() / 3600)
            value += max(0.0, 72.0 - age_hours)
        return value

    return sorted(items, key=score, reverse=True)


def fetch_article_text(url: str, timeout: int) -> str:
    try:
        response = requests.get(
            url,
            headers=REQUEST_HEADERS,
            timeout=timeout,
            allow_redirects=True,
        )
        response.raise_for_status()
    except Exception:
        return ""

    content_type = response.headers.get("content-type", "")
    if content_type and "html" not in content_type.lower():
        return ""

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "form", "aside"]):
        tag.decompose()

    chunks: list[str] = []
    seen: set[str] = set()
    for tag in soup.find_all(["h1", "h2", "p", "li"]):
        text = clean_text(tag.get_text(" ", strip=True))
        if not text or text in seen:
            continue
        if tag.name in {"p", "li"} and len(text) < 45:
            continue
        seen.add(text)
        chunks.append(text)
        if sum(len(chunk) for chunk in chunks) > 4500:
            break

    return "\n".join(chunks)


def enrich_items(items: list[NewsItem], settings: Settings) -> None:
    for item in items[: settings.max_articles_to_scrape]:
        item.body = fetch_article_text(item.url, settings.request_timeout)
        sleep(0.1)

