"""Optional PortAudio playback and a loop-synced audition mixer."""
from contextlib import suppress
from threading import Lock
from time import monotonic

import numpy as np

from synth import RATE


class Player:
    def __init__(self):
        self.stream = None
        self.samples = None
        self.pos = 0
        self.display_pos = 0
        self.anchor = None
        self.blocksize = 0
        self.pending = None
        self.previews = []
        self.lock = Lock()

    def _callback(self, outdata, frames, time_info, _status):
        with self.lock:
            stereo = self.samples.ndim == 2
            out = outdata if stereo else outdata[:, 0]
            done = 0
            self.display_pos = self.pos
            self.blocksize = frames
            self.anchor = (monotonic() + time_info.outputBufferDacTime - time_info.currentTime
                           if time_info is not None else None)
            while done < frames:
                n = min(frames - done, len(self.samples) - self.pos)
                out[done:done+n] = self.samples[self.pos:self.pos+n]
                done += n
                self.pos += n
                if self.pos == len(self.samples):
                    self.pos = 0
                    if self.pending is not None:
                        self.samples, self.pending = self.pending, None
            carry = []
            for voice, index in self.previews:
                n = min(frames, len(voice) - index)
                out[:n] += voice[index:index+n]
                if index + n < len(voice):
                    carry.append((voice, index + n))
            self.previews = carry
            if carry or np.any(np.abs(out) > 1):
                np.clip(out, -1, 1, out=out)

    def position(self):
        with self.lock:
            if self.anchor is None or self.samples is None:
                return self.display_pos
            advance = min(self.blocksize, max(-3 * self.blocksize, round((monotonic() - self.anchor) * RATE)))
            return (self.display_pos + advance) % len(self.samples)

    def replace_next_loop(self, samples):
        with self.lock:
            if self.samples is not None and self.samples.shape != samples.shape:
                raise ValueError("Replacing a loop requires the same frame and channel count")
            self.pending = samples

    @staticmethod
    def device():
        try:
            import sounddevice as sd
            return sd
        except (ImportError, OSError) as exc:
            raise RuntimeError("Live audio needs sounddevice and PortAudio. WAV export still works.") from exc

    def preview(self, samples):
        if self.stream is not None:
            with self.lock:
                self.previews = (self.previews + [(samples, 0)])[-12:]
        else:
            sd = self.device()
            try:
                sd.play(samples, samplerate=RATE, blocking=False)
            except Exception as exc:
                raise RuntimeError("No usable playback device. You can still export a WAV.") from exc

    def start(self, samples):
        self.stop()
        sd = self.device()
        self.samples = samples
        self.pos = self.display_pos = 0
        self.anchor = self.pending = None
        self.previews = []
        try:
            sd.stop()
            self.stream = sd.OutputStream(samplerate=RATE, channels=2 if samples.ndim == 2 else 1,
                                          dtype="float32", callback=self._callback, latency="low")
            self.stream.start()
        except Exception as exc:
            self.stop()
            raise RuntimeError("No usable playback device. You can still export a WAV.") from exc

    def stop(self):
        stream, self.stream = self.stream, None
        if stream is not None:
            with suppress(Exception):
                stream.abort()
            with suppress(Exception):
                stream.close()
        self.previews = []
