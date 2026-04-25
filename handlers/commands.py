"""
handlers/commands.py — /start, /help
"""
from telegram import Update
from telegram.ext import ContextTypes


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🎬 မင်္ဂလာပါ! Movie Translator Bot!\n\n"
        "📤 *Translation:*\n"
        "  YouTube URL (သို့) Video file ပို့ပါ\n"
        "  → ဘာသာ ရွေးပါ: 🇬🇧 English / 🇲🇲 Burmese\n\n"
        "🛠 *Video Tools:*\n"
        "  /info — Video အချက်အလက် ကြည့်ရန်\n"
        "  /trim 0:30 2:00 — Video ဖြတ်ရန်\n"
        "  /compress 720p — Video ချုံ့ရန်\n"
        "  /audio — Audio MP3 ထုတ်ရန်\n\n"
        "/help — အသေးစိတ် ကြည့်ရန်",
        parse_mode="Markdown"
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "📋 *အသုံးပြုနည်း*\n\n"
        "🌐 *Translation:*\n"
        "• YouTube link (သို့) Video file ပို့ပါ\n"
        "• Download → Transcribe → ဘာသာ ရွေး\n"
        "• ⏱ ကြာချိန်: 2–15 မိနစ်\n"
        "• 📏 File size: 2GB အထိ\n\n"
        "🛠 *Video Tools* _(video ပို့ပြီးမှ သုံးနိုင်)_:\n"
        "• `/info` — duration, resolution, size\n"
        "• `/trim 0:30 2:00` — ဒီ range ဖြတ်ပါ\n"
        "• `/compress 720p` — 480p / 720p / 1080p\n"
        "• `/audio` — MP3 ထုတ်ပါ\n\n"
        "👤 *Other:*\n"
        "• `/myid` — သင့် Telegram ID",
        parse_mode="Markdown"
    )
