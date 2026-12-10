"""PsyferBeat project model, deterministic renderer, and WAV writer."""
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import tempfile
import wave

import numpy as np

from drumkit import drum_voice
from synth import RATE, synth_voice

TRACKS = ("Kick", "Snare", "Hi-hat", "Perc", "Bass", "Chord", "Lead", "Air")
STEPS = 16
BANKS = "ABCD"
MAX_BARS = 32


def bounded(value, low, high):
    return max(low, min(high, value))


def number(value, low, high, kind):
    if type(value) not in ((int,) if kind is int else (int, float)):
        raise ValueError(f"Expected a number from {low} to {high}")
    if not low <= value <= high:
        raise ValueError(f"Expected a number from {low} to {high}")
    return kind(value)


@dataclass
class Step:
    on: bool = False
    note: int = 60
    velocity: float = 0.75
    tone: int = 0


@dataclass
class Track:
    gain: float = 0.78
    muted: bool = False
    solo: bool = False


def empty_pattern():
    return [[Step(note=(36, 38, 42, 45, 36, 55, 67, 72)[i], tone=max(0, i - 4))
             for _ in range(STEPS)] for i in range(len(TRACKS))]


@dataclass
class Project:
    bpm: int = 108
    swing: int = 56
    banks: dict = field(default_factory=lambda: {name: empty_pattern() for name in BANKS})
    mixer: list = field(default_factory=lambda: [Track() for _ in TRACKS])
    song: str = "AABA"

    @classmethod
    def demo(cls):
        p = cls()
        p.mixer[2].gain = 0.58
        p.mixer[4].gain = 0.72
        for name in "ABC":
            rows = p.banks[name]
            groove = {
                0: [0, 6, 8, 11] if name == "B" else [0, 7, 8, 10],
                1: [4, 12], 2: list(range(0, 16, 2)), 3: [3, 13 if name == "B" else 15],
                4: [0, 3, 7, 8, 11], 5: [0, 8], 6: [2, 6, 10, 14], 7: [15] if name == "B" else [6],
            }
            for row, columns in groove.items():
                for j, col in enumerate(columns):
                    step = rows[row][col]
                    step.on = True
                    step.velocity = (0.85, 0.60, 0.73, 0.54)[j % 4]
                    if row in (4, 5, 6, 7):
                        pitches = {4: (36, 36, 43, 39, 43), 5: (63, 67),
                                   6: (67, 70, 72, 75), 7: (79,)}
                        seq = pitches[row]
                        step.note = seq[j % len(seq)] + (2 if name == "C" else 0)
            if name == "B":
                rows[1][15] = Step(True, 38, 0.41, 2)
        return p

    def save(self, path):
        path = Path(path)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                             dir=path.parent, delete=False) as f:
                temp = Path(f.name)
                json.dump({"version": 1, **asdict(self)}, f, indent=2, allow_nan=False)
                f.write("\n")
            temp.replace(path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        try:
            return cls._from_dict(data)
        except (AttributeError, KeyError, IndexError, TypeError) as exc:
            raise ValueError("Malformed PsyferBeat project") from exc

    @classmethod
    def _from_dict(cls, data):
        def flag(v):
            if type(v) is not bool:
                raise ValueError("Expected a true or false switch")
            return v

        if "version" not in data and "pattern" in data:
            # Import a 16-step pattern from the earlier prototype.
            if data.get("steps") != STEPS:
                raise ValueError("Legacy import supports 16 steps")
            p = cls(bpm=number(data["tempo"], 50, 220, int), swing=50, song="A")
            raw = data["pattern"]
            if len(raw) != len(TRACKS) or any(len(row) != STEPS for row in raw):
                raise ValueError("Legacy import needs eight tracks of 16 steps")
            p.banks["A"] = [[Step(bool(number(cell["on"], 0, 1, int)),
                                  number(cell["note"], 0, 127, int),
                                  number(cell["velocity"], 0, 1, float),
                                  number(cell["variation"], 0, 4, int)) for cell in row] for row in raw]
            return p
        if type(data["version"]) is not int or data["version"] != 1:
            raise ValueError("Unsupported project version")
        song = data["song"]
        if not isinstance(song, str) or not 1 <= len(song) <= MAX_BARS or any(x not in BANKS for x in song):
            raise ValueError("Song must contain 1–32 letters from A to D")
        if len(data["mixer"]) != len(TRACKS) or set(data["banks"]) != set(BANKS):
            raise ValueError("Expected four banks and eight mixer tracks")
        banks = {}
        for name in BANKS:
            rows = data["banks"][name]
            if len(rows) != len(TRACKS) or any(len(row) != STEPS for row in rows):
                raise ValueError("Every bank needs eight tracks of 16 steps")
            banks[name] = [[Step(flag(cell["on"]), number(cell["note"], 0, 127, int),
                                 number(cell["velocity"], 0, 1, float),
                                 number(cell["tone"], 0, 4, int)) for cell in row] for row in rows]
        mixer = [Track(number(t["gain"], 0, 1, float), flag(t["muted"]), flag(t["solo"]))
                 for t in data["mixer"]]
        return cls(number(data["bpm"], 50, 220, int), number(data["swing"], 50, 75, int),
                   banks, mixer, song)


def grid_frames(bpm, swing, rate=RATE):
    """Integer boundaries for one 4/4 bar. Swing moves only odd sixteenths."""
    step = rate * 60.0 / bpm / 4
    return [round((i + (2 * swing / 100 - 1 if i % 2 else 0)) * step)
            for i in range(STEPS + 1)]


def render(project, sequence, rate=RATE, kit=None):
    if not sequence or any(name not in BANKS for name in sequence):
        raise ValueError("Choose at least one pattern, using A–D")
    offsets = grid_frames(project.bpm, project.swing, rate)
    bar_size = offsets[-1]
    total = bar_size * len(sequence)
    audio = np.zeros(total, dtype=np.float32)
    solo = any(t.solo for t in project.mixer)
    voices = {}
    for bar, name in enumerate(sequence):
        for row, settings in enumerate(project.mixer):
            if settings.muted or (solo and not settings.solo) or not settings.gain:
                continue
            for col, cell in enumerate(project.banks[name][row]):
                if not cell.on or not cell.velocity:
                    continue
                start = bar * bar_size + offsets[col]
                if row < 4:
                    hit = kit.get((row, cell.tone)) if kit is not None else None
                    if hit is None:
                        hit = drum_voice(row, cell.tone, rate)
                    hit = hit * (cell.velocity * settings.gain)
                else:
                    gate = offsets[col + 1] - offsets[col]
                    key = (cell.note, gate, cell.velocity, cell.tone)
                    if key not in voices:
                        voices[key] = synth_voice(cell.note, gate / rate, cell.velocity, cell.tone, rate)
                    hit = voices[key] * settings.gain
                size = min(hit.size, total - start)
                audio[start:start + size] += hit[:size]
                if size < hit.size:
                    tail = hit[size:size + total]
                    audio[:tail.size] += tail
    # A fixed master soft clip preserves mixer dynamics rather than normalizing away velocity.
    return (np.tanh(audio * 1.1) * 0.94).astype(np.float32)


def export_wav(path, samples, rate=RATE):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
