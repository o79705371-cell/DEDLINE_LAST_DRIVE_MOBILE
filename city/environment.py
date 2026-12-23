"""Окружение: земля, деревья, парки, фонари, светофоры, скамейки."""
import math
import random

import config
from engine.meshutil import MeshGroups

POLE = (0.33, 0.35, 0.38, 1.0)
DARK = (0.06, 0.06, 0.07, 1.0)
GLOW = (1.0, 0.94, 0.70, 1.0)
BARK = (0.30, 0.20, 0.12, 1.0)
H0 = config.CURB_H


class Environment:
    def __init__(self, parent, textures, col, roads, buildings, seed=5):
        self.parent = parent
        self.textures = textures
        self.col = col
        self.roads = roads
        self.buildings = buildings
        self.rng = random.Random(seed)
        self.g = MeshGroups()
        self.lamps = []          # (x, y) — чтобы не сажать деревья вплотную
        self.trees = 0

    @staticmethod
    def _ch(y):
        return ("env", int(y // 250.0))

    # ------------------------------------------------------------ деревья
    def tree(self, x, y, s=1.0, conifer=False, z=H0):
        r = self.rng
        ch = self._ch(y)
        gp = self.g.get(ch, None)
        gf = self.g.get(ch, "foliage")
        k = r.uniform(0.8, 1.15)
        col = (k * 0.95, k, k * 0.9, 1.0)
        if conifer:
            gp.cylinder((x, y, z), 0.16 * s, 0.12 * s, 1.8 * s, 6, BARK, caps=(False, False))
            for i, (rad, hh) in enumerate(((1.9, 2.8), (1.45, 2.5), (1.0, 2.2))):
                gf.cylinder((x, y, z + (1.2 + i * 1.7) * s), rad * s, 0.04 * s, hh * s, 8,
                            (col[0] * 0.6, col[1] * 0.75, col[2] * 0.6, 1.0), caps=(True, False),
                            uv_scale=2.0)
            top = 7.2 * s
        else:
            gp.cylinder((x, y, z), 0.20 * s, 0.14 * s, 3.2 * s, 7, BARK, caps=(False, False))
            zc = z + 4.0 * s
            gf.sphere((x, y, zc), (2.1 * s, 2.1 * s, 1.8 * s), 7, 4, col, 0.08, r)
            gf.sphere((x + 1.1 * s, y + 0.4 * s, zc - 0.5 * s), (1.4 * s, 1.4 * s, 1.2 * s), 6, 3,
                      col, 0.08, r)
            gf.sphere((x - 0.9 * s, y - 0.7 * s, zc + 0.3 * s), (1.3 * s, 1.3 * s, 1.2 * s), 6, 3,
                      col, 0.08, r)
            top = 6.2 * s
        self.col.add_circle(x, y, 0.38 * s, top, "tree")
        self.trees += 1

    # ------------------------------------------------------------ фонари
    def lamp(self, x, y, arms):
        ch = self._ch(y)
        gp = self.g.get(ch, None)
        gu = self.g.get(ch, "unlit")
        gp.cylinder((x, y, H0), 0.10, 0.07, 8.0, 8, POLE, caps=(False, True))
        for dx, dy in arms:
            ex, ey = x + dx, y + dy
            gp.box(min(x, ex) - 0.06, min(y, ey) - 0.06, 7.98, max(x, ex) + 0.06,
                   max(y, ey) + 0.06, 8.12, POLE)
            hx, hy = (0.42, 0.17) if dx else (0.17, 0.42)
            gp.box(ex - hx, ey - hy, 7.86, ex + hx, ey + hy, 8.02, DARK)
            gu.box(ex - hx * 0.8, ey - hy * 0.8, 7.83, ex + hx * 0.8, ey + hy * 0.8, 7.86, GLOW)
        self.col.add_circle(x, y, 0.24, 9.0, "pole")
        self.lamps.append((x, y))

    def _near_lamp(self, x, y, d=3.0):
        for lx, ly in self.lamps:
            if abs(lx - x) < d and abs(ly - y) < d:
                return True
        return False

    # ------------------------------------------------------------ светофор
    def traffic_light(self, x, y, face):
        """face = +1 — сигналы смотрят в +Y, -1 — в -Y."""
        ch = self._ch(y)
        gp = self.g.get(ch, None)
        gu = self.g.get(ch, "unlit")
        gp.cylinder((x, y, H0), 0.08, 0.08, 4.6, 8, POLE, caps=(False, True))
        gp.box(x - 0.2, y - 0.2, 3.4, x + 0.2, y + 0.2, 4.6, DARK)
        yf = y + face * 0.21
        for i, c in enumerate(((0.9, 0.12, 0.10, 1.0), (0.95, 0.75, 0.10, 1.0), (0.15, 0.85, 0.25, 1.0))):
            z = 4.35 - i * 0.38
            gu.box(x - 0.09, min(y + face * 0.2, yf + face * 0.02) - 0.01, z - 0.09,
                   x + 0.09, max(y + face * 0.2, yf + face * 0.02) + 0.01, z + 0.09,
                   c if i == 2 else (c[0] * 0.25, c[1] * 0.25, c[2] * 0.25, 1.0))
        self.col.add_circle(x, y, 0.15, 5.0, "pole")

    # ------------------------------------------------------------ скамейки
    def bench(self, x, y, along_y=True):
        gp = self.g.get(self._ch(y), None)
        wood, metal = (0.45, 0.30, 0.16, 1.0), (0.12, 0.12, 0.13, 1.0)
        z = H0 + 0.05
        if along_y:
            gp.box(x - 0.25, y - 0.9, z + 0.40, x + 0.25, y + 0.9, z + 0.46, wood)
            gp.box(x - 0.30, y - 0.9, z + 0.46, x - 0.24, y + 0.9, z + 0.90, wood)
            for yy in (-0.8, 0.8):
                gp.box(x - 0.24, y + yy - 0.04, z, x + 0.24, y + yy + 0.04, z + 0.40, metal)
        else:
            gp.box(x - 0.9, y - 0.25, z + 0.40, x + 0.9, y + 0.25, z + 0.46, wood)
            gp.box(x - 0.9, y - 0.30, z + 0.46, x + 0.9, y - 0.24, z + 0.90, wood)
            for xx in (-0.8, 0.8):
                gp.box(x + xx - 0.04, y - 0.24, z, x + xx + 0.04, y + 0.24, z + 0.40, metal)

    # ------------------------------------------------------------ парки
    def park(self, x0, y0, x1, y1):
        r = self.rng
        ch = self._ch((y0 + y1) / 2)
        self.g.get(ch, "grass").quad(
            (x0, y0, H0 + 0.02), (x1, y0, H0 + 0.02), (x1, y1, H0 + 0.02), (x0, y1, H0 + 0.02),
            (1, 1, 1, 1), outward=(0, 0, 1),
            uvs=((x0 / 4, y0 / 4), (x1 / 4, y0 / 4), (x1 / 4, y1 / 4), (x0 / 4, y1 / 4)))
        xc = (x0 + x1) / 2
        self.g.get(ch, "sidewalk").quad(
            (xc - 1.6, y0, H0 + 0.04), (xc + 1.6, y0, H0 + 0.04), (xc + 1.6, y1, H0 + 0.04),
            (xc - 1.6, y1, H0 + 0.04), (1, 1, 1, 1), outward=(0, 0, 1),
            uvs=((0, y0 / 2), (1.6, y0 / 2), (1.6, y1 / 2), (0, y1 / 2)))
        n = int((x1 - x0) * (y1 - y0) / 420.0)
        for _ in range(n):
            x, y = r.uniform(x0 + 3, x1 - 3), r.uniform(y0 + 3, y1 - 3)
            if abs(x - xc) < 4.0:
                continue
            self.tree(x, y, r.uniform(0.8, 1.25), conifer=r.random() < 0.3, z=H0 + 0.02)
        yy = y0 + 20
        while yy < y1 - 15:
            self.bench(xc - 2.4, yy, True)
            self.bench(xc + 2.4, yy + 10, True)
            self.lamp(xc, yy + 5, [(-1.8, 0), (1.8, 0)])
            yy += 40
        self.roads.map_rects.append((x0, y0, x1, y1, (0.25, 0.50, 0.25)))

    # ------------------------------------------------------------ сборка
    def build(self):
        r = self.rng
        A = config.AVENUE_HALF_W
        Y, X = config.CITY_HALF_LENGTH, config.CITY_HALF_WIDTH
        # земля за пределами города
        self.g.get("ground", "grass").quad(
            (-1800, -1800, -0.04), (1800, -1800, -0.04), (1800, 1800, -0.04), (-1800, 1800, -0.04),
            (1, 1, 1, 1), outward=(0, 0, 1),
            uvs=((-300, -300), (300, -300), (300, 300), (-300, 300)))
        # фонари: газон-разделитель
        for (y0, y1) in self.roads.median_segments:
            y = y0 + 20.0
            while y < y1 - 15.0:
                self.lamp(0.0, y, [(-2.4, 0), (2.4, 0)])
                y += 40.0
            self.g.get(self._ch((y0 + y1) / 2), "foliage").box(
                -0.55, y0 + 1.0, H0, 0.55, y1 - 1.0, 0.95, (0.9, 1.0, 0.9, 1.0), uv_scale=0.5)
        # фонари и деревья вдоль проспекта
        for (j, y0, y1) in self.roads.blocks:
            for sx in (-1, 1):
                y = y0 + 20.0 + (20.0 if sx > 0 else 0.0)
                while y < y1 - 12.0:
                    self.lamp(sx * (A + 0.9), y, [(-sx * 2.2, 0)])
                    y += 40.0
        for (j, y0, y1) in self.roads.blocks:
            for sx in (-1, 1):
                y = y0 + 12.0
                while y < y1 - 8.0:
                    if not self._near_lamp(sx * (A + 2.4), y, 3.5):
                        self.tree(sx * (A + 2.4), y, r.uniform(0.85, 1.15))
                    y += 16.0
        # вдоль поперечных улиц
        for sy in config.STREET_Y:
            for sgn in (-1, 1):
                for sx in (-1, 1):
                    x = 30.0
                    while x < X - 8.0:
                        self.lamp(sx * x, sy + sgn * (config.STREET_HALF_W + 0.9),
                                  [(0, -sgn * 2.0)])
                        x += 40.0
                    x = 24.0
                    while x < X - 8.0:
                        py = sy + sgn * (config.STREET_HALF_W + 2.3)
                        if not self._near_lamp(sx * x, py, 3.0):
                            self.tree(sx * x, py, r.uniform(0.8, 1.1))
                        x += 16.0
        # деревья в разделителе
        for (y0, y1) in self.roads.median_segments:
            y = y0 + 32.0
            while y < y1 - 15.0:
                if not self._near_lamp(0.0, y, 5.0):
                    self.tree(0.0, y, 0.55)
                y += 24.0
        # светофоры
        for sy in config.STREET_Y:
            for sx in (-1, 1):
                self.traffic_light(sx * (A + 1.0), sy + config.STREET_HALF_W + 0.8, 1)
                self.traffic_light(sx * (A + 1.0), sy - config.STREET_HALF_W - 0.8, -1)
        # парки
        for p in self.buildings.parks:
            self.park(*p)
        # скамейки на тротуарах проспекта
        for (j, y0, y1) in self.roads.blocks:
            for sx in (-1, 1):
                y = y0 + 40.0 + r.uniform(0, 10)
                while y < y1 - 30.0:
                    self.bench(sx * (A + 3.6), y, True)
                    y += 70.0
        return self.g.build(self.parent, self.textures, "env")
