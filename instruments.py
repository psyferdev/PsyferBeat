"""PsyferBeat's built-in instrument bank and optional kit voices."""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from drumkit import drum_voice
from synth import RATE, midi_to_hz


@dataclass(frozen=True)
class Instrument:
    id: str
    name: str
    group: str
    description: str
    drum: int | None = None
    variant: int = 0


INSTRUMENTS = (
    Instrument("kick", "Velvet Kick", "Drum", "Deep swept kick", 0),
    Instrument("kick.click", "Click Kick", "Drum", "Higher, punchier kick", 0, 4),
    Instrument("snare", "Paper Snare", "Drum", "Tight snare with a bright snap", 1),
    Instrument("snare.clap", "Neon Clap", "Drum", "Short layered handclap"),
    Instrument("hat", "Silver Hat", "Drum", "Closed, bright hi-hat", 2),
    Instrument("hat.open", "Open Hat", "Drum", "Airier noise with a longer decay"),
    Instrument("perc", "Glass Rim", "Drum", "Short pitched rim click", 3),
    Instrument("perc.shaker", "Dust Shaker", "Drum", "Soft offbeat texture"),
    Instrument("perc.tom", "Deep Tom", "Drum", "Round pitched percussion"),
    Instrument("bass", "Sub Bloom", "Bass", "Round sine sub with a soft attack"),
    Instrument("bass.acid", "Acid Thread", "Bass", "Buzzy saw with a decaying bite"),
    Instrument("bass.fm", "FM Rubber", "Bass", "Pitched FM wobble"),
    Instrument("keys", "Soft Keys", "Keys", "Rounded electric-key tone"),
    Instrument("keys.pluck", "Prism Pluck", "Keys", "Quick pluck with a warm decay"),
    Instrument("keys.bell", "Pixel Bell", "Keys", "FM bell with metallic overtones"),
    Instrument("lead", "Lilac Lead", "Lead", "Rounded lead with a little edge"),
    Instrument("lead.chip", "Pocket Chip", "Lead", "Square-wave arcade lead"),
    Instrument("lead.saw", "Twin Saw", "Lead", "Two slightly detuned saws"),
    Instrument("pad", "Moon Pad", "Pad", "Slow, detuned wash"),
    Instrument("pad.air", "Air Choir", "Pad", "Breathy harmonics and soft noise"),
)

BY_ID = {i.id: i for i in INSTRUMENTS}
DEFAULTS = ("kick", "snare", "hat", "perc", "bass", "keys", "lead", "pad")
KIT_NAMES = ("kick", "snare", "hat", "perc")


def available(kit=None):
    return INSTRUMENTS + tuple(
        Instrument(f"kit.{key}", f"Kit {key.title()}", "Kit", "Loaded from your sample pack", row)
        for row, key in enumerate(KIT_NAMES) if kit and any(k[0] == row for k in kit)
    )


def valid_id(value):
    return isinstance(value, str) and (value == "auto" or value in BY_ID
                                      or value in {f"kit.{key}" for key in KIT_NAMES})


def label(track, row, kit=None):
    key = track.instrument
    if key == "auto":
        key = DEFAULTS[row]
        if kit and row < 4 and any(k[0] == row for k in kit):
            key = f"kit.{KIT_NAMES[row]}"
    if key.startswith("kit."):
        return "Kit " + key.split(".")[1].title()
    return BY_ID[key].name


@lru_cache(maxsize=64)
def generated_drum(inst, tone, rate):
    length = {"snare.clap": .32, "hat.open": .58, "perc.shaker": .20, "perc.tom": .48}[inst]
    t = np.arange(round(rate * length)) / rate
    noise = np.random.default_rng(521 + tone).uniform(-1, 1, t.size)
    high = np.diff(noise, prepend=0) * .55
    if inst == "snare.clap":
        env = sum(np.exp(-100 * np.maximum(t - offset, 0)) * (t >= offset)
                  for offset in (0, .012, .025)) + .32 * np.exp(-14 * t)
        wave = .38 * high * env
    elif inst == "hat.open":
        wave = .42 * high * np.exp(-(8 + tone) * t)
    elif inst == "perc.shaker":
        wave = .47 * high * np.maximum(0, np.sin(2 * np.pi * 8 * t)) * np.exp(-12 * t)
    else:
        phase = 2 * np.pi * ((98 + 8 * tone) * t + 2 * (1 - np.exp(-23 * t)))
        wave = .64 * np.sin(phase) * np.exp(-11 * t)
    out = (wave * np.minimum(t * 1100, 1) * np.minimum((t[-1] - t) * 120, 1)).astype(np.float32)
    out.flags.writeable = False
    return out


def tonal(inst, note, tone, frames, rate):
    gate = frames / rate
    release = .38 if inst.startswith("pad") else .20 if inst.startswith("keys") else .10
    attack = .085 if inst.startswith("pad") else .009
    t = np.arange(max(1, round((gate + release) * rate))) / rate
    pitch = midi_to_hz(note)
    p = pitch * t
    sine = np.sin(2 * np.pi * p)
    triangle = 1 - 4 * np.abs(p % 1 - .5)
    # Additive saw and square oscillators omit harmonics above Nyquist.
    def harmonics(freq, odd=False):
        count = min(18, int(rate * .48 / freq))
        wave = np.zeros_like(t)
        for h in range(1, count + 1, 2 if odd else 1):
            wave += np.sin(2 * np.pi * (freq * h) * t) / h
        return wave * (.75 if odd else .54)

    if inst == "bass":
        signal = .87 * sine + .13 * np.sin(4 * np.pi * p)
    elif inst == "bass.acid":
        signal = .6 * harmonics(pitch) * np.exp(-4 * t) + .42 * sine
    elif inst == "bass.fm":
        signal = np.sin(2 * np.pi * p + (1.8 + .2 * tone) * np.sin(4 * np.pi * p) * np.exp(-4 * t))
    elif inst == "keys":
        signal = .75 * sine + .22 * np.sin(4 * np.pi * p) * np.exp(-11 * t)
    elif inst == "keys.pluck":
        signal = (.65 * triangle + .25 * np.sin(6 * np.pi * p)) * np.exp(-8 * t)
    elif inst == "keys.bell":
        signal = np.sin(2 * np.pi * p + 1.7 * np.sin(2 * np.pi * 2.71 * p) * np.exp(-8 * t)) * np.exp(-3 * t)
    elif inst == "lead":
        signal = .53 * triangle + .4 * sine
    elif inst == "lead.chip":
        signal = .68 * harmonics(pitch, odd=True)
    elif inst == "lead.saw":
        signal = .48 * harmonics(pitch) + .36 * harmonics(pitch * 1.006)
    elif inst == "pad":
        signal = .45 * sine + .33 * np.sin(2 * np.pi * p * 1.009) + .14 * triangle
    else:
        breath = np.random.default_rng(note + 173).uniform(-1, 1, t.size)
        signal = .65 * sine + .17 * np.sin(4 * np.pi * p) + .03 * breath
    # Variation changes the harmonic color rather than the note.
    signal = (1 - .09 * tone) * signal + .07 * tone * np.sin(6 * np.pi * p)
    env = np.minimum(t / attack, 1) * np.clip((gate + release - t) / release, 0, 1)
    return (.34 * signal * env).astype(np.float32)


def voice(track, row, note, tone, frames, rate=RATE, kit=None):
    key = track.instrument
    if key == "auto":
        key = f"kit.{KIT_NAMES[row]}" if kit and row < 4 and any(k[0] == row for k in kit) else DEFAULTS[row]
    if key.startswith("kit."):
        drum = KIT_NAMES.index(key.split(".", 1)[1])
        src = (kit or {}).get((drum, tone))
        if src is None:
            return drum_voice(drum, tone, rate)
        if rate == RATE:
            return src
        places = np.arange(round(src.size * rate / RATE)) * RATE / rate
        return np.interp(places, np.arange(src.size), src, right=0).astype(np.float32)
    inst = BY_ID[key]
    if inst.drum is not None:
        return drum_voice(inst.drum, (tone + inst.variant) % 5, rate)
    if inst.group == "Drum":
        return generated_drum(key, tone, rate)
    return tonal(key, note, tone, frames, rate)
