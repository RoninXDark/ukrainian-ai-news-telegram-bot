from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path


DEFAULT_RSS_FEEDS = [
    "https://openai.com/news/rss.xml",
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "https://venturebeat.com/category/ai/feed/",
    "https://huggingface.co/blog/feed.xml",
    "https://rss.arxiv.org/rss/cs.AI",
]

DEFAULT_SEARCH_QUERIES = [
    "AI news today OpenAI Anthropic Google DeepMind Meta",
    "OpenAI new model today AI",
    "Anthropic Claude news today AI",
    "Google DeepMind Gemini AI news today",
    "AI startup tools agents research today",
    "AI regulation copyright chips today",
]

DIGEST_MODES = {
    "ai": {
        "label": "AI тільки",
        "topic": (
            "AI, LLMs, OpenAI, Anthropic, Google DeepMind, agents, "
            "research, model releases, AI tools"
        ),
        "rss_feeds": DEFAULT_RSS_FEEDS,
        "search_queries": DEFAULT_SEARCH_QUERIES,
    },
    "tech": {
        "label": "AI + tech",
        "topic": (
            "AI plus major technology shifts: chips, platforms, startups, "
            "developer tools, robotics, security, consumer tech"
        ),
        "rss_feeds": [
            *DEFAULT_RSS_FEEDS,
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
        ],
        "search_queries": [
            "top technology news today AI chips software startups",
            "AI and tech news today OpenAI Apple Google Microsoft Nvidia",
            "developer tools AI agents coding news today",
            "robotics AI chip startup tech news today",
            "cybersecurity AI technology news today",
            "consumer tech AI product launch today",
        ],
    },
    "weird": {
        "label": "дивне/цікаве",
        "topic": (
            "Surprising, strange, useful, or curiosity-triggering AI and tech stories "
            "that make the reader want to learn more"
        ),
        "rss_feeds": [
            *DEFAULT_RSS_FEEDS,
            "https://www.theverge.com/rss/index.xml",
        ],
        "search_queries": [
            "strangest AI news today surprising artificial intelligence",
            "weird AI tool today unusual startup",
            "unexpected AI research discovery today",
            "AI internet culture strange technology news today",
            "wild new AI product launch today",
            "surprising tech science AI news today",
        ],
    },
    "startup": {
        "label": "startup radar",
        "topic": (
            "AI startups, funding, product launches, founder moves, acquisitions, "
            "open-source tools, developer products, market signals"
        ),
        "rss_feeds": [
            *DEFAULT_RSS_FEEDS,
            "https://techcrunch.com/category/startups/feed/",
        ],
        "search_queries": [
            "AI startup funding today new product launch",
            "AI agents startup launch today",
            "open source AI startup tool today",
            "AI acquisition funding seed Series A today",
            "developer AI tool startup news today",
            "enterprise AI startup news today",
        ],
    },
}

MODE_ALIASES = {
    "ai-only": "ai",
    "ai_only": "ai",
    "only-ai": "ai",
    "ai+tech": "tech",
    "ai-tech": "tech",
    "aitech": "tech",
    "дивне": "weird",
    "цікаве": "weird",
    "strange": "weird",
    "curious": "weird",
    "startups": "startup",
    "startup-radar": "startup",
}


@dataclass
class Settings:
    mode: str
    mode_label: str
    timezone_name: str
    language: str
    topic: str
    digest_limit: int
    lookback_days: int
    request_timeout: int
    max_search_results: int
    max_articles_to_scrape: int
    max_candidates_for_llm: int
    source_text_chars: int
    max_completion_tokens: int
    groq_model: str
    rss_feeds: list[str]
    search_queries: list[str]
    ddg_region: str
    ddg_timelimit: str
    seen_links_path: Path
    seen_links_enabled: bool
    seen_memory_days: int


def split_env_list(value: str | None, default: list[str], separator: str = ",") -> list[str]:
    if not value:
        return default
    return [part.strip() for part in value.split(separator) if part.strip()]


def int_from_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        print(f"Warning: {name}={value!r} is not an integer. Using {default}.")
        return default


def bool_from_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def normalize_digest_mode(value: str | None) -> str:
    if not value:
        return "ai"
    normalized = value.strip().lower().replace(" ", "-")
    normalized = MODE_ALIASES.get(normalized, normalized)
    if normalized not in DIGEST_MODES:
        valid = ", ".join(DIGEST_MODES)
        raise ValueError(f"Unknown DIGEST_MODE={value!r}. Use one of: {valid}.")
    return normalized


def print_available_modes() -> None:
    for key, config in DIGEST_MODES.items():
        print(f"{key}: {config['label']}")


def load_settings(args: argparse.Namespace) -> Settings:
    mode = normalize_digest_mode(args.mode or os.getenv("DIGEST_MODE"))
    mode_config = DIGEST_MODES[mode]
    limit = args.limit or int_from_env("DIGEST_LIMIT", 10)
    lookback_days = args.lookback_days or int_from_env("LOOKBACK_DAYS", 2)
    max_search_results = args.max_search_results or int_from_env("MAX_SEARCH_RESULTS", 6)

    return Settings(
        mode=mode,
        mode_label=mode_config["label"],
        timezone_name=os.getenv("TIMEZONE", "Europe/Warsaw"),
        language=os.getenv("DIGEST_LANGUAGE", "Ukrainian"),
        topic=os.getenv("DIGEST_TOPIC", mode_config["topic"]),
        digest_limit=limit,
        lookback_days=lookback_days,
        request_timeout=int_from_env("REQUEST_TIMEOUT", 12),
        max_search_results=max_search_results,
        max_articles_to_scrape=int_from_env("MAX_ARTICLES_TO_SCRAPE", 12),
        max_candidates_for_llm=int_from_env("MAX_CANDIDATES_FOR_LLM", 12),
        source_text_chars=int_from_env("SOURCE_TEXT_CHARS", 700),
        max_completion_tokens=int_from_env("MAX_COMPLETION_TOKENS", 1800),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
        rss_feeds=split_env_list(os.getenv("RSS_FEEDS"), mode_config["rss_feeds"]),
        search_queries=split_env_list(
            os.getenv("SEARCH_QUERIES"),
            mode_config["search_queries"],
            separator="|",
        ),
        ddg_region=os.getenv("DDG_REGION", "us-en"),
        ddg_timelimit=os.getenv("DDG_TIMELIMIT", "d"),
        seen_links_path=Path(os.getenv("SEEN_LINKS_PATH", "seen_links.json")),
        seen_links_enabled=bool_from_env("SEEN_LINKS_ENABLED", True) and not args.ignore_seen,
        seen_memory_days=int_from_env("SEEN_MEMORY_DAYS", 21),
    )

