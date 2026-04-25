import os
from dotenv import load_dotenv

load_dotenv()

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_API_ID = os.getenv("TELEGRAM_API_ID")
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH")

# Admin
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

# Local Bot API Server (removes 20 MB file limit)
LOCAL_API_URL = "http://localhost:8081/bot"
LOCAL_API_BASE = "http://localhost:8081"

# Groq Whisper
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_WHISPER_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_WHISPER_MODEL = "whisper-large-v3"

# Claude (translator — primary)
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_MODEL = "claude-haiku-4-5-20251001"

# DeepSeek (translator — fallback)
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"

# Groq LLM (translator — fallback)
GROQ_LLM_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_LLM_MODEL = "llama-3.1-8b-instant"

# OpenRouter (kept for reference)
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Gemini — supports multiple keys (rotate when one hits daily quota)
# Add GEMINI_API_KEY_2, GEMINI_API_KEY_3 etc. from extra Google accounts
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_KEYS = [k for k in [
    os.getenv("GEMINI_API_KEY"),
    os.getenv("GEMINI_API_KEY_2"),
    os.getenv("GEMINI_API_KEY_3"),
    os.getenv("GEMINI_API_KEY_4"),
] if k]
GEMINI_LLM_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"

# Cerebras (free — fast inference, generous limits)
CEREBRAS_API_KEY = os.getenv("CEREBRAS_API_KEY")
CEREBRAS_URL = "https://api.cerebras.ai/v1/chat/completions"

# SambaNova (free — fast Llama inference)
SAMBANOVA_API_KEY = os.getenv("SAMBANOVA_API_KEY")
SAMBANOVA_URL = "https://api.sambanova.ai/v1/chat/completions"



# Paths
DOWNLOAD_DIR = "./downloads"
SUBS_DIR = "./subs"
TRANSLATED_DIR = "./subs/translated"
OUTPUT_DIR = "./output"

# Subtitle settings
CHUNK_SIZE = 20  # lines per translation batch
MAX_TELEGRAM_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# Burmese font for FFmpeg (Noto Sans Myanmar)
BURMESE_FONT = "C:/Users/sithu/AppData/Local/Microsoft/Windows/Fonts/Pyidaungsu-2.5.3_Regular.ttf"

# Create directories
for d in [DOWNLOAD_DIR, SUBS_DIR, TRANSLATED_DIR, OUTPUT_DIR]:
    os.makedirs(d, exist_ok=True)
