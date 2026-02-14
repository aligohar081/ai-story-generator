import os
import io
import uuid
import time
import tempfile
from pathlib import Path

from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
from groq import Groq
from gtts import gTTS

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY is not set. "
        "Set it as an environment variable.\n"
        "Get your free key at: https://console.groq.com/keys"
    )

client = Groq(api_key=GROQ_API_KEY)

GROQ_MODEL = "llama-3.3-70b-versatile"

# Works both locally and on Render
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")
CORS(app)

AUDIO_DIR = Path(tempfile.gettempdir()) / "story_generator_audio"
AUDIO_DIR.mkdir(exist_ok=True)


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are a talented storyteller. You write vivid, engaging, and "
    "age-appropriate stories. You only output the story text — no titles, "
    "headings, labels, or meta-commentary."
)


def build_user_prompt(genre, age_group, theme, length, custom_instructions=""):
    length_map = {
        "short": "about 200 words",
        "medium": "about 500 words",
        "long": "about 1000 words",
    }
    word_target = length_map.get(length, "about 500 words")

    prompt = (
        f"Write a {genre} story for {age_group} aged readers.\n"
        f"Theme: {theme}\n"
        f"Target length: {word_target}.\n"
        "Include a clear beginning, middle, and end.\n"
        "Use vivid descriptions and engaging dialogue where appropriate.\n"
        "Make sure the story is age-appropriate and entertaining.\n"
    )
    if custom_instructions:
        prompt += f"\nAdditional instructions: {custom_instructions}\n"

    prompt += "\nWrite only the story text. Do not include any titles, headings, or meta-commentary."
    return prompt


# ---------------------------------------------------------------------------
# Groq API Call with Retry
# ---------------------------------------------------------------------------

def call_groq_with_retry(user_prompt, max_retries=3, initial_wait=5):
    last_error = None

    for attempt in range(max_retries):
        try:
            chat_completion = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.9,
                max_tokens=2048,
                top_p=1,
            )
            return chat_completion.choices[0].message.content
        except Exception as e:
            last_error = e
            error_str = str(e).lower()

            if "rate_limit" in error_str or "429" in error_str or "too many" in error_str:
                wait_time = initial_wait * (2 ** attempt)
                print(
                    f"Rate limited (attempt {attempt + 1}/{max_retries}). "
                    f"Waiting {wait_time}s..."
                )
                time.sleep(wait_time)
            else:
                raise

    raise last_error


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def serve_index():
    return send_from_directory(str(FRONTEND_DIR), "index.html")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "model": GROQ_MODEL})


@app.route("/generate", methods=["POST"])
def generate_story():
    data = request.get_json(force=True)

    genre = data.get("genre", "adventure")
    age_group = data.get("age_group", "children")
    theme = data.get("theme", "friendship")
    length = data.get("length", "medium")
    custom_instructions = data.get("custom_instructions", "")

    user_prompt = build_user_prompt(genre, age_group, theme, length, custom_instructions)

    try:
        story_text = call_groq_with_retry(user_prompt)
    except Exception as e:
        error_msg = str(e).lower()
        if "rate_limit" in error_msg or "429" in error_msg:
            return jsonify({
                "error": "Rate limit exceeded. Please wait a moment and try again."
            }), 429
        return jsonify({"error": f"Groq API error: {e}"}), 502

    return jsonify({
        "story": story_text,
        "genre": genre,
        "age_group": age_group,
        "theme": theme,
        "length": length,
        "model": GROQ_MODEL,
    })


@app.route("/generate-audio", methods=["POST"])
def generate_audio():
    data = request.get_json(force=True)
    text = data.get("text", "")

    if not text:
        return jsonify({"error": "No text provided"}), 400

    try:
        tts = gTTS(text=text, lang="en")
        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)

        return send_file(audio_buffer, mimetype="audio/mpeg", download_name="story.mp3")
    except Exception as e:
        return jsonify({"error": f"TTS error: {e}"}), 500


# ---------------------------------------------------------------------------
# Entry point (local dev only — Render uses gunicorn via Procfile)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Server running at http://127.0.0.1:{port} (model: {GROQ_MODEL})")
    app.run(debug=True, host="0.0.0.0", port=port)