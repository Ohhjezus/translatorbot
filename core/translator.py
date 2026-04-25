"""
core/translator.py — Translate subtitle chunks to English via LLM.
"""
import asyncio
import logging
import re
import unicodedata

import httpx

from config import (
    GEMINI_API_KEYS,
    GROQ_API_KEY, GROQ_LLM_URL,
    OPENROUTER_API_KEY, OPENROUTER_URL,
    CEREBRAS_API_KEY, CEREBRAS_URL,
    SAMBANOVA_API_KEY, SAMBANOVA_URL,
    CHUNK_SIZE,
)

_OR_URL = OPENROUTER_URL

_OPENAI_SERVICES = [
    {"name": "Groq-70b",        "url": GROQ_LLM_URL,   "model": "llama-3.3-70b-versatile",                 "key": GROQ_API_KEY},
    {"name": "Cerebras-Qwen",   "url": CEREBRAS_URL,   "model": "qwen-3-235b-a22b-instruct-2507",          "key": CEREBRAS_API_KEY},
    {"name": "Cerebras-120b",   "url": CEREBRAS_URL,   "model": "gpt-oss-120b",                            "key": CEREBRAS_API_KEY},
    {"name": "Cerebras-8b",     "url": CEREBRAS_URL,   "model": "llama3.1-8b",                             "key": CEREBRAS_API_KEY},
    {"name": "SambaNova-70b",   "url": SAMBANOVA_URL,  "model": "Meta-Llama-3.3-70B-Instruct",              "key": SAMBANOVA_API_KEY},
    {"name": "OR-Llama-70b",    "url": _OR_URL,        "model": "meta-llama/llama-3.3-70b-instruct:free",   "key": OPENROUTER_API_KEY},
    {"name": "OR-Qwen3",        "url": _OR_URL,        "model": "qwen/qwen3-30b-a3b:free",                  "key": OPENROUTER_API_KEY},
    {"name": "OR-Gemma27b",     "url": _OR_URL,        "model": "google/gemma-3-27b-it:free",               "key": OPENROUTER_API_KEY},
    {"name": "Groq-8b",         "url": GROQ_LLM_URL,   "model": "llama-3.1-8b-instant",                    "key": GROQ_API_KEY},
]

_SHORT_PROMPT = """You are an English subtitle translator for Chinese dramas.
RULES:
1. Translate ONLY text after the | symbol.
2. Keep format: "NUMBER|English translation"
3. Natural spoken English.
4. Keep it SHORT. Translate ALL lines. No extra words.
Example: 1|你怎么能这样对我？ → 1|How could you treat me like this?"""
from models.subtitle import (
    SubtitleEntry, chunk,
    to_text_block, to_english_block, to_bilingual_block,
    apply_translations, apply_english_translations,
)

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are an expert English subtitle translator for Chinese dramas.

STRICT RULES:
1. Translate ONLY the text after the | symbol on each line.
2. Keep the exact format: "NUMBER|English translation"
3. Output ONLY English. Never output Chinese, Burmese, or any other language.
4. Use natural spoken English — how people actually talk, not textbook language.
5. Match the emotion: angry = angry tone, sad = sad tone, sarcastic = sarcastic tone.
6. Keep it SHORT — subtitles must be readable in 2-3 seconds.
7. Translate ALL lines. Never skip one.
8. Keep character names as-is (don't translate names).
9. Do NOT add brackets, narrator notes, or extra words. Just translate.

EXAMPLES:
1|你怎么能这样对我？
1|How could you treat me like this?

2|我爱你
2|I love you.

3|你走吧
3|Just go.

4|对不起
4|I'm sorry.

5|没关系
5|It's fine.

6|不可能！
6|Impossible!

7|你骗我
7|You lied to me.

8|闭嘴！
8|Shut up!

9|我们分手吧
9|Let's break up.

10|你让我失望了
10|You really disappointed me."""


_BURMESE_SYSTEM_PROMPT = """သင်သည် မြန်မာဘာသာ subtitle ဘာသာပြန်သူ ကျွမ်းကျင်သူဖြစ်သည်။ တရုတ်ဇာတ်လမ်းများအတွက် မြန်မာဘာသာပြန်သည်။

INPUT FORMAT:  နံပါတ်|အင်္ဂလိပ်ဘာသာ
OUTPUT FORMAT: နံပါတ်|မြန်မာဘာသာ   ← output တွင် | သင်္ကေတ တစ်ခုသာ ထားပါ

အင်္ဂလိပ်မှ မြန်မာဘာသာသို့ ဘာသာပြန်ပါ။
OUTPUT တွင် အင်္ဂလိပ်/နံပါတ် မထည့်ပါနှင့် — မြန်မာ script သာ။
ဇာတ်လမ်းဆန်ဆန်၊ ဝတ္ထုဆန်ဆန် မြန်မာစကား သုံးပါ — ရိုးရိုးဘဝ မြန်မာပြောဆိုပုံ။

ပုံစံ စည်းကမ်းများ:
1. မြန်မာ Myanmar script သာ output ထုတ်ပါ။ တရုတ်/အင်္ဂလိပ် မထည့်ပါနှင့်။
2. ပုံစံ: "နံပါတ်|မြန်မာဘာသာ" — မျဉ်းတိုင်းကို ဘာသာပြန်ပါ၊ မကျော်ပါနှင့်။
3. တိုတိုထားပါ — subtitle ၂-၃ စက္ကန့်အတွင်း ဖတ်နိုင်ရမည်။
4. ဇာတ်ကောင်အမည်/နေရာ မဘာသာပြန်ပါနှင့်။
5. စိတ်ခံစားချက်နှင့် ကိုက်ညှိပါ — ဒေါသ/ဝမ်းနည်း/သရော် tone ပြောင်းပါ။

===  ကိုယ်ပိုင်ဘာသာ (PRONOUNS) ===
- သူမ မသုံးပါနှင့် — "သူ" သာသုံးပါ (အမျိုးသမီးဖြစ်လည်း)
- 我 (female) → ကျွန်မ  |  我 (male) → ငါ
- 你 (female→male) → ရှင်  |  你 (others) → မင်း
- ကျွန်တော်/ခင်ဗျာ/ပါ မသုံးပါနှင့်

=== ဆောင်ရွက်ပုံ ရွေးချယ်မှု ===
- 姐 (by younger sibling) → အစ်မ
- 乞丐/beggar → သူဖုန်းစား
- 管家/butler → အိမ်တော်ထိန်း
- 首富/richest man → သူဌေးကြီး
- 首夫/patriarch → ဖခင်ကြီး
- 大小姐/young mistress → အမျိုးသမီးငယ် (သို့) မိန်းမပျိုလေး — အခြေအနေပေါ်မူတည်
- reported speech (3rd person telling) → တဲ့ နဲ့ ဆုံးပါ (ဥပမာ: ကုနိုင်တယ်တဲ့)
- proper nouns → Burmese ဖတ်ရသံနဲ့ ကိုးကားချင်းထဲ (ဥပမာ: "ရှား"၊ "စု")
- မျှော်လင့်တယ် → စေချင်တယ်  |  ကုသနိုင် → ကုနိုင်  |  ဝင်ရောက် → ဝင်

=== ဘဝ Expression ===
- 怎么了/什么事 → ဘာဖြစ်တာလဲ
- 没关系 → ရပါတယ် / ဘာမှမဖြစ်ဘူး
- 不可能 → မဖြစ်နိုင်ဘူး
- 滚/走开 → ထွက်သွား
- 放手 → လွှတ်လိုက်
- 算了 → ဆုံးပြီ / ပြီးတော့
- 别说了 → မပြောနဲ့တော့
- 你凭什么 → မင်းဘာအခွင့်နဲ့
- 真的吗 → အမှန်တကယ်လား
- 对不起 → တောင်းပန်တယ်
- 谢谢 → ကျေးဇူးတင်တယ်
- particle 吧 (confirmation) → နော်  |  呢 (wonder) → ရော  |  啊/哦 → context ပေါ်မူတည်
- 喂 (phone call) → ဟယ်လို  |  哎/喂 (face-to-face) → ဟေ့  (NOT "ဟုတ်မှတ်ပါဘို့")
- 好好好/好的好的 → ဟုတ်ကဲ့ / အင်းအင်း  (好 ≠ ဆိုး — ဆိုး မသုံးပါနှင့်)
- 就是啊/对啊/是啊 → ဟုတ်ပ / အဲ့ဒါပြောတာ
- 总算 → နောက်ဆုံးတော့
- 刚好 → ဆိုက်မြိုက်စွာ / အတော်ပဲ
- 急死了 → မောလိုက်တာ / အရမ်းလောနေပြီ
- 马上 → ချက်ချင်း
- 怎么还不回来 → ဘာဖြစ်လို့ မပြန်သေးတာလဲ
- 天时地利人和 → ဒီနေ့တော့ အရာရာ ညီညွတ်နေတဲ့ နေ့ပဲ
- 难得 → ရှားရှားပါးပါး

=== နေရာ / အမည် (PLACE & PROPER NOUNS) ===
- နေရာအမည် → Burmese ဖတ်ရသံနဲ့ ပြောင်း + မြန်မာ အမျိုးအစားစကား
  ဥပမာ: 岁月篮球馆 → ဆွေပြည် ဘတ်စကတ်ကွင်း  |  北京 → ပေကျင်း  |  酒店 → ဟိုတယ်
- ပုဂ္ဂိုလ်အမည် → Burmese ဖတ်ရသံသာ မဘာသာပြန်ပါ
  ဥပမာ: 双喜 → ရှွမ်းရှီ  |  铁蛋 → တျိေးတန်  |  王正 → ဝမ်ကျင်း
- "Years of Basketball Court" ကဲ့သို့ literal English translate ဘာသာပြန်မလုပ်ပါနှင့်

=== Natural Conversation Flow ===
- သငယ်ချင်းချင်း ပြောသလို casual ဘာသာပြန်ပါ — formal ပါ/သည်/ဘူးပါ ending တွေ ရှောင်ပါ
- Word-by-word translate မလုပ်ပါ — မြန်မာလူတစ်ယောက် ဒီအခြေအနေမှာ ဘာပြောမလဲ ဆိုတာ စဉ်းစားပြီး ဘာသာပြန်ပါ
- တိုတိုနှင့် သဘာဝကျကျ — subtitle တစ်ကြောင်း ၂-၃ စက္ကန့်အတွင်း ဖတ်နိုင်ရမည်
- ဝါကျ structure ကို မြန်မာ ပြောဆိုပုံနဲ့ ကိုက်ညှိပါ — Chinese/English structure ကို မကူးယူပါနှင့်
- "ကြည့်ပြီးတော့" မဟုတ်ဘဲ "ကြည့်" — ရိုးရိုးတိုတို ပြောပါ
- နော် particle — reminder/soft tone: "မြန်မြန်လာနော်" / "မေ့သွားတာမဟုတ်ဘူးနော်"
- TikTok style: တိုတို၊ punch ရှိ၊ emotion ပြ — subtitle တစ်ကြောင်း ၁ idea ပဲ

=== ဥပမာ (input → output) ===

1|A sleazy, lecherous-looking man
1|သူဖုန်းစား ယောကျာ်းတစ်ယောက်

2|Though seemingly just a beggar on the street
2|သူက လမ်းမှာ တောင်းစားနေတဲ့သူလို့ ထင်ရပေမယ့်

3|He holds a mysterious identity unknown to all
3|သူ့ရဲ့ လျှို့ဝှက်တဲ့ အထောက်အထားကို ဘယ်သူမှ မသိကြဘူး

4|But also a legendary doctor revered by millions
4|လူသန်းချီက ကိုးကွယ်တဲ့ ဆရာသမားကြီး တစ်ယောက်လည်း ဖြစ်တယ်

5|This single act of kindness moved the man deeply
5|ဒီကူညီတတ်တဲ့ စိတ်တစ်ခုကြောင့် အဲဒီယောက်ျားက ရင်ထဲ ထိသွားတယ်

6|My only wish right now is
6|အခု ကျွန်မမှာ တစ်ခုတည်းသော ဆန္ဒ ရှိတယ်

7|My sister is sick
7|ကျွန်မ အစ်မ နေမကောင်းဖြစ်နေတယ်

8|I hope she gets better
8|သူ့ကို သက်သာပျောက်ကင်း စေချင်တယ်

9|Can you do it?
9|ရှင် လုပ်နိုင်လား

10|He says he can cure my sister
10|သူက အစ်မကို ကုနိုင်တယ်တဲ့

11|The patriarch grew angrier with each word
11|စကားတစ်ခွန်းချင်းတိုင်းက ဖခင်ကြီးရဲ့ ဒေါသကို ပိုတောက်လောင်စေတယ်

12|At that moment, the butler stopped everyone
12|အဲဒီအချိန်မှာ အိမ်တော်ထိန်းက လူတွေကို တားလိုက်တယ်

13|The richest man thought the butler made sense
13|သူဌေးကြီးက အိမ်တော်ထိန်းရဲ့ အကြံကို ကောင်းတယ်လို့ ထင်တယ်

14|The man just sneered
14|အဲဒီ ယောကျာ်းကတော့ လှောင်ပြုံးလိုက်ရုံပဲ

15|Suddenly foamed at the mouth and started convulsing
15|ရုတ်တရက် ပါးစပ်မှ အမြှုပ်ထွက်ပြီး တစ်ကိုယ်လုံး ကြောဆွဲတက်သွားတယ်

16|He carried the young mistress into the bathroom and shut the door
16|သူက အမျိုးသမီးငယ်ကို ရေချိုးခန်းထဲ သယ်သွားပြီး တံခါးပိတ်လိုက်တယ်

17|They were still helpless
17|အားလုံး လက်လျှော့ရတယ်

18|His eyes went blank with shock
18|သူ့မျက်လုံးတွေ ပြူးကျယ်သွားတယ်

19|What right do you have to meddle in my affairs?
19|မင်း ဘာအခွင့်နဲ့ ငါ့အရေးကို ဝင်စွက်တာလဲ

20|I will never forgive you
20|ငါ မင်းကို ဘယ်တော့မှ မခွင့်လွှတ်ဘူး

21|Hey, Shuang Xi (face-to-face call)
21|ဟေ့ ရှောင်းရှီ

22|Hey, wife (phone call)
22|ဟယ်လို မိန်းမရေ

23|Hey, husband (phone call)
23|ဟယ်လို ယောက်ျားရေ

24|We're almost five years out of college
24|ငါတို့ ကောလိပ်ပြီးတာလည်း ၅ နှစ်လောက်ရှိနေပြီနော်

25|We finally got a basketball game going
25|နောက်ဆုံးတော့ ဘတ်စကတ်ဘောကစားဖို့ ချိန်းနိုင်ခဲ့ပြီ

26|Suiyue Basketball Court is waiting for you
26|စွေယွေ ဘတ်စကတ်ကွင်းမှာ စောင့်နေတယ်နော်

27|Exactly
27|ဟုတ်တယ်ပဲ

28|Today everything is perfectly aligned — time, place, people
28|ဒီနေ့တော့ အချိန်၊ နေရာ၊ လူအားလုံး ပြည့်စုံတယ်

29|Everyone just happens to be free
29|တော်တော်ကောင်းတယ်—လူတိုင်းလည်း အားနေကြတာပဲ

30|Hurry up, we're all waiting
30|မြန်မြန်လာနော်၊ အားလုံး မင်းကိုစောင့်နေတယ်

31|Okay okay, I'm almost there
31|ဟုတ်ပြီဟုတ်ပြီ၊ အခုလောက်ရောက်တော့မယ်

32|Are you still out?
32|မင်း အပြင်မှာပဲလား

33|Our son's been practicing for a long time
33|သားက အကြာကြီး လေ့ကျင့်ထားတာနော်

34|You promised him you'd watch, didn't you?
34|မင်း ကြည့်ပေးမယ်လို့ ကတိပေးထားတာမဟုတ်ဘူးလား

35|Why aren't you back yet?
35|ဘာလို့ မပြန်သေးတာလဲ

36|You didn't forget, did you?
36|မေ့သွားတာမဟုတ်ဘူးနော်

37|The competition is today, son
37|ဒီနေ့ပဲ သားပြိုင်ပွဲနော်

38|He's really anxious, can't wait
38|အရမ်း စိတ်ပူနေပြီ

39|Okay, okay
39|အိုကေ အိုကေ

40|I'm coming right back
40|အခုချက်ချင်း ပြန်လာမယ်"""

_BURMESE_SHORT_PROMPT = """အင်္ဂလိပ်မှ မြန်မာ subtitle ဘာသာပြန်ပါ။ INPUT: နံပါတ်|English → OUTPUT: နံပါတ်|မြန်မာ
ငါ/မင်း/ကျွန်မ/ရှင် သုံးပါ။ ကျွန်တော်/ခင်ဗျာ/ပါ/သူမ မသုံးပါနှင့်။ မျဉ်းအားလုံး ဘာသာပြန်ပါ။
သငယ်ချင်းချင်း ပြောသလို casual ဘာသာပြန်ပါ — formal ပါ/သည် မသုံးပါနှင့်။
ဥပမာ: 1|He took her into the bathroom → 1|သူက သူ့ကို ရေချိုးခန်းထဲ ခေါ်သွားတယ်"""

_GEMINI_MODELS = [
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
]



def _sanitize(text: str) -> str:
    """Remove hallucination patterns: repeated chars, repeated words, repeated phrases."""
    # 1. Collapse single combining-char runs (e.g. ှှှှ → ှ)
    text = re.sub(
        r'(.)\1{3,}',
        lambda m: m.group(1) if unicodedata.category(m.group(1)).startswith('M') else m.group(0),
        text,
    )
    # 2. Collapse repeated words (e.g. "အချိန်မှာ အချိန်မှာ အချိန်မှာ" → "အချိန်မှာ")
    text = re.sub(r'\b(\w+)\b(?:\s+\1){2,}', r'\1', text)
    # 3. Collapse repeated phrases up to 15 tokens (catches longer loops like "ဒက်စီယာမှ အကြီး..." x5)
    text = re.sub(r'((?:\S+\s+){1,15})(?:\1){2,}', r'\1', text)
    return text.strip()


def _has_myanmar(text: str) -> bool:
    """Return True if text contains at least one Myanmar Unicode character."""
    return bool(re.search(r'[\u1000-\u109F\uA9E0-\uA9FF]', text))


def _partial_failure(entries: list[SubtitleEntry], original_texts: list[str]) -> list[SubtitleEntry]:
    """Return entries that are untranslated (still CN), have no Myanmar script, or are suspiciously long (hallucination)."""
    failed = []
    for e, orig in zip(entries, original_texts):
        if e.translated == orig:
            failed.append(e)
        elif not _has_myanmar(e.translated):
            failed.append(e)
        elif len(e.translated) > 280:
            # Subtitle line > 280 chars is almost certainly a hallucination loop
            e.translated = ""
            failed.append(e)
    return failed


async def _try_gemini(entries: list[SubtitleEntry]) -> list[SubtitleEntry] | None:
    payload = {
        "system_instruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": to_text_block(entries)}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 4000},
    }
    for model in _GEMINI_MODELS:
        for key in GEMINI_API_KEYS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            try:
                async with httpx.AsyncClient(timeout=120) as client:
                    response = await client.post(url, json=payload)
                if response.status_code == 200:
                    text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
                    logger.info(f"CN→EN with Gemini {model} (key ...{key[-6:]})")
                    return apply_translations(entries, text)
                err = response.text
                if response.status_code == 429 or any(x in err for x in ["quota", "RESOURCE_EXHAUSTED"]):
                    logger.warning(f"Gemini {model} key ...{key[-6:]} quota exhausted, trying next key...")
                    continue
                logger.warning(f"Gemini {model} error {response.status_code}: {err[:200]}")
            except httpx.TimeoutException:
                logger.warning(f"Gemini {model} timed out")
    return None


_BURMESE_SERVICES = [
    {"name": "Groq-70b",       "url": GROQ_LLM_URL,   "model": "llama-3.3-70b-versatile",                "key": GROQ_API_KEY},
    {"name": "Cerebras-Qwen",  "url": CEREBRAS_URL,   "model": "qwen-3-235b-a22b-instruct-2507",         "key": CEREBRAS_API_KEY},
    {"name": "Cerebras-120b",  "url": CEREBRAS_URL,   "model": "gpt-oss-120b",                           "key": CEREBRAS_API_KEY},
    {"name": "SambaNova-70b",  "url": SAMBANOVA_URL,  "model": "Meta-Llama-3.3-70B-Instruct",             "key": SAMBANOVA_API_KEY},
    {"name": "OR-Llama-70b",   "url": _OR_URL,        "model": "meta-llama/llama-3.3-70b-instruct:free",  "key": OPENROUTER_API_KEY},
    {"name": "OR-Gemma",       "url": _OR_URL,        "model": "google/gemma-3-12b-it:free",              "key": OPENROUTER_API_KEY},
    {"name": "OR-Qwen",        "url": _OR_URL,        "model": "qwen/qwen-2.5-72b-instruct:free",         "key": OPENROUTER_API_KEY},
    {"name": "Groq-8b",       "url": GROQ_LLM_URL,   "model": "llama-3.1-8b-instant",                    "key": GROQ_API_KEY},
]




async def _try_gemini_burmese(entries: list[SubtitleEntry], use_english: bool = False) -> list[SubtitleEntry] | None:
    input_block = to_english_block(entries) if use_english else to_text_block(entries)
    payload = {
        "system_instruction": {"parts": [{"text": _BURMESE_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": input_block}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 4000},
    }
    for model in _GEMINI_MODELS:
        for key in GEMINI_API_KEYS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            try:
                async with httpx.AsyncClient(timeout=120) as client:
                    response = await client.post(url, json=payload)
                if response.status_code == 200:
                    text = _sanitize(response.json()["candidates"][0]["content"]["parts"][0]["text"])
                    logger.info(f"EN→MM with Gemini {model} (key ...{key[-6:]})")
                    return apply_translations(entries, text)
                err = response.text
                if response.status_code == 429 or any(x in err for x in ["quota", "RESOURCE_EXHAUSTED"]):
                    logger.warning(f"Gemini {model} key ...{key[-6:]} quota exhausted, trying next key...")
                    continue
                logger.warning(f"Gemini {model} Burmese error {response.status_code}: {err[:200]}")
            except httpx.TimeoutException:
                logger.warning(f"Gemini {model} Burmese timed out")
    return None


async def _translate_burmese_chunk(entries: list[SubtitleEntry], retries: int = 2, use_english: bool = False) -> list[SubtitleEntry]:
    original_texts = [e.text for e in entries]

    result = await _try_gemini_burmese(entries, use_english=use_english)
    if result is not None:
        missed = _partial_failure(result, original_texts)
        if not missed:
            return result
        logger.warning(f"Gemini Burmese partial: {len(missed)}/{len(entries)} untranslated, retrying missed with fallbacks")
        entries_to_fix = missed
    else:
        entries_to_fix = entries

    for svc in _BURMESE_SERVICES:
        if not svc["key"]:
            continue
        if not entries_to_fix:
            break
        headers = {
            "Authorization": f"Bearer {svc['key']}",
            "Content-Type": "application/json",
        }
        prompt = _BURMESE_SHORT_PROMPT if svc["name"] == "Groq-8b" else _BURMESE_SYSTEM_PROMPT
        input_block = to_bilingual_block(entries_to_fix) if use_english else to_text_block(entries_to_fix)
        for attempt in range(retries):
            try:
                payload = {
                    "model": svc["model"],
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": input_block},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 4000,
                }
                async with httpx.AsyncClient(timeout=120) as client:
                    response = await client.post(svc["url"], headers=headers, json=payload)

                if response.status_code == 429:
                    err = response.text
                    if any(x in err for x in ["tokens per day", "TPD", "quota", "limit"]):
                        logger.warning(f"{svc['name']} daily limit hit, trying next...")
                        break
                    wait = 30 * (attempt + 1)
                    if attempt < retries - 1:
                        await asyncio.sleep(wait)
                    continue

                if response.status_code != 200:
                    logger.warning(f"{svc['name']} Burmese error {response.status_code}, attempt {attempt + 1}")
                    if attempt < retries - 1:
                        await asyncio.sleep(2 ** attempt)
                    continue

                data = response.json()
                if "choices" not in data:
                    logger.warning(f"{svc['name']} bad response: {str(data)[:200]}")
                    if attempt < retries - 1:
                        await asyncio.sleep(2 ** attempt)
                    continue

                logger.info(f"CN→MM with {svc['name']} ({svc['model']})")
                translated_text = _sanitize(data["choices"][0]["message"]["content"])
                apply_translations(entries_to_fix, translated_text)

                # Check if any remain untranslated after this service
                still_missed = _partial_failure(entries_to_fix, [e.text for e in entries_to_fix])
                if still_missed:
                    logger.warning(f"{svc['name']} still {len(still_missed)} untranslated, continuing...")
                    entries_to_fix = still_missed
                else:
                    entries_to_fix = []
                break

            except httpx.TimeoutException:
                logger.warning(f"Timeout on {svc['name']} Burmese attempt {attempt + 1}")
                if attempt < retries - 1:
                    await asyncio.sleep(2 ** attempt)

    if entries_to_fix:
        logger.warning(f"{len(entries_to_fix)} lines remained untranslated after all services")

    return entries


async def _translate_chunk(entries: list[SubtitleEntry], retries: int = 2) -> list[SubtitleEntry]:
    # Try Gemini first (1500 req/day free)
    result = await _try_gemini(entries)
    if result is not None:
        return result

    # Fall back to OpenAI-compatible services
    for svc in _OPENAI_SERVICES:
        if not svc["key"]:
            continue
        headers = {
            "Authorization": f"Bearer {svc['key']}",
            "Content-Type": "application/json",
        }
        for attempt in range(retries):
            try:
                prompt = _SHORT_PROMPT if svc["name"] in ("Groq-8b", "Groq-gemma") else _SYSTEM_PROMPT
                payload = {
                    "model": svc["model"],
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": to_text_block(entries)},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 4000,
                }
                async with httpx.AsyncClient(timeout=120) as client:
                    response = await client.post(svc["url"], headers=headers, json=payload)

                if response.status_code == 429:
                    err = response.text
                    if any(x in err for x in ["tokens per day", "TPD", "quota", "limit"]):
                        logger.warning(f"{svc['name']} hit daily limit, trying next service...")
                        break  # next service
                    wait = 30 * (attempt + 1)
                    logger.warning(f"Rate limit on {svc['name']}, waiting {wait}s...")
                    if attempt < retries - 1:
                        await asyncio.sleep(wait)
                    continue

                if response.status_code != 200:
                    logger.warning(f"{svc['name']} error {response.status_code}, attempt {attempt + 1}")
                    if attempt < retries - 1:
                        await asyncio.sleep(2 ** attempt)
                    continue

                data = response.json()
                if "choices" not in data:
                    logger.warning(f"{svc['name']} bad response: {str(data)[:200]}")
                    if attempt < retries - 1:
                        await asyncio.sleep(2 ** attempt)
                    continue
                logger.info(f"Translated with {svc['name']} ({svc['model']})")
                translated_text = data["choices"][0]["message"]["content"]
                return apply_translations(entries, translated_text)

            except httpx.TimeoutException:
                logger.warning(f"Timeout on {svc['name']} attempt {attempt + 1}")
                if attempt < retries - 1:
                    await asyncio.sleep(2 ** attempt)

    raise RuntimeError("All translation services failed. Gemini/DeepSeek/Groq all unavailable.")


async def translate_english_only(
    entries: list[SubtitleEntry],
    on_progress=None,
) -> list[SubtitleEntry]:
    """Single-pass CN → English. on_progress(pct, chunk_i, total) called after each chunk."""
    chunks = chunk(entries, size=CHUNK_SIZE)
    total = len(chunks)
    logger.info(f"CN→EN: {len(entries)} subtitles in {total} chunks...")
    result = []
    for i, c in enumerate(chunks):
        logger.info(f"  CN→EN chunk {i + 1}/{total}")
        result.extend(await _translate_chunk(c))
        if on_progress:
            await on_progress(int((i + 1) / total * 100), i + 1, total)
        if i < total - 1:
            await asyncio.sleep(1)
    logger.info(f"English translation complete: {len(result)} lines")
    return result


async def translate_all(
    entries: list[SubtitleEntry],
    on_progress=None,
) -> list[SubtitleEntry]:
    """Two-pass CN→EN→MM. on_progress(pct, chunk_i, total) called after each chunk."""
    chunks = chunk(entries, size=CHUNK_SIZE)
    total = len(chunks)

    # Pass 1: CN → English (stored in entry.english), progress 0–50%
    logger.info(f"Pass 1 CN→EN: {len(entries)} subtitles in {total} chunks...")
    en_entries: list[SubtitleEntry] = []
    for i, c in enumerate(chunks):
        logger.info(f"  CN→EN chunk {i + 1}/{total}")
        translated = await _translate_chunk(c)
        for entry in translated:
            entry.english = entry.translated
        en_entries.extend(translated)
        if on_progress:
            pct = int((i + 1) / total * 50)
            await on_progress(pct, i + 1, total * 2)
        if i < total - 1:
            await asyncio.sleep(1)

    # Pass 2: English → Burmese (stored in entry.translated), progress 50–100%
    re_chunks = chunk(en_entries, size=CHUNK_SIZE)
    logger.info(f"Pass 2 EN→MM: {len(en_entries)} subtitles in {len(re_chunks)} chunks...")
    result: list[SubtitleEntry] = []
    for i, c in enumerate(re_chunks):
        logger.info(f"  EN→MM chunk {i + 1}/{total}")
        result.extend(await _translate_burmese_chunk(c, use_english=True))
        if on_progress:
            pct = 50 + int((i + 1) / total * 50)
            await on_progress(pct, total + i + 1, total * 2)
        if i < total - 1:
            await asyncio.sleep(1)

    logger.info(f"Two-pass translation complete: {len(result)} lines")
    return result
