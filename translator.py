"""
translator.py — Translate subtitle chunks to Burmese via OpenRouter.
Uses cheap/free models for bulk translation.
"""
import asyncio
import logging

import httpx

from config import OPENROUTER_API_KEY, OPENROUTER_URL, TRANSLATION_MODEL, CHUNK_SIZE
from srt_parser import SubtitleEntry, chunk_entries, entries_to_text_block, apply_translations

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a professional movie subtitle translator. Translate the following subtitle lines to Burmese (Myanmar language).

RULES:
1. Translate ONLY the text after the | symbol on each line.
2. Keep the exact same numbering format: "NUMBER|translated text"
3. Preserve the meaning, tone, and emotion of the original dialogue.
4. Use natural, conversational Burmese — not formal/literary style.
5. Keep translations concise (subtitles need to be readable quickly).
6. Do NOT add explanations, notes, or extra text.
7. Do NOT skip any lines — translate every single one.
8. If a line contains a name, keep the name in English/original script.

INPUT FORMAT:
1|Hello, how are you?
2|I'm fine, thanks.

OUTPUT FORMAT:
1|ဟယ်လို၊ နေကောင်းလား?
2|ကောင်းပါတယ်၊ ကျေးဇူးတင်ပါတယ်။"""


async def translate_chunk(entries: list[SubtitleEntry], retry_count: int = 3) -> list[SubtitleEntry]:
    """Translate a chunk of subtitle entries via OpenRouter."""
    text_block = entries_to_text_block(entries)

    payload = {
        "model": TRANSLATION_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text_block}
        ],
        "temperature": 0.3,  # low temp for consistent translations
        "max_tokens": 4000,
    }

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://movie-translator-bot.com",
        "X-Title": "Movie Translator Bot",
    }

    for attempt in range(retry_count):
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    OPENROUTER_URL,
                    headers=headers,
                    json=payload
                )

            if response.status_code != 200:
                logger.warning(f"OpenRouter error (attempt {attempt+1}): {response.status_code}")
                if attempt < retry_count - 1:
                    await asyncio.sleep(2 ** attempt)  # exponential backoff
                    continue
                raise RuntimeError(f"OpenRouter failed: {response.text}")

            data = response.json()
            translated_text = data["choices"][0]["message"]["content"]

            # Apply translations back to entries
            return apply_translations(entries, translated_text)

        except httpx.TimeoutException:
            logger.warning(f"Timeout on attempt {attempt+1}")
            if attempt < retry_count - 1:
                await asyncio.sleep(2 ** attempt)
                continue
            raise

    return entries  # fallback: return untranslated


async def translate_all(entries: list[SubtitleEntry]) -> list[SubtitleEntry]:
    """
    Translate all subtitle entries in chunks.
    Processes chunks sequentially to respect rate limits on free models.
    """
    chunks = chunk_entries(entries, chunk_size=CHUNK_SIZE)
    translated_entries = []

    logger.info(f"Translating {len(entries)} subtitles in {len(chunks)} chunks...")

    for i, chunk in enumerate(chunks):
        logger.info(f"  Translating chunk {i+1}/{len(chunks)} ({len(chunk)} lines)")

        translated_chunk = await translate_chunk(chunk)
        translated_entries.extend(translated_chunk)

        # Small delay between chunks to avoid rate limiting
        if i < len(chunks) - 1:
            await asyncio.sleep(1)

    logger.info(f"Translation complete: {len(translated_entries)} lines")
    return translated_entries
