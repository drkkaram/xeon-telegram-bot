import os
import sounddevice as sd
from scipy.io.wavfile import write
import tempfile
import keyboard
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

SAMPLE_RATE = 16000
RECORD_SECONDS = 5

def record_audio():
    print("🎤 Hold SPACE and talk...")
    keyboard.wait("space")

    audio = sd.rec(
        int(RECORD_SECONDS * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1
    )

    keyboard.wait("space")
    sd.wait()
    return audio

def speech_to_text(audio):
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        write(f.name, SAMPLE_RATE, audio)
        with open(f.name, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                file=audio_file,
                model="gpt-4o-transcribe"
            )
    return transcript.text

def speak(text):
    response = client.audio.speech.create(
        model="gpt-4o-mini-tts",
        voice="alloy",
        input=text
    )

    audio_bytes = response.read()

    with open("reply.mp3", "wb") as f:
        f.write(audio_bytes)

    os.system("start reply.mp3")

print("✅ Voice assistant ready. Hold SPACE to talk.")

while True:
    audio = record_audio()
    text = speech_to_text(audio)

    if not text.strip():
        continue

    print("🗣 You:", text)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": text}]
    )

    reply = response.choices[0].message.content
    print("⚡ Me:", reply)
    speak(reply)