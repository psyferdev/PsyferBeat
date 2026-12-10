"""Original synthetic percussion with five deterministic variations per voice."""
from functools import lru_cache

import numpy as np

from synth import RATE


@lru_cache(maxsize=64)
def drum_voice(track, tone=0, rate=RATE):
    rng = np.random.default_rng(1941 + 31 * track + tone)
    t = np.arange(round(rate * (0.37, 0.26, 0.14, 0.25)[track])) / rate
    noise = rng.uniform(-1, 1, t.size)
    bright = np.diff(noise, prepend=0) * 0.55
    if track == 0:
        phase = 2 * np.pi * ((48 + 2 * tone) * t + 2.3 * (1 - np.exp(-35 * t)))
        y = 0.76 * np.sin(phase) * np.exp(-13 * t) + 0.09 * noise * np.exp(-145 * t)
    elif track == 1:
        y = (0.53 * bright * np.exp(-20 * t)
             + 0.27 * np.sin(2 * np.pi * (168 + 9 * tone) * t) * np.exp(-31 * t))
    elif track == 2:
        y = 0.34 * bright * np.exp(-(38 - 4 * tone) * t)
    else:
        y = (0.33 * np.sin(2 * np.pi * (296 + 26 * tone) * t)
             + 0.17 * np.sin(2 * np.pi * 519 * t) + 0.15 * bright) * np.exp(-25 * t)
    fade = np.minimum(t * 800, 1) * np.minimum((t[-1] - t) * 220, 1)
    result = (y * fade).astype(np.float32)
    result.flags.writeable = False
    return result
