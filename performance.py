"""Keyboard-to-MIDI mapping and swing-aware loop overdubbing."""
from dataclasses import dataclass

NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
KEYS = "awsedftgyhujkolp;"


def pitch_name(note):
    return f"{NOTES[note % 12]}{note // 12 - 1}"


def key_note(key, octave):
    if len(key) != 1 or key not in KEYS:
        return None
    note = (octave + 1) * 12 + KEYS.index(key)
    return note if 0 <= note <= 127 else None


@dataclass(frozen=True)
class Slot:
    bank: str
    step: int


def nearest_slot(sequence, boundaries, frame):
    if not sequence or not boundaries or boundaries[-1] <= 0:
        raise ValueError("A running loop is required")
    bar_frames = boundaries[-1]
    bar, pos = divmod(frame % (len(sequence) * bar_frames), bar_frames)
    step = min(range(len(boundaries)), key=lambda i: (abs(boundaries[i] - pos), -i))
    if step == len(boundaries) - 1:
        return Slot(sequence[(bar + 1) % len(sequence)], 0)
    return Slot(sequence[bar], step)


def overdub(project, sequence, boundaries, frame, row, note, velocity=.85):
    slot = nearest_slot(sequence, boundaries, frame)
    cell = project.banks[slot.bank][row][slot.step]
    cell.on = True
    cell.note = note
    cell.velocity = velocity
    return slot
