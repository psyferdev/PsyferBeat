"""Optional PortAudio adapter. Offline rendering never imports sounddevice."""
from contextlib import suppress
from threading import Lock

from synth import RATE


class Player:
    def __init__(self):
        self.stream = None
        self.samples = None
        self.pos = 0
        self.display_pos = 0
        self.pending = None
        self.lock = Lock()

    def _callback(self, outdata, frames, _time_info, _status):
        with self.lock:
            out = outdata[:, 0]
            done = 0
            self.display_pos = self.pos
            while done < frames:
                n = min(frames - done, self.samples.size - self.pos)
                out[done:done+n] = self.samples[self.pos:self.pos+n]
                done += n
                self.pos += n
                if self.pos == self.samples.size:
                    self.pos = 0
                    if self.pending is not None:
                        self.samples, self.pending = self.pending, None

    def position(self):
        with self.lock:
            return self.display_pos

    def replace_next_loop(self, samples):
        with self.lock:
            self.pending = samples

    def start(self, samples):
        self.stop()
        try:
            import sounddevice as sd
        except (ImportError, OSError) as exc:
            raise RuntimeError("Live audio needs sounddevice and PortAudio. WAV export still works.") from exc
        self.samples = samples
        self.pos = self.display_pos = 0
        self.pending = None
        try:
            self.stream = sd.OutputStream(samplerate=RATE, channels=1, dtype="float32",
                                          callback=self._callback, latency="low")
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
