"""Процедурные текстуры (numpy -> panda3d.core.Texture)."""
import zlib

import numpy as np
from panda3d.core import SamplerState, Texture

import config


# ====================================================================
#  Вспомогательные функции
# ====================================================================
def array_to_texture(name, arr, repeat=True, mipmap=True, aniso=8):
    """float-массив HxWx{3,4} (0..1, строка 0 — верх) -> Texture."""
    a = np.clip(arr, 0.0, 1.0)
    h, w = a.shape[:2]
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones((h, w, 1))], axis=2)
    data = (a[::-1] * 255.0 + 0.5).astype(np.uint8)
    tex = Texture(name)
    tex.setup2dTexture(w, h, Texture.T_unsigned_byte, Texture.F_rgba8)
    tex.setRamImageAs(data.tobytes(), "RGBA")
    mode = SamplerState.WM_repeat if repeat else SamplerState.WM_clamp
    tex.setWrapU(mode)
    tex.setWrapV(mode)
    if mipmap:
        tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
        if aniso > 1:
            tex.setAnisotropicDegree(aniso)
    else:
        tex.setMinfilter(SamplerState.FT_linear)
    tex.setMagfilter(SamplerState.FT_linear)
    return tex


def _vnoise(h, w, gh, gw, rng):
    """Тайлящийся value-noise 0..1."""
    g = rng.random((gh, gw))
    ys = np.arange(h) * gh / h
    xs = np.arange(w) * gw / w
    y0 = ys.astype(int)
    x0 = xs.astype(int)
    fy = ys - y0
    fx = xs - x0
    fy = fy * fy * (3 - 2 * fy)
    fx = fx * fx * (3 - 2 * fx)
    y1 = (y0 + 1) % gh
    x1 = (x0 + 1) % gw
    a = g[y0][:, x0]
    b = g[y0][:, x1]
    c = g[y1][:, x0]
    d = g[y1][:, x1]
    top = a + (b - a) * fx[None, :]
    bot = c + (d - c) * fx[None, :]
    return top + (bot - top) * fy[:, None]


def fbm(h, w, rng, base=4, octaves=4, persistence=0.5):
    out = np.zeros((h, w))
    amp, tot, n = 1.0, 0.0, base
    for _ in range(octaves):
        gh = max(1, int(n * h / max(h, w)))
        gw = max(1, int(n * w / max(h, w)))
        out += amp * _vnoise(h, w, gh, gw, rng)
        tot += amp
        amp *= persistence
        n *= 2
    return out / tot


def _rect(img, x0, y0, x1, y1, col, a=1.0):
    H, W = img.shape[:2]
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(W, int(x1)), min(H, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    reg = img[y0:y1, x0:x1, :3]
    reg[...] = reg * (1 - a) + np.asarray(col[:3], dtype=float) * a


def _vgrad(img, x0, y0, x1, y1, c0, c1):
    H, W = img.shape[:2]
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(W, int(x1)), min(H, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    t = np.linspace(0, 1, y1 - y0)[:, None, None]
    img[y0:y1, x0:x1, :3] = (np.asarray(c0, float) * (1 - t) +
                             np.asarray(c1, float) * t)


def _streak(img, x, y, w, h, strength=0.2):
    ys, xs = np.mgrid[0:h, 0:w]
    band = np.clip(1 - np.abs(xs + ys * 0.5 - w * 0.6) / (w * 0.2), 0, 1) * strength
    img[y:y + h, x:x + w, :3] += band[..., None]


# ====================================================================
#  Фасады (тайл: 4 окна по ширине = 12 м, 3 этажа = 9.6 м)
# ====================================================================
FACADE_STYLES = {
    0: dict(wall=(0.60, 0.28, 0.20), frame=(0.88, 0.84, 0.74), kind="brick"),
    1: dict(wall=(0.84, 0.76, 0.58), frame=(0.35, 0.30, 0.26), kind="plaster"),
    2: dict(wall=(0.16, 0.20, 0.24), frame=(0.20, 0.24, 0.28), kind="glass"),
    3: dict(wall=(0.60, 0.60, 0.57), frame=(0.25, 0.32, 0.40), kind="panel"),
    4: dict(wall=(0.78, 0.66, 0.44), frame=(0.90, 0.84, 0.68), kind="stone"),
    5: dict(wall=(0.50, 0.32, 0.26), frame=(0.12, 0.12, 0.14), kind="terra"),
}


def _window(img, x, y, w, h, frame, rng, lit=0.12, cross=True):
    _rect(img, x - 4, y - 4, x + w + 4, y + h + 4, frame)
    tone = rng.random()
    top = np.array([0.32, 0.46, 0.58]) * (0.7 + 0.5 * tone)
    bot = np.array([0.10, 0.16, 0.24]) * (0.7 + 0.6 * tone)
    if rng.random() < lit:
        top = np.array([0.95, 0.80, 0.45])
        bot = np.array([0.78, 0.58, 0.30])
    _vgrad(img, x, y, x + w, y + h, top, bot)
    _streak(img, x, y, w, h)
    if rng.random() < 0.3:
        cur = [(0.75, 0.62, 0.50), (0.60, 0.70, 0.78), (0.82, 0.76, 0.62)][int(rng.integers(0, 3))]
        _rect(img, x, y, x + w, y + int(h * rng.uniform(0.2, 0.55)), cur, 0.85)
    if cross:
        _rect(img, x + w // 2 - 2, y, x + w // 2 + 2, y + h, frame)
        _rect(img, x, y + int(h * 0.38) - 2, x + w, y + int(h * 0.38) + 2, frame)
    _rect(img, x - 8, y + h + 4, x + w + 8, y + h + 9, np.asarray(frame) * 0.8 + 0.15)


def make_facade(style, rng):
    W, H = 512, 384
    st = FACADE_STYLES[style]
    img = np.ones((H, W, 4))
    img[..., :3] = st["wall"]
    n = fbm(H, W, rng)
    img[..., :3] *= (0.86 + 0.28 * n)[..., None]
    kind = st["kind"]
    frame = st["frame"]
    if kind == "brick":
        rows = np.arange(H) // 7
        xs = np.arange(W)[None, :]
        mortar = ((np.arange(H) % 7) < 1)[:, None] | (((xs + (rows[:, None] % 2) * 8) % 16) < 1)
        img[..., :3][mortar] *= 0.72
    elif kind == "stone":
        line = (np.arange(H) % 16) < 1
        img[..., :3][line] *= 0.82
    elif kind == "panel":
        for k in range(0, W, 64):
            img[:, k:k + 2, :3] *= 0.75
        for k in range(0, H, 64):
            img[k:k + 2, :, :3] *= 0.75
    elif kind == "glass":
        img[..., :3] = np.asarray(st["wall"]) * (0.8 + 0.3 * n)[..., None]
    for row in range(3):
        for col in range(4):
            x0, y0 = col * 128, row * 128
            if kind == "glass":
                for py in range(2):
                    for px in range(2):
                        gx, gy = x0 + 6 + px * 61, y0 + 6 + py * 61
                        tone = rng.random()
                        top = np.array([0.30, 0.52, 0.62]) * (0.75 + 0.5 * tone)
                        bot = np.array([0.10, 0.22, 0.32]) * (0.8 + 0.5 * tone)
                        _vgrad(img, gx, gy, gx + 57, gy + 57, top, bot)
                        _streak(img, gx, gy, 57, 57, 0.15)
            elif kind == "plaster":
                _window(img, x0 + 29, y0 + 22, 70, 82, frame, rng)
                if rng.random() < 0.5:
                    sh = [(0.25, 0.45, 0.30), (0.45, 0.30, 0.20)][int(rng.integers(0, 2))]
                    _rect(img, x0 + 10, y0 + 22, x0 + 25, y0 + 104, sh)
                    _rect(img, x0 + 103, y0 + 22, x0 + 118, y0 + 104, sh)
            elif kind == "panel":
                _window(img, x0 + 34, y0 + 28, 60, 62, frame, rng)
                _rect(img, x0, y0 + 104, x0 + 128, y0 + 124, (0.42, 0.44, 0.44))
            elif kind == "stone":
                _window(img, x0 + 32, y0 + 26, 64, 84, frame, rng)
                _rect(img, x0 + 24, y0 + 12, x0 + 104, y0 + 22, frame)
                if row == 0:
                    _rect(img, x0, y0, x0 + 128, y0 + 6, frame)
            elif kind == "terra":
                _window(img, x0 + 20, y0 + 24, 88, 80, frame, rng, cross=False)
                _rect(img, x0 + 2, y0, x0 + 8, y0 + 128, (0.78, 0.70, 0.60))
            else:
                _window(img, x0 + 26, y0 + 22, 76, 84, frame, rng)
    return img


# ====================================================================
#  Витрины первого этажа (12 м x 4.5 м)
# ====================================================================
def make_shop(variant, rng):
    W, H = 768, 288
    palettes = [
        ((0.55, 0.50, 0.42), (0.12, 0.25, 0.45), (0.85, 0.25, 0.18), (0.95, 0.92, 0.80)),
        ((0.45, 0.46, 0.50), (0.45, 0.12, 0.15), (0.20, 0.50, 0.30), (0.95, 0.85, 0.40)),
        ((0.62, 0.55, 0.45), (0.10, 0.30, 0.30), (0.90, 0.60, 0.15), (0.92, 0.92, 0.88)),
        ((0.78, 0.70, 0.55), (0.35, 0.22, 0.14), (0.35, 0.22, 0.14), (0.85, 0.80, 0.60)),
    ]
    wall, sign, awn, txt = palettes[variant % 4]
    img = np.ones((H, W, 4))
    img[..., :3] = wall
    n = fbm(H, W, rng)
    img[..., :3] *= (0.88 + 0.24 * n)[..., None]
    _rect(img, 0, 240, W, H, (0.30, 0.29, 0.28))            # цоколь
    if variant == 3:                                         # парадная дверь
        _rect(img, 300, 40, 468, 245, (0.20, 0.14, 0.10))
        _rect(img, 312, 52, 456, 245, (0.38, 0.24, 0.14))
        _rect(img, 382, 52, 386, 245, (0.15, 0.10, 0.07))
        _rect(img, 366, 150, 372, 170, (0.85, 0.72, 0.30))
        _rect(img, 396, 150, 402, 170, (0.85, 0.72, 0.30))
        _rect(img, 285, 20, 483, 40, (0.55, 0.50, 0.44))
        for x0 in (40, 150, 560, 660):
            _window(img, x0, 70, 70, 110, (0.30, 0.26, 0.22), rng)
        return img
    _rect(img, 0, 0, W, 46, sign)                            # вывеска
    x = 40
    while x < W - 120:
        wd = int(rng.integers(30, 90))
        _rect(img, x, 14, x + wd, 32, txt, 0.9)
        x += wd + 16
    for i in range(0, W, 48):                                # маркиза
        c = awn if (i // 48) % 2 == 0 else (0.88, 0.86, 0.80)
        _rect(img, i, 52, i + 48, 88, c)
    _rect(img, 0, 88, W, 94, (0.15, 0.15, 0.16))
    panes = [(20, 230), (250, 300), (330 + 100 + 20, 740)]
    door_x0, door_x1 = 330, 430
    for (a, b) in [(16, 320), (440, 752)]:
        _rect(img, a - 4, 98, b + 4, 244, (0.12, 0.12, 0.13))
        _vgrad(img, a, 102, b, 240, (0.45, 0.62, 0.72), (0.12, 0.20, 0.28))
        _streak(img, a, 102, b - a, 138, 0.18)
        for k in range(int(rng.integers(3, 7))):             # товары за стеклом
            px = int(rng.integers(a + 6, b - 40))
            ph = int(rng.integers(20, 60))
            col = rng.random(3) * 0.6 + 0.2
            _rect(img, px, 236 - ph, px + int(rng.integers(14, 36)), 236, col, 0.9)
    del panes
    _rect(img, door_x0, 98, door_x1, 246, (0.10, 0.10, 0.11))
    _vgrad(img, door_x0 + 6, 104, door_x1 - 6, 244, (0.40, 0.55, 0.65), (0.15, 0.22, 0.30))
    _rect(img, door_x0 + 46, 104, door_x0 + 52, 244, (0.10, 0.10, 0.11))
    _rect(img, door_x0 + 36, 160, door_x0 + 42, 190, (0.8, 0.8, 0.75))
    return img


# ====================================================================
#  Дорога, тротуары, трава, листва
# ====================================================================
def make_asphalt(h, w, rng):
    img = np.ones((h, w, 4))
    base = 0.17 + 0.07 * fbm(h, w, rng, base=4, octaves=5)
    grain = rng.normal(0.0, 0.025, (h, w))
    chips = (rng.random((h, w)) < 0.015) * 0.14
    v = base + grain + chips
    img[..., 0] = v * 1.00
    img[..., 1] = v * 1.00
    img[..., 2] = v * 1.04
    return img


def _blend_mask(img, mask, color, alpha):
    a = (mask * alpha)[..., None]
    img[..., :3] = img[..., :3] * (1 - a) + np.asarray(color, float) * a


def make_avenue(rng):
    """Полотно проспекта: 24.6 м по ширине (u), период 16 м по длине (v)."""
    W, H = 1024, 512
    img = make_asphalt(H, W, rng)
    ppm = W / (2 * config.AVENUE_HALF_W)
    xs = (np.arange(W) + 0.5) / ppm - config.AVENUE_HALF_W
    ym = (np.arange(H) + 0.5) / (H / 16.0)
    for d in (-1, 1):                                        # колея
        for i in range(config.LANES_PER_DIR):
            c = config.lane_center(d, i)
            for off in (-0.85, 0.85):
                band = np.exp(-((xs - (c + off)) / 0.38) ** 2) * 0.035
                img[..., :3] -= band[None, :, None]
    for _ in range(5):                                       # заплатки
        px, py = int(rng.integers(0, W - 120)), int(rng.integers(0, H - 80))
        _rect(img, px, py, px + int(rng.integers(40, 120)), py + int(rng.integers(20, 80)),
              (0.12, 0.12, 0.13), 0.5)
    wear = 0.7 + 0.3 * fbm(H, W, rng, base=8, octaves=3)
    mask = np.zeros((H, W))
    dashed = (ym < 4.0)[:, None]
    for sx in (-1, 1):
        for k in (1, 2):                                     # прерывистые линии полос
            x = sx * (config.MEDIAN_HALF_W + config.LANE_W * k)
            mask = np.maximum(mask, dashed * (np.abs(xs - x) < 0.08)[None, :])
        x = sx * (config.MEDIAN_HALF_W + 0.45)               # сплошные у газона
        mask = np.maximum(mask, np.ones((H, 1)) * (np.abs(xs - x) < 0.09)[None, :])
        x = sx * (config.AVENUE_HALF_W - 0.40)               # край проезжей части
        mask = np.maximum(mask, np.ones((H, 1)) * (np.abs(xs - x) < 0.10)[None, :])
    _blend_mask(img, mask * wear, (0.86, 0.86, 0.80), 0.92)
    return img


def make_street(rng):
    """Поперечная улица: ширина 14 м (u), период 16 м по длине (v)."""
    W, H = 512, 512
    img = make_asphalt(H, W, rng)
    ppm = W / (2 * config.STREET_HALF_W)
    xs = (np.arange(W) + 0.5) / ppm - config.STREET_HALF_W
    ym = (np.arange(H) + 0.5) / (H / 16.0)
    for c in (-3.5, 3.5):
        for off in (-0.85, 0.85):
            band = np.exp(-((xs - (c + off)) / 0.38) ** 2) * 0.035
            img[..., :3] -= band[None, :, None]
    wear = 0.7 + 0.3 * fbm(H, W, rng, base=8, octaves=3)
    dashed = (ym < 4.0)[:, None]
    mask = dashed * (np.abs(xs) < 0.08)[None, :]
    for sx in (-1, 1):
        x = sx * (config.STREET_HALF_W - 0.35)
        mask = np.maximum(mask, np.ones((H, 1)) * (np.abs(xs - x) < 0.09)[None, :])
    _blend_mask(img, mask * wear, (0.86, 0.86, 0.80), 0.92)
    return img


def make_sidewalk(rng):
    S = 256
    img = np.ones((S, S, 4))
    n = fbm(S, S, rng, base=8, octaves=3)
    for ty in range(2):
        for tx in range(2):
            tone = 0.50 + rng.uniform(-0.04, 0.05)
            img[ty * 128:(ty + 1) * 128, tx * 128:(tx + 1) * 128, :3] = [tone, tone * 0.98, tone * 0.94]
    img[..., :3] *= (0.9 + 0.2 * n)[..., None]
    img[..., :3] += rng.normal(0, 0.012, (S, S, 1))
    for k in (0, 128):
        img[k:k + 2, :, :3] *= 0.55
        img[:, k:k + 2, :3] *= 0.55
    return img


def make_grass(rng):
    S = 256
    n = fbm(S, S, rng, base=6, octaves=5)[..., None]
    a = np.array([0.17, 0.34, 0.10])
    b = np.array([0.30, 0.48, 0.15])
    img = np.ones((S, S, 4))
    img[..., :3] = a * (1 - n) + b * n
    img[..., :3] += rng.normal(0, 0.03, (S, S, 1))
    return img


def make_foliage(rng):
    S = 256
    n = fbm(S, S, rng, base=10, octaves=4)[..., None]
    a = np.array([0.10, 0.28, 0.07])
    b = np.array([0.26, 0.50, 0.14])
    img = np.ones((S, S, 4))
    img[..., :3] = a * (1 - n) + b * n
    spots = (rng.random((S, S)) < 0.05)[..., None]
    img[..., :3] = np.where(spots, img[..., :3] * 1.35, img[..., :3])
    return img


def make_roof(kind, rng):
    S = 128
    img = np.ones((S, S, 4))
    n = fbm(S, S, rng, base=8, octaves=3)
    if kind == "tile":
        img[..., :3] = np.array([0.52, 0.22, 0.15])
        rows = (np.arange(S) % 16) < 2
        img[..., :3][rows, :] *= 0.6
        img[..., :3] *= (0.85 + 0.3 * n)[..., None]
    else:
        v = 0.27 + 0.08 * n + rng.normal(0, 0.02, (S, S))
        img[..., 0] = v
        img[..., 1] = v
        img[..., 2] = v * 1.05
    return img


def make_cloud(rng):
    W, H = 256, 128
    ys, xs = np.mgrid[0:H, 0:W]
    a = np.zeros((H, W))
    for _ in range(14):
        cx, cy = rng.uniform(50, 206), rng.uniform(50, 80)
        r = rng.uniform(18, 38)
        a += np.exp(-(((xs - cx) / r) ** 2 + ((ys - cy) / (r * 0.6)) ** 2))
    a = np.clip(a * 0.7, 0, 1)
    img = np.ones((H, W, 4))
    shade = 0.78 + 0.22 * (1 - ys / H)
    img[..., 0] = 0.95 * shade
    img[..., 1] = 0.96 * shade
    img[..., 2] = 1.0 * shade
    img[..., 3] = a
    return img


def make_sunglow():
    S = 256
    ys, xs = np.mgrid[0:S, 0:S]
    r = np.hypot((xs - S / 2) / (S / 2), (ys - S / 2) / (S / 2))
    a = np.clip(np.exp(-(r / 0.10) ** 2) * 1.4 + np.exp(-(r / 0.45) ** 2) * 0.45, 0, 1)
    a *= np.clip(1.0 - r, 0, 1)
    img = np.ones((S, S, 4))
    img[..., 0] = 1.0
    img[..., 1] = 0.93
    img[..., 2] = 0.78
    img[..., 3] = a
    return img


class TextureLibrary:
    """Ленивый кэш процедурных текстур."""

    def __init__(self):
        self.cache = {}

    def get(self, name):
        tex = self.cache.get(name)
        if tex is None:
            tex = self.cache[name] = self._make(name)
        return tex

    def _make(self, name):
        rng = np.random.default_rng(zlib.crc32(name.encode("utf8")))
        if name == "avenue":
            return array_to_texture(name, make_avenue(rng), aniso=16)
        if name == "street":
            return array_to_texture(name, make_street(rng), aniso=16)
        if name == "sidewalk":
            return array_to_texture(name, make_sidewalk(rng))
        if name == "grass":
            return array_to_texture(name, make_grass(rng))
        if name == "foliage":
            return array_to_texture(name, make_foliage(rng))
        if name == "roof_gravel":
            return array_to_texture(name, make_roof("gravel", rng))
        if name == "roof_tile":
            return array_to_texture(name, make_roof("tile", rng))
        if name.startswith("facade"):
            return array_to_texture(name, make_facade(int(name[6:]), rng))
        if name.startswith("shop"):
            return array_to_texture(name, make_shop(int(name[4:]), rng))
        if name == "cloud":
            return array_to_texture(name, make_cloud(rng), repeat=False)
        if name == "sunglow":
            return array_to_texture(name, make_sunglow(), repeat=False, mipmap=False)
        raise KeyError("Неизвестная текстура: %s" % name)
