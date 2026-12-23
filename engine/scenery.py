"""Потоковая сцена: чанки шоссе с разрушенным городом по бокам."""
import math
import random

from engine.meshutil import MeshBuilder

CHUNK = 90.0
ROAD_HALF = 8.0
Z_UP = (0, 0, 1)


def _lit(c, k):
    return (min(1.0, c[0] * k), min(1.0, c[1] * k), min(1.0, c[2] * k), 1.0)


class ChunkBuilder:
    """Строит один чанк по индексу детерминированно (по seed уровня)."""

    GROUND = {"city": (0.13, 0.12, 0.10), "suburb": (0.11, 0.13, 0.09), "industrial": (0.12, 0.11, 0.10),
              "village": (0.12, 0.14, 0.08), "forest": (0.06, 0.11, 0.05), "tunnel": (0.12, 0.12, 0.12),
              "bridge": (0.03, 0.06, 0.10), "snow": (0.70, 0.74, 0.82), "wasteland": (0.30, 0.22, 0.12),
              "base": (0.12, 0.13, 0.10), "flooded": (0.04, 0.09, 0.13), "port": (0.14, 0.14, 0.15)}

    def __init__(self, seed, length, tint, biome="city"):
        self.seed = seed
        self.length = length
        self.tint = tint
        self.biome = biome

    # ------------------------------------------------------------ основной вход
    def build(self, parent, ci):
        rng = random.Random(self.seed * 100003 + ci * 7919)
        y0 = ci * CHUNK
        root = parent.attachNewNode("chunk%d" % ci)
        lit, unlit, glow = MeshBuilder(), MeshBuilder(), MeshBuilder()
        fires = []
        b = self.biome
        self._road(lit, unlit, rng, y0)
        self._ground(lit, rng, y0)
        if b not in ("tunnel",):
            self._barriers(lit, rng, y0)
        if b == "tunnel":
            self._tunnel(lit, glow, rng, y0, fires)
        else:
            for side in (-1, 1):
                getattr(self, "_side_" + b)(lit, glow, rng, side, y0, fires)
        if b in ("city", "suburb", "wasteland", "industrial"):
            self._props(lit, glow, rng, y0, fires)
        if y0 <= self.length < y0 + CHUNK:
            self._gate(lit, glow, self.length)
        root.attachNewNode(lit.to_geomnode("lit"))
        if unlit.verts:
            u = root.attachNewNode(unlit.to_geomnode("marks"))
            u.setLightOff()
        if glow.verts:
            g = root.attachNewNode(glow.to_geomnode("glow"))
            g.setLightOff()
        return root, fires

    # ------------------------------------------------------------ дорога
    def _road(self, lit, unlit, rng, y0):
        step = 6.0
        xs = (-ROAD_HALF, -4.0, 0.0, 4.0, ROAD_HALF)
        for i in range(int(CHUNK / step)):
            ya, yb = y0 + i * step, y0 + (i + 1) * step
            for j in range(4):
                k = 0.85 + 0.30 * rng.random()
                c = (0.15 * k, 0.155 * k, 0.17 * k, 1.0)
                lit.quad((xs[j], ya, 0), (xs[j + 1], ya, 0), (xs[j + 1], yb, 0), (xs[j], yb, 0), c, outward=Z_UP)
        # разметка (без освещения, чтобы читалась ночью)
        for x, col, dashed in ((-ROAD_HALF + 0.35, (0.78, 0.66, 0.25, 1), False),
                               (ROAD_HALF - 0.35, (0.78, 0.66, 0.25, 1), False),
                               (-4.0, (0.55, 0.55, 0.52, 1), True), (4.0, (0.55, 0.55, 0.52, 1), True),
                               (0.0, (0.80, 0.70, 0.25, 1), True)):
            if dashed:
                d = 0.0
                while d < CHUNK:
                    unlit.quad((x - 0.09, y0 + d, 0.014), (x + 0.09, y0 + d, 0.014),
                               (x + 0.09, y0 + d + 3.0, 0.014), (x - 0.09, y0 + d + 3.0, 0.014), col, outward=Z_UP)
                    d += 7.0
            else:
                unlit.quad((x - 0.1, y0, 0.014), (x + 0.1, y0, 0.014), (x + 0.1, y0 + CHUNK, 0.014),
                           (x - 0.1, y0 + CHUNK, 0.014), col, outward=Z_UP)
        # заплатки и трещины
        for _ in range(rng.randint(2, 6)):
            x, y = rng.uniform(-7, 7), y0 + rng.uniform(2, CHUNK - 2)
            w, l = rng.uniform(0.5, 2.5), rng.uniform(0.8, 4.0)
            unlit.quad((x - w, y - l, 0.012), (x + w, y - l, 0.012), (x + w, y + l, 0.012), (x - w, y + l, 0.012),
                       (0.05, 0.05, 0.055, 1), outward=Z_UP)

    def _ground(self, lit, rng, y0):
        step = 15.0
        base = self.GROUND.get(self.biome, self.GROUND["city"])
        zg = {"bridge": -9.0, "flooded": -0.30}.get(self.biome, -0.02)
        for side in (-1, 1):
            for (xa, xb) in ((ROAD_HALF, 12.0), (12.0, 30.0), (30.0, 70.0)):
                for i in range(int(CHUNK / step)):
                    ya, yb = y0 + i * step, y0 + (i + 1) * step
                    k = 0.8 + 0.4 * rng.random()
                    if self.biome == "bridge" and xa == ROAD_HALF:
                        continue
                    c = (base[0] * k, base[1] * k, base[2] * k, 1.0)
                    a, b = sorted((side * xa, side * xb))
                    lit.quad((a, ya, zg), (b, ya, zg), (b, yb, zg), (a, yb, zg), c, outward=Z_UP)

    def _barriers(self, lit, rng, y0):
        if self.biome == "bridge":
            for side in (-1, 1):
                x = side * (ROAD_HALF + 0.3)
                lit.box(x - 0.1, y0, 0, x + 0.1, y0 + CHUNK, 0.35, (0.40, 0.40, 0.42, 1))
                lit.box(x - 0.05, y0, 1.0, x + 0.05, y0 + CHUNK, 1.12, (0.45, 0.45, 0.48, 1))
                y = y0
                while y < y0 + CHUNK:
                    lit.box(x - 0.07, y, 0, x + 0.07, y + 0.14, 1.12, (0.35, 0.35, 0.38, 1))
                    y += 3.0
            return
        for side in (-1, 1):
            y = y0
            while y < y0 + CHUNK:
                seg = 6.0
                if rng.random() < 0.82:
                    h = 0.8 if rng.random() > 0.2 else 0.45
                    x = side * (ROAD_HALF + 0.4)
                    lit.box(x - 0.35, y, 0, x + 0.35, y + seg - 0.2, h, _lit((0.42, 0.42, 0.40), 0.8 + 0.3 * rng.random()))
                y += seg

    # ------------------------------------------------------------ город
    def _side_city(self, lit, glow, rng, side, y0, fires):
        y = y0 + rng.uniform(0, 6)
        while y < y0 + CHUNK - 8:
            w = rng.uniform(12, 26)
            if y + w > y0 + CHUNK + 6:
                w = y0 + CHUNK + 6 - y
            r = rng.random()
            xin = 14.0 + rng.uniform(0, 5)
            if r < 0.14:            # пустырь с обломками и костром
                self._rubble(lit, rng, side, xin, y, w)
                if rng.random() < 0.5:
                    fires.append((side * (xin + 3), y + w / 2, 0.5))
            else:
                dep = rng.uniform(14, 24)
                h = rng.choice([9, 12, 16, 20, 26, 32, 40]) * rng.uniform(0.8, 1.2)
                self._building(lit, glow, rng, side, xin, y, w, dep, h, fires)
            y += w + rng.uniform(1, 7)

    def _building(self, lit, glow, rng, side, xin, y, w, dep, h, fires):
        x0, x1 = (xin, xin + dep) if side > 0 else (-xin - dep, -xin)
        y1 = y + w
        base = rng.choice([(0.30, 0.29, 0.28), (0.26, 0.25, 0.27), (0.34, 0.30, 0.26), (0.22, 0.24, 0.25)])
        k = 0.8 + 0.4 * rng.random()
        col = _lit(base, k)
        # высоты 4 углов крыши: «обломанная» кровля
        hz = [h - (rng.uniform(0, 0.4 * h) if rng.random() < 0.6 else 0.0) for _ in range(4)]
        c_sw, c_se, c_ne, c_nw = (x0, y), (x1, y), (x1, y1), (x0, y1)
        corners = [c_sw, c_se, c_ne, c_nw]
        for i in range(4):
            a, b = corners[i], corners[(i + 1) % 4]
            ha, hb = hz[i], hz[(i + 1) % 4]
            mx, my = (a[0] + b[0]) / 2 - (x0 + x1) / 2, (a[1] + b[1]) / 2 - (y + y1) / 2
            lit.poly([(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], hb), (a[0], a[1], ha)], col, outward=(mx, my, 0))
        lit.poly([(c[0], c[1], z) for c, z in zip(corners, hz)], _lit(base, 0.6), outward=Z_UP)
        # торчащая арматура / обломки на крыше
        for _ in range(rng.randint(1, 3)):
            bx = rng.uniform(x0 + 1, x1 - 1)
            by = rng.uniform(y + 1, y1 - 1)
            bh = rng.uniform(0.6, 2.5)
            zt = min(hz)
            lit.box(bx - 0.5, by - 0.5, zt, bx + 0.5, by + 0.5, zt + bh, _lit(base, 0.55))
        # окна на стороне дороги
        xf = x0 if side > 0 else x1
        xw = xf - side * 0.03
        zmax = (min(hz[3], hz[0]) if side > 0 else min(hz[1], hz[2])) - 1.5
        ncols = max(1, int((w - 2.0) / 3.0))
        rows = int(max(0.0, zmax - 2.0) / 3.2)
        for rr in range(rows):
            zb = 2.0 + rr * 3.2
            for cc in range(ncols):
                yy = y + 1.5 + cc * ((w - 3.0) / max(1, ncols)) + 0.3
                wd = min(1.6, (w - 3.0) / max(1, ncols) - 0.5)
                if wd <= 0.3:
                    continue
                roll = rng.random()
                if roll < 0.10:        # свет в окне — кто-то ещё жив
                    glow.quad((xw, yy, zb), (xw, yy + wd, zb), (xw, yy + wd, zb + 1.5), (xw, yy, zb + 1.5),
                              (1.0, 0.72, 0.30, 1), outward=(-side, 0, 0))
                elif roll < 0.55:
                    lit.quad((xw, yy, zb), (xw, yy + wd, zb), (xw, yy + wd, zb + 1.5), (xw, yy, zb + 1.5),
                             (0.015, 0.02, 0.03, 1), outward=(-side, 0, 0))
                elif roll < 0.60 and rr == 0:
                    fires.append((xw - side * 1.0, yy + wd / 2, zb + 0.3))   # пожар в окне

    def _rubble(self, lit, rng, side, xin, y, w):
        for _ in range(rng.randint(5, 11)):
            bx = side * (xin + rng.uniform(0, 12))
            by = y + rng.uniform(0, w)
            sx, sy, sz = rng.uniform(0.8, 4), rng.uniform(0.8, 4), rng.uniform(0.5, 2.5)
            lit.box(bx - sx / 2, by - sy / 2, 0, bx + sx / 2, by + sy / 2, sz, _lit((0.28, 0.27, 0.25), 0.7 + 0.5 * rng.random()))
        # торчащие балки
        for _ in range(rng.randint(1, 3)):
            bx = side * (xin + rng.uniform(2, 10))
            by = y + rng.uniform(0, w)
            lit.box(bx - 0.12, by - 0.12, 0, bx + 0.12, by + 0.12, rng.uniform(3, 7), (0.12, 0.11, 0.10, 1))

    # ------------------------------------------------------------ обочина
    def _props(self, lit, glow, rng, y0, fires):
        for _ in range(rng.randint(3, 7)):
            side = rng.choice((-1, 1))
            x = side * rng.uniform(9.6, 12.5)
            y = y0 + rng.uniform(2, CHUNK - 2)
            r = rng.random()
            if r < 0.30:            # сгоревшая машина
                lit.box(x - 0.95, y - 2.2, 0.25, x + 0.95, y + 2.2, 0.85, (0.08, 0.07, 0.06, 1))
                lit.box(x - 0.8, y - 1.0, 0.85, x + 0.8, y + 0.9, 1.35, (0.06, 0.055, 0.05, 1))
                if rng.random() < 0.4:
                    fires.append((x, y, 1.0))
            elif r < 0.55:          # фонарный столб
                lit.box(x - 0.1, y - 0.1, 0, x + 0.1, y + 0.1, 7.5, (0.15, 0.15, 0.16, 1))
                lit.box(x - side * 1.6 - 0.1, y - 0.15, 7.3, x + 0.1, y + 0.15, 7.5, (0.15, 0.15, 0.16, 1))
                if rng.random() < 0.3:
                    glow.box(x - side * 1.6 - 0.25, y - 0.2, 7.2, x - side * 1.2, y + 0.2, 7.3, (1.0, 0.95, 0.7, 1))
            elif r < 0.75:          # мёртвое дерево
                lit.box(x - 0.18, y - 0.18, 0, x + 0.18, y + 0.18, 4.5, (0.10, 0.08, 0.06, 1))
                for _ in range(3):
                    bx, by = rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.2)
                    lit.box(x + bx - 0.05, y + by - 0.05, 3.0, x + bx + 0.05, y + by + 0.05, rng.uniform(4.5, 6.5),
                            (0.10, 0.08, 0.06, 1))
            else:                   # бочки и обломки
                for _ in range(3):
                    bx, by = x + rng.uniform(-1, 1), y + rng.uniform(-1, 1)
                    lit.box(bx - 0.3, by - 0.3, 0, bx + 0.3, by + 0.3, 0.9, (0.3, 0.12, 0.05, 1))

    # ------------------------------------------------------------ финиш
    def _gate(self, lit, glow, y):
        for sx in (-1, 1):
            lit.box(sx * 9.5 - 0.5, y - 0.5, 0, sx * 9.5 + 0.5, y + 0.5, 9, (0.30, 0.30, 0.32, 1))
        lit.box(-10, y - 0.6, 8.2, 10, y + 0.6, 9.2, (0.28, 0.28, 0.30, 1))
        glow.box(-7, y - 0.65, 8.4, 7, y - 0.62, 9.0, (0.2, 0.9, 0.35, 1))
        for sx in (-1, 1):
            glow.box(sx * 9.5 - 0.3, y - 0.55, 9.0, sx * 9.5 + 0.3, y + 0.55, 9.4, (1.0, 0.3, 0.1, 1))

    # ============================================================ биомы
    def _cone_tree(self, lit, rng, x, y, h, snow=False):
        trunk = (0.12, 0.08, 0.05, 1)
        lit.box(x - 0.2, y - 0.2, 0, x + 0.2, y + 0.2, h * 0.3, trunk)
        col = (0.05, 0.14 + 0.06 * rng.random(), 0.06, 1) if not snow else (0.65, 0.70, 0.75, 1)
        for i in range(3):
            r = (1.8 - 0.45 * i) * h / 7.0
            lit.cylinder((x, y, h * (0.22 + 0.24 * i)), r, 0.0, h * 0.42, 7, col, axis="z", caps=(True, False))

    def _gable_house(self, lit, glow, rng, side, xin, y, w, dep, h, fires, wood=True):
        x0, x1 = (xin, xin + dep) if side > 0 else (-xin - dep, -xin)
        y1 = y + w
        base = rng.choice([(0.30, 0.22, 0.14), (0.26, 0.20, 0.16), (0.32, 0.30, 0.26), (0.22, 0.2, 0.2)])
        col = _lit(base, 0.8 + 0.4 * rng.random())
        lit.box(x0, y, 0, x1, y1, h, col)
        ridge = h + 2.0
        xm = (x0 + x1) / 2
        rc = (0.12, 0.08, 0.07, 1)
        lit.poly([(x0 - 0.3, y - 0.3, h), (xm, y - 0.3, ridge), (xm, y1 + 0.3, ridge), (x0 - 0.3, y1 + 0.3, h)], rc, outward=(-1, 0, 1))
        lit.poly([(x1 + 0.3, y - 0.3, h), (xm, y - 0.3, ridge), (xm, y1 + 0.3, ridge), (x1 + 0.3, y1 + 0.3, h)], rc, outward=(1, 0, 1))
        lit.poly([(x0, y, h), (x1, y, h), (xm, y, ridge)], col, outward=(0, -1, 0))
        lit.poly([(x0, y1, h), (x1, y1, h), (xm, y1, ridge)], col, outward=(0, 1, 0))
        xf = x0 if side > 0 else x1
        xw = xf - side * 0.03
        for k in range(max(1, int(w / 4))):
            yy = y + 1.0 + k * (w - 2) / max(1, int(w / 4))
            if rng.random() < 0.15:
                glow.quad((xw, yy, 1.2), (xw, yy + 0.9, 1.2), (xw, yy + 0.9, 2.1), (xw, yy, 2.1), (1.0, 0.7, 0.3, 1), outward=(-side, 0, 0))
            else:
                lit.quad((xw, yy, 1.2), (xw, yy + 0.9, 1.2), (xw, yy + 0.9, 2.1), (xw, yy, 2.1), (0.015, 0.02, 0.03, 1), outward=(-side, 0, 0))

    # ---- пригород
    def _side_suburb(self, lit, glow, rng, side, y0, fires):
        y = y0 + rng.uniform(0, 4)
        while y < y0 + CHUNK - 6:
            w = rng.uniform(9, 14)
            xin = 14.0 + rng.uniform(0, 4)
            r = rng.random()
            if r < 0.15:
                self._rubble(lit, rng, side, xin, y, w)
                if rng.random() < 0.5:
                    fires.append((side * (xin + 3), y + w / 2, 0.5))
            else:
                self._gable_house(lit, glow, rng, side, xin, y, w, rng.uniform(8, 12), rng.uniform(4.5, 7), fires)
                if rng.random() < 0.6:   # забор
                    xf = side * (xin - 1.2)
                    lit.box(xf - 0.05, y, 0, xf + 0.05, y + w, 1.0, (0.28, 0.22, 0.15, 1))
                if rng.random() < 0.4:
                    self._cone_tree(lit, rng, side * (xin + rng.uniform(-3, 12)), y - 1.0, 4.0)
            y += w + rng.uniform(2, 8)

    # ---- промзона
    def _side_industrial(self, lit, glow, rng, side, y0, fires):
        y = y0 + rng.uniform(0, 5)
        while y < y0 + CHUNK - 8:
            r = rng.random()
            xin = 14.0 + rng.uniform(0, 4)
            x0, x1 = (xin, xin + 20) if side > 0 else (-xin - 20, -xin)
            if r < 0.30:                       # склад с ребристой стеной
                w = rng.uniform(22, 38)
                h = rng.uniform(9, 14)
                lit.box(x0, y, 0, x1, y + w, h, (0.26, 0.25, 0.24, 1))
                xf = x0 if side > 0 else x1
                xr = xf - side * 0.1
                for k in range(int(w / 1.5)):
                    lit.box(min(xf, xr), y + k * 1.5, 0, max(xf, xr), y + k * 1.5 + 0.12, h, (0.17, 0.17, 0.17, 1))
                w2 = w
            elif r < 0.50:                     # цистерны
                w = rng.uniform(16, 24)
                for k in range(int(w / 7)):
                    cx = side * (xin + 5 + rng.uniform(0, 5))
                    lit.cylinder((cx, y + 4 + k * 7, 0), 3.2, 3.2, rng.uniform(7, 11), 14, (0.32, 0.32, 0.34, 1), axis="z")
                w2 = w
            elif r < 0.75:                     # контейнеры стопкой
                w = rng.uniform(14, 22)
                for k in range(int(w / 6)):
                    for lvl in range(rng.randint(1, 3)):
                        c = rng.choice([(0.55, 0.12, 0.08), (0.12, 0.22, 0.45), (0.5, 0.4, 0.1), (0.15, 0.35, 0.2)])
                        cx = side * (xin + 3)
                        lit.box(cx - 1.4, y + k * 6, lvl * 2.7, cx + 1.4, y + k * 6 + 5.8, lvl * 2.7 + 2.6, (c[0], c[1], c[2], 1))
                w2 = w
            else:                              # труба с огнём
                w = rng.uniform(10, 14)
                cx = side * (xin + 6)
                lit.cylinder((cx, y + 4, 0), 1.3, 0.8, 32, 10, (0.2, 0.18, 0.17, 1), axis="z")
                fires.append((cx, y + 4, 32.5))
                lit.box(cx - 5, y + 2, 0, cx + 5, y + 8, 4, (0.22, 0.22, 0.24, 1))
                w2 = w
            if rng.random() < 0.3:
                fires.append((side * (xin - 2), y + w2 / 2, 0.6))
            y += w2 + rng.uniform(2, 8)

    # ---- деревня
    def _side_village(self, lit, glow, rng, side, y0, fires):
        y = y0 + rng.uniform(0, 8)
        while y < y0 + CHUNK - 6:
            r = rng.random()
            xin = 13.5 + rng.uniform(0, 8)
            if r < 0.5:
                w = rng.uniform(7, 11)
                self._gable_house(lit, glow, rng, side, xin, y, w, rng.uniform(6, 9), rng.uniform(3.2, 4.6), fires)
                xf = side * (xin - 1.0)
                lit.box(xf - 0.05, y - 1, 0, xf + 0.05, y + w + 1, 1.1, (0.30, 0.22, 0.14, 1))
            elif r < 0.65:                       # сарай и стог
                w = rng.uniform(10, 14)
                self._gable_house(lit, glow, rng, side, xin, y, w, 10, 5.5, fires)
                lit.cylinder((side * (xin + 12), y + 3, 0), 1.6, 1.4, 2.8, 10, (0.45, 0.38, 0.12, 1), axis="z")
            elif r < 0.78:                       # ветряк
                w = 8
                cx = side * (xin + 3)
                lit.cylinder((cx, y + 3, 0), 2.0, 1.2, 12, 8, (0.28, 0.24, 0.20, 1), axis="z")
                for k in range(4):
                    a = k * math.pi / 2 + 0.4
                    lit.box(cx - 0.1, y + 3 - 0.2 + 3 * math.cos(a) * 0 , 11 + 4 * math.sin(a), cx + 0.1, y + 3.2, 11 + 4 * math.sin(a) + 0.4, (0.15, 0.1, 0.07, 1))
            else:
                w = rng.uniform(8, 12)
                for _ in range(5):
                    self._cone_tree(lit, rng, side * (xin + rng.uniform(0, 14)), y + rng.uniform(0, w), rng.uniform(4, 7))
            y += w + rng.uniform(3, 10)

    # ---- лес
    def _side_forest(self, lit, glow, rng, side, y0, fires):
        for _ in range(16):
            x = side * rng.uniform(10.5, 45)
            y = y0 + rng.uniform(0, CHUNK)
            self._cone_tree(lit, rng, x, y, rng.uniform(6, 13))
        for _ in range(4):                      # брёвна и валуны
            x = side * rng.uniform(9.5, 22)
            y = y0 + rng.uniform(0, CHUNK)
            if rng.random() < 0.5:
                lit.cylinder((x - 2, y, 0.4), 0.4, 0.4, 4.0, 8, (0.15, 0.10, 0.06, 1), axis="x")
            else:
                s = rng.uniform(0.8, 2.2)
                lit.box(x - s, y - s, 0, x + s, y + s, s * 0.9, (0.22, 0.22, 0.22, 1))
        if rng.random() < 0.15:
            fires.append((side * rng.uniform(11, 18), y0 + rng.uniform(0, CHUNK), 0.4))

    # ---- туннель
    def _tunnel(self, lit, glow, rng, y0, fires):
        wall = (0.20, 0.20, 0.21, 1)
        for side in (-1, 1):
            x = side * 10.5
            lit.box(x - 0.5 + 0.5 * side, y0, 0, x + 0.5 + 0.5 * side, y0 + CHUNK, 8.0, wall)
            lit.box(x - 0.5 * (side + 1) + 0.5 * side - 0.0, y0, 0, x, y0 + CHUNK, 0.5, (0.12, 0.12, 0.13, 1))
        lit.quad((-11, y0, 7.0), (11, y0, 7.0), (11, y0 + CHUNK, 7.0), (-11, y0 + CHUNK, 7.0), (0.14, 0.14, 0.15, 1), outward=(0, 0, -1))
        y = y0
        while y < y0 + CHUNK:
            for sx in (-1, 1):
                lit.box(sx * 10.0 - 0.3, y, 0, sx * 10.0 + 0.3, y + 0.8, 7.0, (0.17, 0.17, 0.18, 1))
            if rng.random() < 0.7:        # лампы, часть мёртвая
                if rng.random() < 0.75:
                    glow.box(-0.6, y + 3, 6.9, 0.6, y + 3.3, 6.97, (1.0, 0.85, 0.55, 1))
            y += 12.0
        if rng.random() < 0.35:
            fires.append((rng.choice((-9, 9)), y0 + rng.uniform(5, 80), 0.6))
        if rng.random() < 0.3:             # завал
            for _ in range(5):
                x = rng.choice((-1, 1)) * rng.uniform(8.8, 10)
                s = rng.uniform(0.6, 1.5)
                lit.box(x - s, y0 + rng.uniform(5, 80), 0, x + s, y0 + 50, s, (0.2, 0.19, 0.18, 1))

    # ---- мост
    def _side_bridge(self, lit, glow, rng, side, y0, fires):
        x = side * (ROAD_HALF + 0.9)
        lit.box(x - 0.15, y0, -1.2, x + 0.15, y0 + CHUNK, 0.0, (0.20, 0.20, 0.22, 1))
        y = y0
        while y < y0 + CHUNK:                       # опоры-арки
            lit.box(x - 0.3, y, -9, x + 0.3, y + 0.8, 0, (0.22, 0.22, 0.24, 1))
            lit.box(x - 0.2, y, 0, x + 0.2, y + 0.4, 14, (0.18, 0.18, 0.2, 1))
            if rng.random() < 0.3:
                glow.box(x - 0.8 * side - 0.2, y, 13.6, x, y + 0.4, 13.8, (1, 0.9, 0.6, 1))
            y += 18.0
        lit.box(x - 0.15, y0, 13.6, x + 0.15, y0 + CHUNK, 14.0, (0.2, 0.2, 0.22, 1))
        for _ in range(3):                           # обломки на воде и вдали огни
            xx = side * rng.uniform(25, 60)
            glow.box(xx, y0 + rng.uniform(0, CHUNK), rng.uniform(2, 14), xx + 1.2, y0 + rng.uniform(0, CHUNK) + 1.2, rng.uniform(2.5, 15), (1.0, 0.6, 0.2, 1))
        if rng.random() < 0.25:
            fires.append((x, y0 + rng.uniform(5, 80), 0.5))

    # ---- снег
    def _side_snow(self, lit, glow, rng, side, y0, fires):
        for _ in range(11):
            self._cone_tree(lit, rng, side * rng.uniform(11, 40), y0 + rng.uniform(0, CHUNK), rng.uniform(6, 11), snow=True)
        for _ in range(3):
            x = side * rng.uniform(9.5, 18)
            y = y0 + rng.uniform(0, CHUNK)
            s = rng.uniform(1.0, 3.0)
            lit.box(x - s, y - s, 0, x + s, y + s, s * 0.7, (0.78, 0.82, 0.9, 1))
        # скала
        xr = side * rng.uniform(22, 30)
        h = rng.uniform(10, 26)
        lit.poly([(xr, y0, 0), (xr, y0 + CHUNK, 0), (xr + side * 14, y0 + CHUNK, h), (xr + side * 14, y0, h * 0.6)],
                 (0.45, 0.47, 0.52, 1), outward=(-side, 0, 0.3))
        if rng.random() < 0.15:
            fires.append((side * rng.uniform(11, 15), y0 + rng.uniform(5, 80), 0.4))

    # ---- пустошь
    def _side_wasteland(self, lit, glow, rng, side, y0, fires):
        for _ in range(8):
            x = side * rng.uniform(10, 50)
            y = y0 + rng.uniform(0, CHUNK)
            s = rng.uniform(0.8, 3.5)
            lit.box(x - s, y - s * 0.8, 0, x + s, y + s * 0.8, s * 1.1, (0.30, 0.22, 0.14, 1))
        for _ in range(2):                         # опоры ЛЭП
            x = side * rng.uniform(14, 20)
            y = y0 + rng.uniform(0, CHUNK)
            lit.box(x - 0.2, y - 0.2, 0, x + 0.2, y + 0.2, 16, (0.12, 0.10, 0.09, 1))
            lit.box(x - 3, y - 0.15, 14.5, x + 3, y + 0.15, 14.8, (0.12, 0.10, 0.09, 1))
        if rng.random() < 0.5:
            x = side * rng.uniform(16, 30)
            y = y0 + rng.uniform(0, CHUNK)
            lit.box(x - 4, y - 4, 0, x + 4, y + 4, rng.uniform(3, 7), (0.30, 0.25, 0.20, 1))
            fires.append((x, y, 1.0))

    # ---- военная база
    def _side_base(self, lit, glow, rng, side, y0, fires):
        xf = side * 12.5
        y = y0
        while y < y0 + CHUNK:                       # забор
            lit.box(xf - 0.06, y, 0, xf + 0.06, y + 0.12, 3.0, (0.2, 0.2, 0.22, 1))
            if rng.random() < 0.9:
                lit.quad((xf, y, 0.4), (xf, y + 3.0, 0.4), (xf, y + 3.0, 2.8), (xf, y, 2.8), (0.12, 0.12, 0.13, 1), outward=(-side, 0, 0))
            y += 3.0
        if rng.random() < 0.55:                    # вышка с прожектором
            x = side * rng.uniform(15, 20)
            y = y0 + rng.uniform(5, 80)
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                lit.box(x + dx - 0.12, y + dy - 0.12, 0, x + dx + 0.12, y + dy + 0.12, 9, (0.18, 0.18, 0.2, 1))
            lit.box(x - 1.5, y - 1.5, 9, x + 1.5, y + 1.5, 11, (0.22, 0.24, 0.2, 1))
            glow.box(x - side * 1.6 - 0.3, y - 0.4, 9.5, x - side * 1.5, y + 0.4, 10.5, (1.0, 1.0, 0.85, 1))
        if rng.random() < 0.5:                      # ангар
            x0 = side * 17.0
            lit.box(min(x0, x0 + side * 22), y0 + 10, 0, max(x0, x0 + side * 22), y0 + 40, 8, (0.22, 0.25, 0.2, 1))
        for _ in range(4):                          # мешки с песком, колючка
            x = side * rng.uniform(9.5, 12)
            y = y0 + rng.uniform(0, CHUNK)
            lit.box(x - 0.8, y - 0.4, 0, x + 0.8, y + 0.4, 0.9, (0.45, 0.4, 0.28, 1))

    # ---- затопленный город
    def _side_flooded(self, lit, glow, rng, side, y0, fires):
        y = y0 + rng.uniform(0, 4)
        while y < y0 + CHUNK - 8:
            w = rng.uniform(14, 24)
            xin = 14.0 + rng.uniform(0, 8)
            if rng.random() < 0.8:
                self._building(lit, glow, rng, side, xin, y, w, rng.uniform(14, 22), rng.choice([18, 26, 36, 48, 60]), fires)
            y += w + rng.uniform(2, 10)
        for _ in range(3):                           # затонувшие машины
            x = side * rng.uniform(9.5, 13)
            y = y0 + rng.uniform(0, CHUNK)
            lit.box(x - 0.9, y - 2.0, -0.2, x + 0.9, y + 2.0, 0.55, (0.10, 0.09, 0.08, 1))

    # ---- порт
    def _side_port(self, lit, glow, rng, side, y0, fires):
        if side > 0:                                 # стороны: контейнеры и краны / вода
            y = y0
            while y < y0 + CHUNK - 6:
                for k in range(rng.randint(1, 3)):
                    for lvl in range(rng.randint(1, 4)):
                        c = rng.choice([(0.55, 0.12, 0.08), (0.12, 0.22, 0.45), (0.5, 0.4, 0.1), (0.15, 0.35, 0.2), (0.4, 0.4, 0.42)])
                        cx = 15 + k * 3.0
                        lit.box(cx - 1.4, y, lvl * 2.7, cx + 1.4, y + 6.0, lvl * 2.7 + 2.6, (c[0], c[1], c[2], 1))
                y += 8.0
            if rng.random() < 0.4:                   # кран
                y = y0 + rng.uniform(0, 70)
                for dy in (0, 12):
                    lit.box(26, y + dy, 0, 27, y + dy + 1, 22, (0.5, 0.18, 0.08, 1))
                lit.box(14, y, 22, 32, y + 13, 23.2, (0.5, 0.18, 0.08, 1))
                glow.box(15, y + 6, 23.4, 16, y + 7, 23.9, (1, 0.2, 0.1, 1))
        else:
            y = y0 + rng.uniform(0, 6)
            while y < y0 + CHUNK - 8:
                w = rng.uniform(20, 34)
                lit.box(-34, y, 0, -15, y + w, rng.uniform(8, 12), (0.24, 0.24, 0.26, 1))
                y += w + rng.uniform(3, 9)
            if rng.random() < 0.3:
                fires.append((-13.0, y0 + rng.uniform(5, 80), 0.5))
