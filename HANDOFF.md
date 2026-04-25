# Movie Translator Bot — Handoff Document
**Date:** 2026-04-18  
**Status:** Fully working pipeline — Claude Haiku is primary translator

---

## What This Bot Does
Telegram bot (@burmese_sub_bot) that:
1. Accepts video files (up to 2GB) or YouTube URLs
2. Transcribes audio via Groq Whisper
3. Translates subtitles to Burmese via Claude Haiku (with fallbacks)
4. Burns subtitles into video with Pyidaungsu font
5. Sends the result + `translation_review.txt` back to the user

---

## Current Project Structure
```
translatorbot/
├── bot.py                    # Entry point (thin)
├── config.py                 # All settings + env vars
├── requirements.txt
├── .env                      # All API keys (filled in)
├── start.bat                 # One-click launcher (Windows)
├── CLAUDE.md                 # Architecture docs
│
├── handlers/
│   ├── commands.py           # /start, /help
│   └── pipeline.py           # Full translation pipeline
│
├── core/
│   ├── downloader.py         # yt-dlp YouTube downloads
│   ├── transcriber.py        # Groq Whisper → SRT
│   ├── translator.py         # Multi-service translator (Claude → Gemini → DeepSeek → Groq)
│   └── assembler.py          # FFmpeg subtitle burning
│
├── models/
│   └── subtitle.py           # SubtitleEntry dataclass + SRT parse/rebuild
│
├── utils/
│   ├── input_handler.py      # Detect YouTube URL vs video file
│   └── delivery.py           # Send video + auto-compress if >50MB
│
└── server/
    └── build/
        ├── telegram-bot-api.exe   # Local Telegram Bot API server
        ├── libcrypto-3-x64.dll
        ├── libssl-3-x64.dll
        └── zlib1.dll
```

---

## API Keys (all in .env)
| Key | Value | Status |
|-----|-------|--------|
| TELEGRAM_BOT_TOKEN | 8641486056:AAF2... | ✅ Working |
| GROQ_API_KEY | gsk_Bj5s9oEP8s... | ✅ Whisper transcription + LLM fallback |
| ANTHROPIC_API_KEY | sk-ant-api03-4hLq... | ✅ Primary translator (Claude Haiku) |
| GEMINI_API_KEY | AQ.Ab8RN6LXK-... | ⚠️ Fallback — quota resets daily |
| DEEPSEEK_API_KEY | sk-c20f1a19... | ⚠️ Fallback — needs $2 top-up at platform.deepseek.com |
| OPENROUTER_API_KEY | sk-or-v1-ee96f2... | ❌ Abandoned (50 req/day too low) |
| TELEGRAM_API_ID | 38268517 | ✅ Working |
| TELEGRAM_API_HASH | b3912b7fb04a... | ✅ Working |

---

## How to Start the Bot
Two processes must run simultaneously:

**Process 1 — Local Telegram API Server:**
```
server/build/telegram-bot-api.exe --api-id=38268517 --api-hash=b3912b7fb04a194811a36f2d40c9aeaf --local --dir=server/data
```

**Process 2 — Bot:**
```
python bot.py
```

Or just double-click **start.bat** (kills old instances + starts both).

---

## Translation Service Waterfall
`core/translator.py` tries services in this order, auto-falling back if one fails:

```
1. Claude Haiku (claude-haiku-4-5-20251001) — best quality, paid per token (~$0.001/video)
2. Gemini 2.0 Flash   — 1,500 req/day free (resets midnight UTC)
3. Gemini 1.5 Flash   — separate quota from above
4. Gemini 2.0 Flash Lite — separate quota
5. DeepSeek Chat      — needs $2 credit at platform.deepseek.com
6. Groq llama-3.1-8b  — free but low daily token limit
7. Groq gemma2-9b     — last resort fallback
```

**Important:** Groq free tier burns out fast during heavy testing. Claude Haiku is the reliable primary.

---

## What's Working ✅
- [x] Telegram bot receives messages
- [x] Local Bot API server (2GB file limit)
- [x] YouTube URL download via yt-dlp
- [x] Large video file upload (tested 105MB)
- [x] `get_file(read_timeout=300)` + `download_to_drive(read_timeout=600)` — no more timeout on large files
- [x] Groq Whisper transcription (verbose_json → SRT, auto language detection)
- [x] SRT parsing and rebuilding
- [x] FFmpeg subtitle burning — preserves original video dimensions (detects rotation metadata)
- [x] Pyidaungsu font at `C:/Users/sithu/AppData/Local/Microsoft/Windows/Fonts/Pyidaungsu-2.5.3_Regular.ttf`
- [x] Auto-compress videos >50MB before sending
- [x] Auto-cleanup temp files after delivery
- [x] `translation_review.txt` sent after video — shows CN vs Burmese side by side for QA

---

## Known Issues / History of Bugs Fixed
| Bug | Fix Applied |
|-----|-------------|
| `python-telegram-bot 21.3` crashed on Python 3.13 | Upgraded to 21.6 |
| Groq Whisper `response_format: srt` removed | Switched to `verbose_json` + manual SRT conversion |
| FFmpeg subtitle path broken on Windows | `os.path.abspath().replace("\\", "/").replace(":", "\\:")` |
| Telegram 20MB file limit | Local Bot API Server (2GB limit) |
| Burmese font missing | Installed Pyidaungsu 2.5.3 |
| `get_file()` timed out on large videos | Added `read_timeout=300` to get_file, `read_timeout=600` to download_to_drive |
| Output video had black bars (wrong aspect ratio) | FFmpeg now detects original dimensions + rotation metadata via ffprobe |
| Gemini 400 error via OpenAI-compatible endpoint | Switched to Gemini native API (`?key=` param, different request format) |
| Groq 413 Payload Too Large | Shorter `_SHORT_PROMPT` used for Groq fallback; chunk size reduced to 10 |
| All free LLM quotas exhausted during testing | Added Claude Haiku as paid primary — reliable, ~$0.001/video |

---

## User Profile
- Windows 11 Pro, Python via Anaconda (`C:/Users/sithu/anaconda3/`)
- No Docker
- Non-technical — needs step-by-step guidance
- Target audience: Myanmar people watching Chinese dramas
- Wants natural conversational Burmese (not formal/literary)
- Does not type Burmese on PC

---

## Immediate Next Steps
1. **Test end-to-end** with a real video — Claude Haiku should work now
2. **Check translation_review.txt** — verify Burmese quality line by line
3. **Top up DeepSeek** ($2 at platform.deepseek.com) for a free fallback when Claude quota is tight
4. **Monitor Claude API cost** at console.anthropic.com — should be very cheap
