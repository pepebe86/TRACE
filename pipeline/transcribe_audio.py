"""
Transkribiert Audiodateien mit Whisper.
Aufruf:
  python3 transcribe_audio.py <audio_file>           # Einzelne Datei
  python3 transcribe_audio.py --split <prefix>       # Kompatibilitätsmodus
"""
import json, sys
from pathlib import Path

if len(sys.argv) < 2:
    print(json.dumps({"error": "Usage: transcribe_audio.py <audio_file> | --split <prefix>"}))
    sys.exit(1)

print(json.dumps({"status": "loading_model"}), flush=True)
import whisper
model = whisper.load_model("base")


def transcribe_file(filepath):
    """Transkribiert eine einzelne Datei."""
    print(json.dumps({"status": "transcribing", "file": str(filepath)}), flush=True)
    result = model.transcribe(str(filepath), language="de")
    return result.get("text", "").strip()


if sys.argv[1] == "--split":
    prefix = sys.argv[2]

    # Neue Struktur: nur eine Datei (externes Device)
    mixed_file = Path(prefix + ".wav")

    # Fallback: alte Struktur mit _raum/_remote
    raum_file = Path(prefix + "_raum.wav")
    remote_file = Path(prefix + "_remote.wav")

    if mixed_file.exists() and mixed_file.stat().st_size > 1000:
        text = transcribe_file(mixed_file)
        print(json.dumps({"status": "ok", "text": text, "raum": text, "remote": ""}))
    elif raum_file.exists() or remote_file.exists():
        raum_text = ""
        remote_text = ""
        if raum_file.exists() and raum_file.stat().st_size > 1000:
            raum_text = transcribe_file(raum_file)
        if remote_file.exists() and remote_file.stat().st_size > 1000:
            remote_text = transcribe_file(remote_file)
        combined = ""
        if raum_text:
            combined += "[Raum]: " + raum_text + "\n\n"
        if remote_text:
            combined += "[Remote]: " + remote_text + "\n\n"
        if not combined:
            combined = transcribe_file(mixed_file) if mixed_file.exists() else ""
        print(json.dumps({"status": "ok", "text": combined.strip(), "raum": raum_text, "remote": remote_text}))
    else:
        print(json.dumps({"error": f"Keine Audiodatei gefunden für Prefix: {prefix}"}))
        sys.exit(1)
else:
    audio_file = Path(sys.argv[1])
    if not audio_file.exists():
        print(json.dumps({"error": f"Datei nicht gefunden: {audio_file}"}))
        sys.exit(1)
    text = transcribe_file(audio_file)
    print(json.dumps({"status": "ok", "text": text}))
