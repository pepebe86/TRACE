"""
Meeting-Aufnahme: Nimmt Audio über ein externes Device auf (Diensthandy, iPhone, iPad).
Speichert eine WAV-Datei für spätere Transkription.

Aufruf:
  python3 record_meeting.py start [output_prefix]
  python3 record_meeting.py stop
  python3 record_meeting.py list-devices
"""
import json, sys, os, signal, threading
from pathlib import Path
from datetime import datetime
import numpy as np

PID_FILE = Path.home() / "KIRO" / "recording.pid"
RECORDINGS_DIR = Path.home() / "KIRO" / "recordings"
RECORDINGS_DIR.mkdir(exist_ok=True)

# Externe Devices die bevorzugt werden (Reihenfolge = Priorität)
EXTERNAL_DEVICE_PATTERNS = ['diensthandy', 'iphone', 'ipad']


def list_devices():
    import sounddevice as sd
    devices = sd.query_devices()
    result = []
    for i, d in enumerate(devices):
        if d['max_input_channels'] > 0:
            result.append({"id": i, "name": d['name'], "channels": d['max_input_channels']})
    print(json.dumps({"devices": result}))


def find_external_device():
    """Finde ein externes Aufnahme-Device (Diensthandy, iPhone, iPad)."""
    import sounddevice as sd
    devices = sd.query_devices()

    for pattern in EXTERNAL_DEVICE_PATTERNS:
        for i, d in enumerate(devices):
            if d['max_input_channels'] > 0 and pattern in d['name'].lower():
                return {"id": i, "name": d['name'], "channels": d['max_input_channels']}

    return None


def start_recording(output_prefix):
    import sounddevice as sd
    import soundfile as sf

    device = find_external_device()

    if device is None:
        print(json.dumps({"error": "Kein externes Aufnahme-Device gefunden (Diensthandy, iPhone oder iPad verbinden)"}))
        sys.exit(1)

    samplerate = 16000

    # PID speichern
    PID_FILE.write_text(str(os.getpid()))

    # Dateinamen
    out_file = output_prefix + ".wav"

    # Info speichern
    info_file = output_prefix + "_info.json"
    info = {
        "mixed_file": out_file,
        "device": device['name'],
        "device_id": device['id'],
        "start": datetime.now().isoformat(),
    }
    Path(info_file).write_text(json.dumps(info, indent=2))

    print(json.dumps({"status": "recording", "device": device['name'], "device_id": device['id'], "prefix": output_prefix}), flush=True)

    running = [True]
    def stop_handler(sig, frame):
        running[0] = False
    signal.signal(signal.SIGTERM, stop_handler)
    signal.signal(signal.SIGINT, stop_handler)

    frames = []
    lock = threading.Lock()

    def callback(indata, frame_count, time_info, status):
        if running[0]:
            with lock:
                frames.append(indata[:, 0:1].copy())

    stream = sd.InputStream(
        device=device['id'],
        samplerate=samplerate,
        channels=1,
        callback=callback
    )
    stream.start()

    while running[0]:
        sd.sleep(500)

    stream.stop()
    stream.close()

    # Datei schreiben
    audio = np.concatenate(frames) if frames else np.zeros((0, 1))

    if len(audio) > 0:
        sf.write(out_file, audio, samplerate)

    # Info aktualisieren
    info["end"] = datetime.now().isoformat()
    info["seconds"] = len(audio) / samplerate
    Path(info_file).write_text(json.dumps(info, indent=2))

    if PID_FILE.exists():
        PID_FILE.unlink()

    print(json.dumps({"status": "stopped", "mixed_file": out_file, "device": device['name'], "seconds": len(audio) / samplerate}))


def stop_recording():
    if not PID_FILE.exists():
        print(json.dumps({"error": "Keine aktive Aufnahme"}))
        sys.exit(1)

    pid = int(PID_FILE.read_text().strip())
    try:
        os.kill(pid, signal.SIGTERM)
        print(json.dumps({"status": "stopping", "pid": pid}))
    except ProcessLookupError:
        PID_FILE.unlink()
        print(json.dumps({"error": "Prozess nicht gefunden, PID-Datei bereinigt"}))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: record_meeting.py start|stop|list-devices"}))
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "list-devices":
        list_devices()
    elif cmd == "start":
        prefix = sys.argv[2] if len(sys.argv) > 2 else str(RECORDINGS_DIR / datetime.now().strftime("%Y%m%d_%H%M%S"))
        start_recording(prefix)
    elif cmd == "stop":
        stop_recording()
    else:
        print(json.dumps({"error": f"Unbekannter Befehl: {cmd}"}))
