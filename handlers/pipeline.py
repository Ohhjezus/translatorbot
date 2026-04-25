"""
handlers/pipeline.py — Three-phase pipeline.
  Phase 1: download + transcribe → language buttons
  Phase 2: language chosen      → action buttons (Translate / Voice Over)
  Phase 3: action chosen        → run translate or voice-over + deliver
"""
import logging
import os
import time

import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from config import DOWNLOAD_DIR, TELEGRAM_BOT_TOKEN, LOCAL_API_BASE
from utils.input_handler import get_input_type, extract_url
from core import downloader, transcriber, translator, assembler
from models.subtitle import parse, rebuild
from utils.delivery import send, cleanup
from utils.stats import track_user
from handlers.video_tools import store_last_video

logger = logging.getLogger(__name__)

_STATE_KEY = "pipeline_state"


async def _download_file(file_id: str, output_path: str) -> None:
    """Download a Telegram file via local Bot API server directly."""
    base = LOCAL_API_BASE
    token = TELEGRAM_BOT_TOKEN
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.get(f"{base}/bot{token}/getFile", params={"file_id": file_id})
    if r.status_code != 200:
        raise RuntimeError(f"getFile failed: {r.text[:300]}")
    file_path = r.json()["result"]["file_path"]
    async with httpx.AsyncClient(timeout=600) as client:
        r = await client.get(f"{base}/file/bot{token}/{file_path}")
    if r.status_code != 200:
        raise RuntimeError(f"File download failed: {r.status_code}")
    with open(output_path, "wb") as f:
        f.write(r.content)


def _fmt_time(seconds: float) -> str:
    m = int(seconds) // 60
    s = int(seconds) % 60
    return f"{m}m {s}s" if m else f"{s}s"


def _bar(pct: int, width: int = 10) -> str:
    filled = int(width * pct / 100)
    return "█" * filled + "░" * (width - filled)


def _step(pct: int, label: str) -> str:
    return f"{_bar(pct)} {pct}%\n{label}"


# ── Phase 1: Acquire + Transcribe ──────────────────────────────────────────

async def process_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    chat_id = message.chat_id
    input_type = get_input_type(message)

    if input_type == "unsupported":
        await message.reply_text(
            "❌ ဒီ format ကို support မလုပ်ပါ။\n\n"
            "✅ လက်ခံသည်:\n"
            "• Video file (mp4, mkv, avi, mov ...)\n"
            "• YouTube, TikTok, Facebook, Instagram URL\n"
            "• Forwarded video messages"
        )
        return

    TELEGRAM_DOWNLOAD_LIMIT = 2 * 1024 * 1024 * 1024
    if input_type == "video_file":
        media = message.video or message.document
        if media and media.file_size and media.file_size > TELEGRAM_DOWNLOAD_LIMIT:
            size_mb = media.file_size / 1024 / 1024
            await message.reply_text(
                f"❌ File size {size_mb:.0f} MB — 2 GB အထက်သည် လက်ခံ၍မရပါ။"
            )
            return

    start_time = time.time()
    status = await message.reply_text(_step(0, "⏳ စတင်နေပါပြီ..."))

    try:
        video_path = None
        srt_path = None

        # Step 1 — Download (0→35%)
        if input_type == "url":
            url = extract_url(message.text)
            site = _site_name(url)
            await status.edit_text(_step(5, f"📥 {site} မှ download လုပ်နေပါပြီ..."))
            video_path, srt_path = await downloader.download(url)

        elif input_type == "video_file":
            is_forwarded = bool(message.forward_origin)
            label = "Forwarded video" if is_forwarded else "Video file"
            await status.edit_text(_step(5, f"📥 {label} ကို download လုပ်နေပါပြီ..."))
            media = message.video or message.document
            filename = getattr(media, "file_name", None) or f"video_{message.message_id}.mp4"
            video_path = os.path.join(DOWNLOAD_DIR, filename)

            # Try PTB download first, fall back to direct local API download
            try:
                file = await media.get_file(read_timeout=300)
                await file.download_to_drive(video_path, read_timeout=600)
            except Exception as e:
                logger.warning(f"PTB download failed ({e}), trying local API direct download...")
                await status.edit_text(_step(5, f"📥 {label} ကို ပြန်ကြိုးစားနေပါပြီ..."))
                await _download_file(media.file_id, video_path)

        logger.info(f"Video: {video_path} | SRT: {srt_path}")
        store_last_video(context, video_path)
        track_user(message.from_user.id, message.from_user.username, "videos")
        await status.edit_text(_step(35, "✅ Video ရပါပြီ။"))

        # Step 2 — Transcribe (35→80%)
        if srt_path is None:
            await status.edit_text(_step(40, "🎤 Audio မှ subtitle ထုတ်နေပါပြီ... (Whisper)"))
            srt_path = await transcriber.transcribe(video_path)

        await status.edit_text(_step(80, "📝 Subtitle ဖတ်နေပါပြီ..."))

        # Step 3 — Parse (80→100%)
        entries = parse(srt_path)
        logger.info(f"Parsed {len(entries)} subtitle entries")

        if not entries:
            await status.edit_text("❌ Subtitle ရှာမတွေ့ပါ။ Video မှာ dialogue ရှိပါသလား?")
            return

        elapsed = _fmt_time(time.time() - start_time)

        context.user_data[_STATE_KEY] = {
            "video_path": video_path,
            "srt_path": srt_path,
            "entries": entries,
            "start_time": start_time,
        }

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("🇬🇧 English", callback_data="lang_english"),
            InlineKeyboardButton("🇲🇲 Burmese", callback_data="lang_burmese"),
        ]])

        await status.edit_text(
            f"{_bar(100)} 100%\n"
            f"✅ Subtitle {len(entries)} ကြောင်း ရပါပြီ။ ({elapsed})\n\n"
            f"📌 ဘယ်ဘာသာနဲ့ subtitle ထည့်မလဲ ရွေးပါ:",
            reply_markup=keyboard,
        )

    except Exception as e:
        logger.error(f"Phase 1 error: {e}", exc_info=True)
        msg = str(e)
        if msg.startswith("❌"):
            await status.edit_text(msg[:600])
        else:
            await status.edit_text(
                f"❌ Error ဖြစ်ပါတယ်: {msg[:200]}\n\nပြန်ကြိုးစားပါ (သို့) /help ကြည့်ပါ။"
            )


def _site_name(url: str) -> str:
    url = url.lower()
    if "youtube" in url or "youtu.be" in url:  return "YouTube"
    if "tiktok" in url:                         return "TikTok"
    if "facebook" in url or "fb.com" in url:   return "Facebook"
    if "instagram" in url:                      return "Instagram"
    if "twitter" in url or "x.com" in url:     return "Twitter/X"
    if "bilibili" in url:                       return "Bilibili"
    if "vimeo" in url:                          return "Vimeo"
    return "URL"


# ── Phase 2: Language chosen → show action buttons ──────────────────────────

async def handle_language_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    state = context.user_data.get(_STATE_KEY)
    if not state:
        await query.edit_message_text("❌ Session expired. ဖိုင်ကို ပြန်ပို့ပါ။")
        return

    # Save language into state (keep state alive for Phase 3)
    state["language"] = query.data
    is_burmese = (query.data == "lang_burmese")
    lang_label = "Burmese (မြန်မာ)" if is_burmese else "English"
    entries    = state["entries"]

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🎬 Translate", callback_data="action_translate"),
    ]])

    await query.edit_message_text(
        f"✅ ဘာသာ: {lang_label}  |  📝 {len(entries)} ကြောင်း\n\n"
        f"📌 Translate လုပ်ရန် အတည်ပြုပါ:",
        reply_markup=keyboard,
    )


# ── Phase 3: Action chosen → translate or voice-over ────────────────────────

async def handle_action_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    action = query.data          # "action_translate" | "action_voiceover"
    state  = context.user_data.get(_STATE_KEY)
    if not state:
        await query.edit_message_text("❌ Session expired. ဖိုင်ကို ပြန်ပို့ပါ။")
        return

    video_path = state["video_path"]
    srt_path   = state["srt_path"]
    entries    = state["entries"]
    start_time = state["start_time"]
    language   = state.get("language", "lang_burmese")
    context.user_data.pop(_STATE_KEY, None)

    is_burmese = (language == "lang_burmese")
    lang_label = "Burmese (မြန်မာ)" if is_burmese else "English"
    direction  = "CN→EN→MM" if is_burmese else "CN→EN"
    chat_id    = query.message.chat_id

    async def on_progress(chunk_pct: int, chunk_i: int, total: int) -> None:
        overall = int(chunk_pct * 0.55)
        await query.edit_message_text(
            _step(overall, f"🔄 ဘာသာပြန်နေပါပြီ... ({direction})  Chunk {chunk_i}/{total}")
        )

    try:
        # ── Common: translate ─────────────────────────────────────────────────
        await query.edit_message_text(
            _step(2, f"🔄 ဘာသာပြန်ရန် ပြင်ဆင်နေပါသည်... ({direction}, {len(entries)} lines)")
        )
        translated_entries = await translator.translate_all(entries, on_progress=on_progress)

        suffix = "_burmese.srt" if is_burmese else "_english.srt"
        translated_srt = srt_path.replace(".srt", suffix)
        rebuild(translated_entries, translated_srt, use_english=not is_burmese)

        # Review txt
        review_path = srt_path.replace(".srt", "_review.txt")
        with open(review_path, "w", encoding="utf-8") as f:
            for e in translated_entries:
                f.write(f"[{e.index}] {e.start} --> {e.end}\n"
                        f"  CN: {e.text}\n  EN: {e.english}\n  MM: {e.translated}\n\n")

        elapsed = _fmt_time(time.time() - start_time)

        # ── Burn subtitles into video ─────────────────────────────────────────
        await query.edit_message_text(
            _step(60, f"🎬 Video ထဲ subtitle ထည့်နေပါပြီ... (FFmpeg)\n   {elapsed} ကြာပါပြီ")
        )
        output_path = await assembler.burn_subs(video_path, translated_srt)

        # ── Send ──────────────────────────────────────────────────────────────
        elapsed = _fmt_time(time.time() - start_time)
        await query.edit_message_text(
            _step(87, f"📤 Video ပို့နေပါပြီ...\n   {elapsed} ကြာပါပြီ")
        )
        await send(context, chat_id, output_path)

        await context.bot.send_document(
            chat_id=chat_id,
            document=open(review_path, "rb"),
            filename="translation_review.txt",
            caption="📄 Translation review (CN→EN→MM)",
        )

        track_user(query.from_user.id, query.from_user.username, "translations")
        total_time = _fmt_time(time.time() - start_time)
        action_label = "Subtitle burned"
        await query.edit_message_text(
            f"{_bar(100)} 100%\n✅ ပြီးပါပြီ!\n\n"
            f"🌐 ဘာသာ: {lang_label}\n"
            f"🎬 Action: {action_label}\n"
            f"📝 Subtitle: {len(translated_entries)} ကြောင်း\n"
            f"⏱ စုစုပေါင်း ကြာချိန်: {total_time}"
        )

        await cleanup(video_path, srt_path, translated_srt, output_path)
        for p in [review_path]:
            if os.path.exists(p):
                os.remove(p)

    except Exception as e:
        logger.error(f"Phase 3 error: {e}", exc_info=True)
        msg = str(e)
        if msg.startswith("❌"):
            await query.edit_message_text(msg[:600])
        else:
            await query.edit_message_text(
                f"❌ Error ဖြစ်ပါတယ်: {msg[:200]}\n\nပြန်ကြိုးစားပါ (သို့) /help ကြည့်ပါ။"
            )
