"""ElevenLabs speech synthesis with segment-level subtitle timing."""
import os
import tempfile
from pathlib import Path
from urllib.parse import quote
import json
import urllib.request
import urllib.error

DEFAULT_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"  # George
DEFAULT_MODEL_ID = "eleven_multilingual_v2"


def synthesize(text, destination, *, voice_id, model_id, api_key):
    """Request MP3 audio; replace the destination only after a valid response."""
    if not api_key:
        raise ValueError("Set ELEVENLABS_API_KEY before using ElevenLabs.")
    url = ("https://api.elevenlabs.io/v1/text-to-speech/"
           + quote(voice_id, safe="") + "?output_format=mp3_44100_128")
    request = urllib.request.Request(
        url, data=json.dumps({"text": text, "model_id": model_id}).encode("utf-8"),
        headers={"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            if response.headers.get_content_type() != "audio/mpeg":
                raise RuntimeError("ElevenLabs did not return MP3 audio.")
            audio = response.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"ElevenLabs request failed (HTTP {exc.code}). Check API key, voice, model and quota.") from None
    if len(audio) < 100:
        raise RuntimeError("ElevenLabs returned an invalid or empty audio file.")
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as temp:
        temp.write(audio)
        temporary = temp.name
    try:
        os.replace(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)


def segment_srt(text, duration):
    """Display a cleaned narration sentence for its measured audio duration."""
    if duration <= 0:
        raise RuntimeError("Could not measure ElevenLabs audio duration.")
    milliseconds = round(duration * 1000)
    seconds, ms = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"1\n00:00:00,000 --> {hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}\n{text}\n"
