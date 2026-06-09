# Ukrainian AI News Telegram Bot

Python Telegram bot that automatically sends a Ukrainian morning digest of fresh AI and technology news. It collects links from RSS feeds and DuckDuckGo search, filters duplicate or previously sent items, summarizes the best stories with Groq, and delivers the digest to Telegram on a daily GitHub Actions schedule.

This is a portfolio-ready version of the bot. Real API keys and runtime memory files are intentionally excluded from the repository.

## What This Project Shows

- Automated news collection from RSS feeds and web search.
- Article scraping and text cleanup with `requests` and BeautifulSoup.
- LLM-powered Ukrainian summarization with Groq.
- Telegram Bot API integration for digest delivery.
- Daily scheduled automation with GitHub Actions.
- Persistent memory with `seen_links.json` to avoid repeating old links.
- Configurable digest modes for AI-only, broader tech, weird/curious stories, and startup radar.
- Safe secret handling through `.env` locally and GitHub Secrets in production.

## Tech Stack

- Python
- Groq API for LLM summarization
- Telegram Bot API
- RSS via `feedparser`
- DuckDuckGo search via `ddgs`
- BeautifulSoup for article extraction
- GitHub Actions for daily automation
- `python-dotenv` for local environment variables

## How It Works

1. Collects fresh news candidates from RSS feeds and DuckDuckGo search.
2. Normalizes and deduplicates URLs and headlines.
3. Skips links already saved in `seen_links.json`.
4. Scrapes readable article text when possible.
5. Sends the best candidates to Groq with a Ukrainian digest prompt.
6. Sends the final digest to Telegram.
7. Saves sent links so the next run does not repeat the same stories.

## Project Structure

```text
main.py                 Thin entrypoint
get_chat_id.py          Helper for finding Telegram chat id
ai_radar/
  cli.py                Command-line flow
  config.py             Env vars, modes, defaults
  sources.py            RSS, DuckDuckGo, scraping, ranking
  digest.py             Groq prompt and fallback digest logic
  memory.py             seen_links.json repeat filter
  telegram.py           Telegram message sending
  models.py             Shared dataclasses
  text_utils.py         URL/text/date helpers
.github/workflows/
  daily.yml             Morning scheduled GitHub Actions workflow
```

## Local Setup

Create a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Create `.env` from `.env.example` and fill in your credentials:

```env
GROQ_API_KEY=your_groq_api_key_here
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
TELEGRAM_CHAT_ID=your_telegram_chat_id_here
```

Preview the digest without sending it to Telegram:

```powershell
python main.py --dry-run
```

Send the digest to Telegram:

```powershell
python main.py
```

## Digest Modes

List available modes:

```powershell
python main.py --list-modes
```

Run a specific mode:

```powershell
python main.py --dry-run --mode ai
python main.py --dry-run --mode tech
python main.py --dry-run --mode weird
python main.py --dry-run --mode startup
```

Modes can also be set with `DIGEST_MODE`:

| Mode | Purpose |
| --- | --- |
| `ai` | AI-only digest focused on models, agents, research, and tools. |
| `tech` | AI plus wider technology context. |
| `weird` | Surprising or curiosity-triggering AI/tech stories. |
| `startup` | AI startup radar: funding, launches, acquisitions, developer products. |

## Telegram Chat ID

Create a bot through BotFather, send any message to the bot, then run:

```powershell
python get_chat_id.py
```

Copy the printed `chat_id` into `.env` as `TELEGRAM_CHAT_ID`.

## GitHub Actions Automation

The workflow in `.github/workflows/daily.yml` runs every morning at `05:00 UTC`, which is `07:00` in Warsaw during summer time. It can also be launched manually from the Actions tab.

Add these GitHub repository secrets:

- `GROQ_API_KEY`
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Optional repository variables:

- `GROQ_MODEL`
- `DIGEST_MODE`

The workflow uses `actions/cache` to persist `seen_links.json` between scheduled runs.

## Security Notes

- `.env` is ignored and must never be committed.
- `seen_links.json` is ignored because it is runtime memory.
- This repository includes `.env.example` and `seen_links.example.json` only.
- API keys should be stored in GitHub Secrets, not in code.

## Portfolio Notes

This project demonstrates a practical automation bot: scheduled data collection, LLM summarization, Ukrainian-language output, Telegram delivery, and stateful duplicate prevention.
