# Movie Translator Bot — Burmese Subtitle Automation

## Project Overview
Telegram bot: accepts mp4/mkv or YouTube URLs → extracts/transcribes subs → translates to Burmese → burns into video → sends back.

## Architecture
Hub-and-spoke: `bot.py` is the Telegram handler. Active modules in `core/` and `handlers/`. Legacy root-level modules (downloader.py, translator.py, etc.) are superseded by core/.

## Tech Stack
Python 3.11+, python-telegram-bot, yt-dlp, Groq API (Whisper), OpenRouter API, FFmpeg, pysrt

## Environment Variables (.env)
```
TELEGRAM_BOT_TOKEN=
GROQ_API_KEY=
OPENROUTER_API_KEY=
```

## Commands
- `pip install -r requirements.txt`
- `python bot.py`

---

## RULES

| Don't | Do |
|---|---|
| Reference a file without verifying it exists | Use memory (already scanned) or Read tool |
| Import from modules that don't exist | Check actual file names first |
| Rewrite entire working files | Only edit the specific lines needed |
| Use print() for debugging | Use Python logging module |
| Hardcode API keys | Everything goes in .env |
| Create new files without asking | Ask first |

## HOW TO RESPOND
1. Check memory for project structure — **do NOT re-scan the folder every time**
2. Read only the specific file(s) needed
3. State what you found
4. Propose the change before doing it
5. Make the minimal edit
6. Suggest a test
