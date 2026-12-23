"""Процедурная музыка и звук двигателя: генерируются при первом запуске в ~/.street_rush/audio."""
import wave
from pathlib import Path

import numpy as np

import config

SR = 22050
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name, octave):
    base = NOTE[name[0]] + (1 if len(name) > 1 and name[1] == "#" else 0)
    return 440.0 * 2 ** ((base + 12 * (octave - 4) - 9) / 12.0)


def _env(n, a=0.01, r=0.1):
    e = np.ones(n)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] *= np.linspace(1, 0, nr)
    return e


def saw(f, n, detune=0.0):
    t = np.arange(n) / SR
    return 2.0 * ((t * f * (1 + detune)) % 1.0) - 1.0


def square(f, n):
    t = np.arange(n) / SR
    return np.sign(np.sin(2 * np.pi * f * t))


def lowpass(x, k):
    """Простой фильтр скользящим средним (k — длина окна)."""
    if k <= 1:
        return x
    c = np.cumsum(np.insert(x, 0, 0.0))
    y = (c[k:] - c[:-k]) / k
    return np.concatenate([np.full(k - 1, y[0]), y])


def _write(path, data):
    data = np.clip(data, -1, 1)
    pcm = (data * 32000).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _place(buf, sig, start):
    end = min(len(buf), start + len(sig))
    if end > start:
        buf[start:end] += sig[:end - start]


def make_track(kind):
    """kind: menu / garage / drive / danger. Возвращает массив ровно по тактам (цикл)."""
    spec = {
        "menu":   dict(bpm=62, prog=[("A", 2), ("F", 2), ("C", 3), ("G", 2)], pad=0.35, arp=0.10, kick=0.0, bass=0.20),
        "garage": dict(bpm=78, prog=[("D", 2), ("A", 2), ("B", 2), ("G", 2)], pad=0.30, arp=0.16, kick=0.18, bass=0.22),
        "drive":  dict(bpm=118, prog=[("A", 1), ("A", 1), ("F", 1), ("G", 1)], pad=0.18, arp=0.16, kick=0.50, bass=0.40),
        "danger": dict(bpm=148, prog=[("A", 1), ("A#", 1), ("A", 1), ("G#", 1)], pad=0.22, arp=0.22, kick=0.60, bass=0.46),
    }[kind]
    beat = 60.0 / spec["bpm"]
    bar = int(beat * 4 * SR)
    prog = spec["prog"]
    buf = np.zeros(bar * len(prog))
    minor = [0, 3, 7, 10]
    for bi, (nm, octv) in enumerate(prog):
        root = hz(nm, octv)
        off = bi * bar
        # бас (8-е)
        for i in range(8):
            n = int(beat * 0.5 * SR)
            sig = lowpass(saw(root, n), 6) * _env(n, 0.005, 0.12) * spec["bass"]
            _place(buf, sig, off + i * n)
        # пэд (аккорд на такт)
        n = bar
        pad = np.zeros(n)
        for st in minor[:3]:
            f = root * 4 * 2 ** (st / 12.0)
            pad += saw(f, n, 0.002) + saw(f, n, -0.003)
        pad = lowpass(pad, 24) * _env(n, 0.8, 0.8) * spec["pad"] / 5.0
        _place(buf, pad, off)
        # арпеджио (16-е)
        if spec["arp"] > 0:
            n = int(beat * 0.25 * SR)
            for i in range(16):
                f = root * 8 * 2 ** (minor[(i * 3) % 4] / 12.0)
                sig = lowpass(square(f, n), 4) * _env(n, 0.003, 0.08) * spec["arp"] * 0.4
                _place(buf, sig, off + i * n)
        # бочка
        if spec["kick"] > 0:
            n = int(0.18 * SR)
            t = np.arange(n) / SR
            kick = np.sin(2 * np.pi * (110 * np.exp(-t * 22) + 40) * t) * np.exp(-t * 14) * spec["kick"]
            for i in range(4):
                _place(buf, kick, off + int(i * beat * SR))
        if kind == "danger":
            n = int(0.06 * SR)
            rng = np.random.default_rng(bi)
            hat = rng.standard_normal(n) * np.linspace(1, 0, n) * 0.10
            for i in range(16):
                _place(buf, hat, off + int(i * beat * 0.25 * SR))
    peak = np.max(np.abs(buf)) or 1.0
    return buf / peak * 0.8


def make_engine():
    """Короткий цикл двигателя (1 с, период кратен тону)."""
    n = SR
    t = np.arange(n) / SR
    f = 55.0
    x = np.zeros(n)
    for h, a in ((1, 1.0), (2, 0.7), (3, 0.45), (4, 0.3), (6, 0.18)):
        x += a * np.sin(2 * np.pi * f * h * t)
    x *= 0.6 + 0.4 * np.sin(2 * np.pi * f * 0.5 * t) ** 2          # пульсация цилиндров
    x += lowpass(np.random.default_rng(3).standard_normal(n), 8) * 0.25
    return x / np.max(np.abs(x)) * 0.7


def make_boost():
    n = int(1.2 * SR)
    rng = np.random.default_rng(9)
    x = lowpass(rng.standard_normal(n), 3) * np.linspace(0.6, 1, n)
    x += 0.2 * np.sin(2 * np.pi * 90 * np.arange(n) / SR)
    return x / np.max(np.abs(x)) * 0.7


def make_gunshot():
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(11)
    x = rng.standard_normal(n) * np.exp(-t * 28) + 0.7 * np.sin(2 * np.pi * 150 * np.exp(-t * 10) * t) * np.exp(-t * 14)
    return x / np.max(np.abs(x)) * 0.8


class Audio:
    SCENES = {"menu": ("menu",), "garage": ("garage",), "drive": ("drive",), "danger": ("danger",),
              "none": ()}

    def __init__(self, base, settings):
        self.base, self.settings = base, settings
        self.dir = config.SAVE_DIR / "audio"
        self.tracks, self.vol, self.target = {}, {}, {}
        self.engine = self.boost = self.gun = None
        self.scene = "none"
        self.ok = False
        try:
            self._load()
            self.ok = True
        except Exception as exc:        # звук не должен мешать запуску
            print("Звук отключён:", exc)

    def _file(self, name, maker):
        path = self.dir / (name + ".wav")
        if not path.exists():
            self.dir.mkdir(parents=True, exist_ok=True)
            _write(path, maker())
        return path

    def _load(self):
        from panda3d.core import Filename
        L = self.base.loader

        def fn(p):
            return Filename.fromOsSpecific(str(p))
        for k in ("menu", "garage", "drive", "danger"):
            snd = L.loadMusic(fn(self._file("music_" + k, lambda k=k: make_track(k))))
            snd.setLoop(True)
            snd.setVolume(0.0)
            snd.play()
            self.tracks[k] = snd
            self.vol[k] = 0.0
            self.target[k] = 0.0
        self.engine = L.loadSfx(fn(self._file("engine", make_engine)))
        self.engine.setLoop(True)
        self.engine.setVolume(0.0)
        self.engine.play()
        self.boost = L.loadSfx(fn(self._file("boost", make_boost)))
        self.boost.setLoop(True)
        self.boost.setVolume(0.0)
        self.boost.play()
        self.gun = L.loadSfx(fn(self._file("gunshot", make_gunshot)))

    def set_scene(self, name):
        self.scene = name
        for k in self.tracks:
            self.target[k] = 1.0 if k in self.SCENES.get(name, ()) else 0.0

    def update(self, dt):
        if not self.ok:
            return
        mv = float(self.settings.get("music_volume", 0.6))
        for k, snd in self.tracks.items():
            self.vol[k] += (self.target[k] - self.vol[k]) * min(1.0, dt * 1.2)
            snd.setVolume(max(0.0, self.vol[k] * mv))

    def drive_sound(self, active, rpm01=0.0, boosting=False):
        if not self.ok:
            return
        sv = float(self.settings.get("sfx_volume", 0.8))
        if active:
            self.engine.setPlayRate(0.55 + 1.6 * max(0.0, min(1.2, rpm01)))
            self.engine.setVolume(0.35 * sv)
            self.boost.setVolume(0.45 * sv if boosting else 0.0)
        else:
            self.engine.setVolume(0.0)
            self.boost.setVolume(0.0)

    def shot(self):
        if self.ok and self.gun:
            self.gun.setVolume(0.35 * float(self.settings.get("sfx_volume", 0.8)))
            self.gun.play()
