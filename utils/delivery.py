"""
utils/delivery.py — Send final video to Telegram. Auto-compresses if > 50 MB.
"""
import asyncio
import logging
import os
import subprocess

from config import MAX_TELEGRAM_FILE_SIZE

logger = logging.getLogger(__name__)


async def compress_video(video_path: str, target_size_mb: int = 48) -> str:
    output_path = video_path.replace(".mp4", "_compressed.mp4")

    probe = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    stdout, _ = await probe.communicate()
    duration = float(stdout.decode().strip())

    target_bitrate = max(200, int((target_size_mb * 8192) / duration - 128))

    process = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-i", video_path,
        "-c:v", "libx264",
        "-b:v", f"{target_bitrate}k",
        "-maxrate", f"{int(target_bitrate * 1.5)}k",
        "-bufsize", f"{target_bitrate * 2}k",
        "-preset", "fast",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        output_path,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    await process.communicate()

    return output_path if os.path.exists(output_path) else video_path


async def send(context, chat_id: int, video_path: str) -> None:
    file_size = os.path.getsize(video_path)
    send_path = video_path

    if file_size >= MAX_TELEGRAM_FILE_SIZE:
        logger.info(f"Compressing ({file_size / 1024 / 1024:.1f} MB)...")
        send_path = await compress_video(video_path)
        new_size = os.path.getsize(send_path)
        logger.info(f"Compressed: {file_size / 1024 / 1024:.1f} MB → {new_size / 1024 / 1024:.1f} MB")

        if new_size >= MAX_TELEGRAM_FILE_SIZE:
            await context.bot.send_message(
                chat_id=chat_id,
                text="⚠️ Video ဖိုင်ကြီးလွန်းပြီး compress လုပ်လို့မရပါ။\nပိုတိုတဲ့ video နဲ့ ပြန်ကြိုးစားပါ။",
            )
            return

    logger.info(f"Sending video ({os.path.getsize(send_path) / 1024 / 1024:.1f} MB)")
    with open(send_path, "rb") as f:
        await context.bot.send_video(
            chat_id=chat_id,
            video=f,
            caption="✅ ဘာသာပြန်ပြီးပါပြီ! (Translation complete!)",
            supports_streaming=True,
        )

    if send_path != video_path and os.path.exists(send_path):
        os.remove(send_path)


async def cleanup(*paths: str) -> None:
    for path in paths:
        if path and os.path.exists(path):
            try:
                os.remove(path)
                logger.debug(f"Cleaned up: {path}")
            except OSError:
                pass
