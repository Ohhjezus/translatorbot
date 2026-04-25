"""
core/assembler.py — Burn subtitles into video at 80% from top. No blur.
"""
import asyncio
import logging
import os
import shutil
import subprocess
import tempfile

import pysrt

from config import OUTPUT_DIR, BURMESE_FONT

logger = logging.getLogger(__name__)

_FONT_NAME       = "Pyidaungsu"
_FONT_SIZE_SUB   = 42
_FONT_SIZE_CREDIT = 20
_BOT_CREDIT      = "@burmese_sub_bot"

# subtitle bottom at 80% from top = 20% margin from bottom (MarginV in _build_ass)


def _ms_to_ass(ms: int) -> str:
    cs = (ms % 1000) // 10
    s  = (ms // 1000) % 60
    m  = (ms // 60000) % 60
    h  = ms // 3600000
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


async def _video_size(video_path: str) -> tuple[int, int]:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "default=noprint_wrappers=1",
        video_path,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    out, _ = await proc.communicate()
    info = out.decode()
    w = int(next((l.split("=")[1] for l in info.splitlines() if l.startswith("width=")),  "1280"))
    h = int(next((l.split("=")[1] for l in info.splitlines() if l.startswith("height=")), "720"))
    return w, h


async def get_duration(video_path: str) -> float:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    out, _ = await proc.communicate()
    return float(out.decode().strip())


def _build_ass(srt_path: str, ass_path: str, vid_w: int, vid_h: int, duration_ms: int) -> None:
    subs = pysrt.open(srt_path, encoding="utf-8")

    # Alignment=2 (bottom-center) + MarginV from bottom.
    # Chinese subtitle sits at ~72% from top.
    # Burmese goes BELOW it: bottom of text at ~88% → 12% from bottom
    # Credit at ~94% → 6% from bottom
    sub_margin    = int(vid_h * 0.12)
    credit_margin = int(vid_h * 0.06)

    with open(ass_path, "w", encoding="utf-8-sig") as f:
        f.write(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {vid_w}
PlayResY: {vid_h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{_FONT_NAME},{_FONT_SIZE_SUB},&H00FFFFFF,&H000000FF,&H00000000,&HFF000000,0,0,0,0,100,100,0,0,1,3,0,2,20,20,{sub_margin},1
Style: Credit,Arial,{_FONT_SIZE_CREDIT},&H0000FFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,10,10,{credit_margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""")
        end_ts = _ms_to_ass(max(duration_ms, 1000))

        # Bot credit — full video duration, no \pos override
        f.write(f"Dialogue: 0,0:00:00.00,{end_ts},Credit,,0,0,0,,{_BOT_CREDIT}\n")

        # Burmese subtitles — no \pos override, style MarginV controls position
        for sub in subs:
            text  = sub.text.strip().replace("\n", "\\N")
            start = _ms_to_ass(sub.start.ordinal)
            end   = _ms_to_ass(sub.end.ordinal)
            f.write(f"Dialogue: 0,{start},{end},Sub,,0,0,0,,{text}\n")


async def burn_subs(video_path: str, srt_path: str, output_path: str | None = None) -> str:
    filename    = os.path.splitext(os.path.basename(video_path))[0]
    if output_path is None:
        output_path = os.path.join(OUTPUT_DIR, f"{filename}_translated.mp4")

    vid_w, vid_h = await _video_size(video_path)
    logger.info(f"Video: {vid_w}x{vid_h}")

    duration_ms = 0
    try:
        duration_ms = int(await get_duration(video_path) * 1000)
    except Exception:
        pass

    tmp_dir = tempfile.mkdtemp(dir=".")
    try:
        ass_path  = os.path.join(tmp_dir, "subs.ass")
        font_dest = os.path.join(tmp_dir, "font.ttf")
        shutil.copy(BURMESE_FONT, font_dest)
        rel_dir = os.path.relpath(tmp_dir).replace("\\", "/")
        rel_ass = f"{rel_dir}/subs.ass"

        _build_ass(srt_path, ass_path, vid_w, vid_h, duration_ms)

        cmd = [
            "ffmpeg", "-y", "-i", video_path,
            "-vf", f"ass={rel_ass}:fontsdir={rel_dir}",
            "-map", "0:v", "-map", "0:a?",
            "-c:v", "libx264", "-crf", "23", "-preset", "medium",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg failed:\n{stderr.decode()[-2000:]}")
        if not os.path.exists(output_path):
            raise FileNotFoundError("Output not created")

        logger.info(f"Done: {output_path}")
        return output_path

    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
