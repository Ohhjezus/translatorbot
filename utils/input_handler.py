"""
utils/input_handler.py — Detect and route Telegram message input types.
"""
import re

# Any http/https URL — yt-dlp supports 1000+ sites
_URL_RE = re.compile(r'https?://\S+', re.IGNORECASE)

_VIDEO_EXTS = (
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm",
    ".m4v", ".3gp", ".ts", ".mts", ".m2ts", ".vob", ".rm",
    ".rmvb", ".divx", ".f4v", ".mpg", ".mpeg", ".ogv",
)


def extract_url(text: str) -> str | None:
    """Extract the first URL from text, or None."""
    m = _URL_RE.search(text.strip())
    return m.group(0) if m else None


def get_input_type(message) -> str:
    """Returns 'url', 'video_file', or 'unsupported'."""
    if message.text:
        if extract_url(message.text):
            return "url"

    if message.video:
        return "video_file"

    if message.document:
        mime = message.document.mime_type or ""
        name = message.document.file_name or ""
        if mime.startswith("video/") or name.lower().endswith(_VIDEO_EXTS):
            return "video_file"

    # Forwarded video/document
    if message.forward_origin:
        if message.video:
            return "video_file"
        if message.document:
            mime = (message.document.mime_type or "")
            name = (message.document.file_name or "")
            if mime.startswith("video/") or name.lower().endswith(_VIDEO_EXTS):
                return "video_file"

    return "unsupported"
