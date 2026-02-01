import os
import tempfile
import subprocess

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    CommandHandler,
    ContextTypes,
    filters,
)
from openai import OpenAI

# =========================
# SETUP
# =========================
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

client = OpenAI(api_key=OPENAI_API_KEY)

# Models
CHAT_MODEL = "gpt-5.2-chat-latest"
TRANSCRIBE_MODEL = "gpt-4o-transcribe"
TTS_MODEL = "gpt-4o-mini-tts"

# Voice settings
DEFAULT_VOICE = "nova"
ALLOWED_VOICES = {"alloy", "nova", "aria", "echo", "ember", "verse"}
voice_modes = {}  # chat_id -> voice

# =========================
# COMMANDS
# =========================
async def set_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "Usage: /voice alloy | nova | aria | echo | ember | verse"
        )
        return

    voice = context.args[0].lower()

    if voice not in ALLOWED_VOICES:
        await update.message.reply_text(
            f"Unknown voice '{voice}'. Available: {', '.join(sorted(ALLOWED_VOICES))}"
        )
        return

    voice_modes[chat_id] = voice
    await update.message.reply_text(f"🔊 Voice set to {voice}")

# =========================
# VOICE HANDLER
# =========================
async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    voice_pref = voice_modes.get(chat_id, DEFAULT_VOICE)

    voice = update.message.voice
    tg_file = await context.bot.get_file(voice.file_id)

    # Save Telegram OGG
    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as f:
        await tg_file.download_to_drive(f.name)
        ogg_path = f.name

    # Convert OGG -> WAV (Telegram -> OpenAI compatible)
    wav_path = ogg_path.replace(".ogg", ".wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", ogg_path, wav_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Transcribe
    with open(wav_path, "rb") as audio_file:
        transcript = client.audio.transcriptions.create(
            model=TRANSCRIBE_MODEL,
            file=audio_file,
        )

    user_text = transcript.text

    # Think (GPT‑5.2)
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": user_text}],
    )

    reply_text = response.choices[0].message.content

    # Speak
    speech = client.audio.speech.create(
        model=TTS_MODEL,
        voice=voice_pref,
        input=reply_text,
    )

    audio_bytes = speech.read()

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(audio_bytes)
        reply_audio = f.name

    # Reply with BOTH voice and text
    await update.message.reply_voice(voice=open(reply_audio, "rb"))
    await update.message.reply_text(reply_text)

# =========================
# TEXT HANDLER
# =========================
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": update.message.text}],
    )

    reply_text = response.choices[0].message.content
    await update.message.reply_text(reply_text)

# =========================
# APP START
# =========================
app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

app.add_handler(CommandHandler("voice", set_voice))
app.add_handler(MessageHandler(filters.VOICE, handle_voice))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

print("✅ Xeon Telegram voice bot running (GPT‑5.2)")

app.run_polling(close_loop=False)