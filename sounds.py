"""Procedural sound effects (no asset files). Backends: pygame (best) -> winsound (Windows) -> silent."""
import atexit
import io
import os
import shutil
import tempfile
import time
import wave
import numpy as np

SR = 44100
COOLDOWN = {"hit": 0.04, "wall": 0.05}           # seconds between repeats of the same sound
IMPORTANT = {"goal", "win", "lose", "serve"}     # the only ones winsound can play (one at a time)


def _tone(freq, dur, harm=(1.0,), vib_hz=0.0, vib_depth=0.0, slide=0.0, attack=0.01, release=0.06):
    t = np.arange(int(SR * dur)) / SR
    f = freq * (1 + slide * t / dur) * (1 + vib_depth * np.sin(2 * np.pi * vib_hz * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(a * np.sin((k + 1) * ph) for k, a in enumerate(harm)) / sum(harm)
    return x * np.minimum(1.0, t / attack) * np.clip((dur - t) / release, 0, 1)


def _wav(x, vol=0.8):
    x = np.asarray(x, dtype=np.float64)
    x = x / (np.max(np.abs(x)) + 1e-9) * vol
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    bio = io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return bio.getvalue()


def make_sounds():
    rng = np.random.default_rng(1)
    s = {}

    t = np.arange(int(SR * 0.12)) / SR                           # paddle hit: low "thock"
    ph = 2 * np.pi * np.cumsum(80 + 160 * np.exp(-t * 20)) / SR
    s["hit"] = _wav(np.sin(ph) * np.exp(-t * 28) + 0.25 * rng.uniform(-1, 1, len(t)) * np.exp(-t * 100), 0.9)

    t = np.arange(int(SR * 0.07)) / SR                           # wall bounce: short "tick"
    s["wall"] = _wav(np.sin(2 * np.pi * 900 * t) * np.exp(-t * 60)
                     + 0.5 * np.sin(2 * np.pi * 1350 * t) * np.exp(-t * 70), 0.5)

    s["serve"] = _wav(_tone(880, 0.10, (1, 0.3), attack=0.005, release=0.05), 0.5)

    d = 0.9                                                       # goal: two air-horn blasts
    t = np.arange(int(SR * d)) / SR
    vib = 1 + 0.01 * np.sin(2 * np.pi * 6 * t)
    horn = sum((1.0 / k) * np.sin(2 * np.pi * 330 * k * t * vib) for k in (1, 3, 5, 7))
    tt = t % 0.45
    env = np.minimum(1.0, tt / 0.02) * np.clip((0.38 - tt) / 0.06, 0, 1)
    s["goal"] = _wav(horn * env, 0.8)

    h = (1.0, 0.5, 0.3, 0.15)                                     # win: rising fanfare
    notes = [_tone(523.25, 0.14, h), _tone(659.25, 0.14, h), _tone(783.99, 0.14, h)]
    last = _tone(1046.5, 0.7, h, release=0.3) + 0.5 * _tone(659.25, 0.7, h, release=0.3) \
        + 0.5 * _tone(783.99, 0.7, h, release=0.3)
    s["win"] = _wav(np.concatenate(notes + [last]), 0.8)

    h = (1.0, 0.6, 0.4, 0.2)                                      # lose: sad "wah wah wah waaah"
    parts = [_tone(311.1, 0.3, h, 5, 0.02), _tone(293.7, 0.3, h, 5, 0.02), _tone(277.2, 0.3, h, 5, 0.02),
             _tone(233.1, 1.0, h, 6, 0.04, slide=-0.12, release=0.4)]
    s["lose"] = _wav(np.concatenate(parts), 0.8)
    return s


class SoundManager:
    def __init__(self, enabled=True):
        self.backend = None
        self.muted = False
        self._pending = []
        self._last = {}
        if not enabled:
            self.muted = True
            return
        self.wavs = make_sounds()
        try:
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            import pygame
            pygame.mixer.pre_init(SR, -16, 1, 512)
            pygame.mixer.init()
            self._pg = pygame
            self.sounds = {k: pygame.mixer.Sound(file=io.BytesIO(v)) for k, v in self.wavs.items()}
            self.backend = "pygame"
        except Exception:
            try:
                import winsound
                self._ws = winsound
                self._dir = tempfile.mkdtemp(prefix="airhockey_")
                atexit.register(shutil.rmtree, self._dir, ignore_errors=True)
                self._files = {}
                for name, data in self.wavs.items():
                    path = os.path.join(self._dir, name + ".wav")
                    with open(path, "wb") as f:
                        f.write(data)
                    self._files[name] = path
                self.backend = "winsound"
                print("Using basic Windows sound. For the full effects run:  pip install pygame")
            except ImportError:
                self.backend = None
        if self.backend is None:
            print("Sound is off. To enable it run:  pip install pygame")

    def play(self, name, volume=1.0):
        if self.muted or self.backend is None:
            return
        now = time.time()
        if now - self._last.get(name, 0.0) < COOLDOWN.get(name, 0.0):
            return
        self._last[name] = now
        try:
            if self.backend == "pygame":
                snd = self.sounds[name]
                snd.set_volume(max(0.0, min(1.0, volume)))
                snd.play()
            elif name in IMPORTANT:
                # winsound cannot play from memory asynchronously, so play the temp file instead
                self._ws.PlaySound(self._files[name], self._ws.SND_FILENAME | self._ws.SND_ASYNC)
        except Exception:
            self.backend = None          # sound broke: carry on silently instead of crashing

    def schedule(self, name, delay):
        self._pending.append((time.time() + delay, name))

    def update(self):
        if not self._pending:
            return
        now = time.time()
        due = [p for p in self._pending if p[0] <= now]
        self._pending = [p for p in self._pending if p[0] > now]
        for _, name in due:
            self.play(name)

    def cancel_pending(self):
        self._pending.clear()

    def toggle_mute(self):
        self.muted = not self.muted
        if self.muted and self.backend == "pygame":
            self._pg.mixer.stop()
        return self.muted
