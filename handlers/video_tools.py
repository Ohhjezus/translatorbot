"""
handlers/video_tools.py — Video utility commands.

/info    — show video metadata
/trim    — trim to time range:  /trim 0:30 2:00
/compress — compress to smaller size
/audio   — extract audio as MP3

All commands operate on the last video the user sent through the bot,
stored in context.user_data["last_video_path"].
"""
import asyncio
import logging
import os
import subprocess

from telegram import Update
from telegram.ext import ContextTypes

from config import OUTPUT_DIR
from utils.delivery import send, cleanup
from utils.stats import track_user

logger = logging.getLogger(__name__)

_LAST_VIDEO_KEY = "last_video_path"


def store_last_video(context, video_path: str) -> None:
    context.user_data[_LAST_VIDEO_KEY] = video_path


def _get_last_video(context) -> str | None:
    return context.user_data.get(_LAST_VIDEO_KEY)


def _parse_time(t: str) -> float:
    """Parse time string like 1:30, 0:01:30, or 90 into seconds."""
    t = t.strip()
    parts = t.split(":")
    try:
        if len(parts) == 1:
            return float(parts[0])
        elif len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        else:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    except ValueError:
        raise ValueError(f"Invalid time format: {t}")


async def _run_ffprobe(video_path: str, entries: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error",
        "-show_entries", entries,
        "-of", "default=noprint_wrappers=1",
        video_path,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    out, _ = await proc.communicate()
    return out.decode().strip()


# ── /info ──────────────────────────────────────────────────────────────────

async def cmd_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    video_path = _get_last_video(context)
    if not video_path or not os.path.exists(video_path):
        await update.message.reply_text("❌ Video မရှိပါ။ Video တစ်ခု ပို့ပြီး ထပ်ကြိုးစားပါ။")
        return

    track_user(update.effective_user.id, update.effective_user.username, "videos")

    video_info = await _run_ffprobe(video_path, "stream=width,height,codec_name,r_frame_rate:format=duration,size,bit_rate")

    info = {}
    for line in video_info.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip()

    duration_s = float(info.get("duration", 0))
    m, s = divmod(int(duration_s), 60)
    h, m = divmod(m, 60)
    duration_str = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

    size_bytes = int(info.get("size", 0))
    size_mb = size_bytes / 1024 / 1024

    width  = info.get("width", "?")
    height = info.get("height", "?")
    codec  = info.get("codec_name", "?")
    fps_raw = info.get("r_frame_rate", "0/1")
    try:
        num, den = fps_raw.split("/")
        fps = f"{int(num) // int(den)} fps"
    except Exception:
        fps = fps_raw

    filename = os.path.basename(video_path)

    await update.message.reply_text(
        f"ℹ️ *Video Info*\n\n"
        f"📄 File: `{filename}`\n"
        f"⏱ Duration: `{duration_str}`\n"
        f"📐 Resolution: `{width}×{height}`\n"
        f"🎞 Codec: `{codec}` @ `{fps}`\n"
        f"💾 Size: `{size_mb:.1f} MB`",
        parse_mode="Markdown"
    )


# ── /trim ──────────────────────────────────────────────────────────────────

async def cmd_trim(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    video_path = _get_last_video(context)
    if not video_path or not os.path.exists(video_path):
        await update.message.reply_text("❌ Video မရှိပါ။ Video တစ်ခု ပို့ပြီး ထပ်ကြိုးစားပါ။")
        return

    if len(context.args) < 2:
        await update.message.reply_text(
            "✂️ *Trim usage:*\n`/trim <start> <end>`\n\n"
            "Examples:\n"
            "`/trim 0:30 2:00`\n"
            "`/trim 90 180`\n"
            "`/trim 0:01:30 0:03:00`",
            parse_mode="Markdown"
        )
        return

    try:
        start_s = _parse_time(context.args[0])
        end_s   = _parse_time(context.args[1])
    except ValueError as e:
        await update.message.reply_text(f"❌ {e}")
        return

    if end_s <= start_s:
        await update.message.reply_text("❌ End time must be after start time.")
        return

    status = await update.message.reply_text(f"✂️ Trimming {context.args[0]} → {context.args[1]}...")

    filename = os.path.splitext(os.path.basename(video_path))[0]
    output_path = os.path.join(OUTPUT_DIR, f"{filename}_trim.mp4")

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start_s), "-i", video_path,
        "-t", str(end_s - start_s),
        "-c:v", "libx264", "-crf", "23", "-preset", "fast",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        output_path,
    ]

    proc = await asyncio.create_subprocess_exec(*cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        await status.edit_text(f"❌ Trim failed:\n{stderr.decode()[-500:]}")
        return

    track_user(update.effective_user.id, update.effective_user.username, "trims")
    await status.edit_text("📤 ပို့နေပါပြီ...")
    await send(context, update.effective_chat.id, output_path)
    await status.edit_text("✅ Trim ပြီးပါပြီ!")
    if os.path.exists(output_path):
        os.remove(output_path)


# ── /compress ──────────────────────────────────────────────────────────────

async def cmd_compress(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    video_path = _get_last_video(context)
    if not video_path or not os.path.exists(video_path):
        await update.message.reply_text("❌ Video မရှိပါ။ Video တစ်ခု ပို့ပြီး ထပ်ကြိုးစားပါ။")
        return

    # Parse optional target size arg: /compress 720p or /compress 50mb
    target = (context.args[0].lower() if context.args else "720p")

    scale_map = {"480p": "854:480", "720p": "1280:720", "1080p": "1920:1080"}
    scale = scale_map.get(target, "1280:720")
    crf   = "28"

    status = await update.message.reply_text(f"📦 Compressing to {target}...")

    filename = os.path.splitext(os.path.basename(video_path))[0]
    output_path = os.path.join(OUTPUT_DIR, f"{filename}_compressed.mp4")

    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vf", f"scale={scale}:force_original_aspect_ratio=decrease",
        "-c:v", "libx264", "-crf", crf, "-preset", "medium",
        "-c:a", "aac", "-b:a", "96k",
        "-movflags", "+faststart",
        output_path,
    ]

    proc = await asyncio.create_subprocess_exec(*cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        await status.edit_text(f"❌ Compress failed:\n{stderr.decode()[-500:]}")
        return

    size_mb = os.path.getsize(output_path) / 1024 / 1024
    track_user(update.effective_user.id, update.effective_user.username, "compressions")
    await status.edit_text(f"📤 ပို့နေပါပြီ... ({size_mb:.1f} MB)")
    await send(context, update.effective_chat.id, output_path)
    await status.edit_text("✅ Compress ပြီးပါပြီ!")
    if os.path.exists(output_path):
        os.remove(output_path)


# ── /audio ─────────────────────────────────────────────────────────────────

async def cmd_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    video_path = _get_last_video(context)
    if not video_path or not os.path.exists(video_path):
        await update.message.reply_text("❌ Video မရှိပါ။ Video တစ်ခု ပို့ပြီး ထပ်ကြိုးစားပါ။")
        return

    status = await update.message.reply_text("🎵 Audio ထုတ်နေပါပြီ...")

    filename = os.path.splitext(os.path.basename(video_path))[0]
    output_path = os.path.join(OUTPUT_DIR, f"{filename}.mp3")

    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-c:a", "libmp3lame", "-b:a", "192k",
        output_path,
    ]

    proc = await asyncio.create_subprocess_exec(*cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        await status.edit_text(f"❌ Audio extract failed:\n{stderr.decode()[-500:]}")
        return

    size_mb = os.path.getsize(output_path) / 1024 / 1024
    track_user(update.effective_user.id, update.effective_user.username, "audio_extracts")
    await status.edit_text(f"📤 Audio ပို့နေပါပြီ... ({size_mb:.1f} MB)")
    await context.bot.send_audio(
        chat_id=update.effective_chat.id,
        audio=open(output_path, "rb"),
        filename=f"{filename}.mp3",
    )
    await status.edit_text("✅ Audio ထုတ်ပြီးပါပြီ!")
    if os.path.exists(output_path):
        os.remove(output_path)
