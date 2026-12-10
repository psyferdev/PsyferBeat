"""Versioned sample-pack format. A kit is data, never executed Python."""
import json
from pathlib import Path
import wave

import numpy as np

from synth import RATE

INSTRUMENTS = ("kick", "snare", "hat", "perc")


def load_kit(path):
    path = Path(path)
    root = path.resolve().parent
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("Expected a kit manifest with version 1")
    name = data.get("name", "")
    if not isinstance(name, str) or not 1 <= len(name) <= 40 or not all(c.isprintable() for c in name):
        raise ValueError("Kit needs a printable name of 1–40 characters")
    drums = data.get("drums")
    if not isinstance(drums, dict) or set(drums) - set(INSTRUMENTS):
        raise ValueError("Kit drum keys must be kick, snare, hat, or perc")
    voices = {}
    for row, instrument in enumerate(INSTRUMENTS):
        entries = drums.get(instrument, [])
        if not isinstance(entries, list) or len(entries) > 5:
            raise ValueError(f"{instrument}: use zero to five WAV files")
        for slot, value in enumerate(entries):
            if not isinstance(value, str) or Path(value).is_absolute():
                raise ValueError("Sample paths must be relative to the manifest")
            sample = (root / value).resolve()
            if not sample.is_relative_to(root) or sample.suffix.lower() != ".wav":
                raise ValueError("Sample must be a WAV inside the kit directory")
            try:
                with wave.open(str(sample), "rb") as f:
                    frames = f.getnframes()
                    if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, RATE) or not 1 <= frames <= 2 * RATE:
                        raise ValueError(f"{value}: use mono 16-bit 44.1 kHz PCM, at most two seconds")
                    raw = f.readframes(frames)
            except (wave.Error, EOFError) as exc:
                raise ValueError(f"{value}: invalid WAV") from exc
            if len(raw) != frames * 2:
                raise ValueError(f"{value}: truncated WAV")
            voices[row, slot] = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    return name, voices
