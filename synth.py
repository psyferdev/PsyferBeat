"""Small procedural synth; no samples or sound card required."""
import numpy as np

RATE = 44100


def midi_to_hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def synth_voice(note, gate, velocity, tone=0, rate=RATE):
    freq = midi_to_hz(note)
    t = np.arange(max(1, round((gate + 0.10) * rate))) / rate
    phase = freq * t % 1.0
    sine = np.sin(2 * np.pi * phase)
    shapes = (
        sine + 0.25 * np.sin(4 * np.pi * phase),
        0.55 * sine + 0.35 * (2 * phase - 1),
        0.45 * sine + 0.35 * (1 - 4 * np.abs(phase - 0.5)),
        0.50 * sine + 0.25 * np.sin(2 * np.pi * freq * 1.006 * t),
        0.45 * sine + 0.25 * np.sin(6 * np.pi * phase) * np.exp(-9 * t),
    )
    attack = np.minimum(t / 0.011, 1.0)
    release = np.clip((gate + 0.10 - t) / 0.10, 0, 1)
    decay = 0.63 + 0.37 * np.exp(-8 * t)
    return (0.31 * velocity * shapes[tone] * attack * decay * release).astype(np.float32)
