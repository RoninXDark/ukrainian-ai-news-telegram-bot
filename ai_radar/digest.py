from __future__ import annotations

import os
from datetime import datetime

from groq import Groq

from .config import Settings
from .models import NewsItem


def format_source_payload(items: list[NewsItem], max_items: int, source_text_chars: int) -> str:
    blocks: list[str] = []
    for index, item in enumerate(items[:max_items], start=1):
        published = item.published_label
        if item.published:
            published = item.published.strftime("%Y-%m-%d %H:%M UTC")
        text = item.body or item.snippet
        text = text[:source_text_chars].strip()
        blocks.append(
            "\n".join(
                [
                    f"[{index}] {item.title}",
                    f"Source: {item.source}",
                    f"Published: {published or 'unknown'}",
                    f"URL: {item.url}",
                    f"Search query: {item.query or 'RSS'}",
                    f"Text: {text or '(no article text; use title and snippet only)'}",
                ]
            )
        )
    return "\n\n---\n\n".join(blocks)


def build_digest_with_groq(
    items: list[NewsItem],
    settings: Settings,
    now: datetime,
) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing")

    client = Groq(api_key=api_key)
    source_payload = format_source_payload(
        items,
        settings.max_candidates_for_llm,
        settings.source_text_chars,
    )
    today = now.strftime("%Y-%m-%d")

    system_prompt = (
        "You are an expert AI news editor. Build a concise morning digest from the "
        "provided sources only. Do not invent facts, model names, funding amounts, "
        "or announcements that are not supported by the source list."
    )
    user_prompt = f"""
Date: {today}
Digest mode: {settings.mode_label}
Reader language: {settings.language}
Reader interest: {settings.topic}
Digest size: {settings.digest_limit}

Task:
Create a Telegram-friendly morning digest in Ukrainian.
Pick the most useful and curiosity-triggering items from the source list.
Prefer genuinely fresh announcements, model releases, research, regulation, major product updates, and surprising AI tools.
Prioritize items with clear recency. Ignore stale RSS entries if the source does not show a fresh publication date.

Format:
AI радар на {today}

Use plain text. Do not use Markdown bold, italics, tables, or hashtags.
Preserve company, model, product, and person names exactly as written in the source. Never transliterate names like Anthropic, Claude, Mythos, OpenAI, Apple, Gemini, GPT, Sam Altman, or Sundar Pichai.
Use natural Ukrainian. Translate "AI model" as "модель ШІ", not "AI-модель" and not "модуль".
Number every item. Do not omit the item number or headline.
Use hyphen bullets only in the final tracking section, not asterisks.
If the mode is startup radar, prioritize startups, funding, acquisitions, founder moves, launches, and developer products over general Big Tech news unless there are not enough startup items.
If the mode is дивне/цікаве, prioritize surprising and unusual stories over routine announcements.
If the mode is AI + tech, include major non-AI tech only when it changes the AI landscape or developer/business context.

Use this exact item shape:
1. Заголовок: short catchy headline
   Що сталося: one sentence.
   Чому це важливо: one sentence.
   Джерело: URL

Repeat until you have up to {settings.digest_limit} items.
After the list, add a short "Що варто відстежити далі" section with exactly 3 hyphen bullets.
If there are fewer than {settings.digest_limit} reliable fresh items, say so and use fewer.

Sources:
{source_payload}
""".strip()

    completion = client.chat.completions.create(
        model=settings.groq_model,
        temperature=0.35,
        max_tokens=settings.max_completion_tokens,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return completion.choices[0].message.content.strip()


def build_no_new_digest(
    settings: Settings,
    now: datetime,
    collected_count: int,
    skipped_count: int,
) -> str:
    today = now.strftime("%Y-%m-%d")
    return "\n".join(
        [
            f"AI радар на {today}",
            "",
            f"Режим: {settings.mode_label}",
            "",
            "Сьогодні я не знайшов нових посилань, яких ще не було в seen_links.json.",
            f"Перевірено джерел/результатів: {collected_count}. Пропущено як уже бачені: {skipped_count}.",
            "",
            "Що можна зробити:",
            "- Запустити з --ignore-seen, якщо хочеш повний дайджест без фільтра пам'яті.",
            "- Змінити режим: --mode tech, --mode weird або --mode startup.",
            "- Зменшити SEEN_MEMORY_DAYS, якщо пам'ять тримає новини надто довго.",
        ]
    )


def build_fallback_digest(
    items: list[NewsItem],
    settings: Settings,
    now: datetime,
    reason: str,
) -> str:
    today = now.strftime("%Y-%m-%d")
    lines = [
        f"AI радар на {today}",
        "",
        f"Режим: {settings.mode_label}",
        "",
        "LLM-summary зараз недоступний, тому нижче сирий дайджест із джерел.",
        f"Причина: {reason}",
        "",
    ]

    if not items:
        lines.extend(
            [
                "Не вдалося зібрати новини з RSS або DuckDuckGo.",
                "Перевір інтернет, RSS_FEEDS або SEARCH_QUERIES у .env.",
            ]
        )
        return "\n".join(lines)

    for index, item in enumerate(items[: settings.digest_limit], start=1):
        snippet = item.snippet[:280].strip()
        lines.append(f"{index}. {item.title}")
        if snippet:
            lines.append(f"   {snippet}")
        lines.append(f"   {item.url}")
        lines.append("")

    return "\n".join(lines).strip()

