"""
core/voiceover.py — Voice over mode:
  Original audio kept throughout.
  Burmese subtitles burned ONLY on character dialogue lines (not narrator).
"""
import logging

from models.subtitle import SubtitleEntry
from core.assembler import burn_subs

logger = logging.getLogger(__name__)

_DIALOGUE_MARKERS = [
    "i ", "i'", "i\u2019", "you ", "me ", "my ", "your ",
    "we ", "our ", "us ", "let's", "can you", "do you",
    "are you", "will you", "have you", "did you", "don't you",
]


def _is_dialogue(entry: SubtitleEntry) -> bool:
    text = (entry.english or entry.text).lower()
    return any(m in text for m in _DIALOGUE_MARKERS)


async def generate_voiceover(
    translated_entries: list[SubtitleEntry],
    is_burmese: bool,
    video_path: str,
    output_path: str,
    srt_path: str | None = None,
) -> str:
    """
    Burns Burmese subtitles for dialogue lines only.
    Original audio is untouched.
    """
    from models.subtitle import rebuild

    if not srt_path:
        raise RuntimeError("srt_path required for voiceover subtitle burn")

    # Filter to dialogue entries only
    dialogue_entries = [e for e in translated_entries if _is_dialogue(e)]
    narrator_count   = len(translated_entries) - len(dialogue_entries)
    logger.info(f"Dialogue: {len(dialogue_entries)} lines | Narrator (skipped): {narrator_count} lines")

    # Rebuild SRT with dialogue lines only
    dialogue_srt = srt_path.replace(".srt", "_dialogue.srt")
    rebuild(dialogue_entries, dialogue_srt, use_english=not is_burmese)

    # Burn subtitles into video (original audio preserved by assembler)
    return await burn_subs(video_path, dialogue_srt, output_path=output_path)
