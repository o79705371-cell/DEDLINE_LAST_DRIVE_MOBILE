"""Процедурные здания: фасады с окнами, витрины, балконы, крыши, кольцо города."""
import math
import random

import config
from engine.meshutil import MeshGroups
from engine.textures import FACADE_STYLES

TILE_W = 12.0        # ширина тайла фасада, м
TILE_H = 9.6         # высота тайла (3 этажа)
GROUND_H = 4.5       # высота первого этажа (витрина)
PLINTH_H = 1.3       # цоколь на боковых стенах
FLOOR_H = 3.2


class BuildingGenerator:
    def __init__(self, parent, textures, col, seed=11):
        self.parent = parent
        self.textures = textures
        self.col = col
        self.rng = random.Random(seed)
        self.groups = MeshGroups()
        self.footprints = []     # (x0, y0, x1, y1, высота) — для миникарты
        self.parks = []          # (x0, y0, x1, y1) — зарезервировано под парки

    # ------------------------------------------------------------ вспомогательное
    @staticmethod
    def _face_box(g, a, ux, out, s0, s1, depth, z0, z1, color):
        """Бокс, прижатый к стене: a — начало стены, ux — направление вдоль стены."""
        p = (a[0] + ux[0] * s0, a[1] + ux[1] * s0)
        q = (a[0] + ux[0] * s1, a[1] + ux[1] * s1)
        xs = (p[0], q[0], p[0] + out[0] * depth, q[0] + out[0] * depth)
        ys = (p[1], q[1], p[1] + out[1] * depth, q[1] + out[1] * depth)
        g.box(min(xs), min(ys), z0, max(xs), max(ys), z1, color)

    def _pick_style(self, ci):
        r = self.rng
        if ci == 0:
            style = r.choices([0, 1, 4, 3, 5, 2], [3, 3, 2, 1, 1, 1])[0]
        else:
            style = r.choices([3, 2, 0, 5, 1], [3, 3, 2, 2, 1])[0]
        if style == 2:
            floors = r.randint(6, 14)
        elif ci == 0:
            floors = r.randint(3, 7)
        else:
            floors = r.randint(4, 12)
        if r.random() < 0.08:
            style, floors = 2, r.randint(14, 22)
        return style, floors

    # ------------------------------------------------------------ здание
    def add_building(self, chunk, x0, y0, x1, y1, floors, style, fronts=(),
                     balconies=False, collide=True, shop_var=None):
        r = self.rng
        st = FACADE_STYLES[style]
        wall = st["wall"]
        H = GROUND_H + FLOOR_H * floors
        k = r.uniform(0.92, 1.06)
        tint = (k, k * r.uniform(0.97, 1.03), k * r.uniform(0.97, 1.03), 1.0)
        fac = "facade%d" % style
        if shop_var is None:
            shop_var = 3 if r.random() < 0.35 else r.randint(0, 2)
        shop = "shop%d" % shop_var
        gf = self.groups.get(chunk, fac)
        gs = self.groups.get(chunk, shop)
        gp = self.groups.get(chunk, None)
        walls = [("-y", (x0, y0), (x1, y0), (0, -1)), ("+x", (x1, y0), (x1, y1), (1, 0)),
                 ("+y", (x1, y1), (x0, y1), (0, 1)), ("-x", (x0, y1), (x0, y0), (-1, 0))]
        avenue_face = None
        for name, a, b, out in walls:
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            ux = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
            is_front = name in fronts
            zlo = GROUND_H if is_front else PLINTH_H
            o3 = (out[0], out[1], 0.0)
            u1 = length / TILE_W
            v1 = (H - zlo) / TILE_H
            gf.quad((a[0], a[1], zlo), (b[0], b[1], zlo), (b[0], b[1], H), (a[0], a[1], H),
                    tint, outward=o3, uvs=((0, 0), (u1, 0), (u1, v1), (0, v1)))
            if is_front:
                gs.quad((a[0], a[1], 0.0), (b[0], b[1], 0.0), (b[0], b[1], GROUND_H),
                        (a[0], a[1], GROUND_H), tint, outward=o3,
                        uvs=((0, 0), (u1, 0), (u1, 1), (0, 1)))
                if name in ("-x", "+x"):
                    avenue_face = (a, ux, out, length)
            else:
                gp.quad((a[0], a[1], 0.0), (b[0], b[1], 0.0), (b[0], b[1], PLINTH_H),
                        (a[0], a[1], PLINTH_H), (0.36, 0.34, 0.32, 1.0), outward=o3)

        rh = 0.0
        wc = (wall[0] * 0.9, wall[1] * 0.9, wall[2] * 0.9, 1.0)
        gable = floors <= 5 and style in (0, 1, 4) and r.random() < 0.3
        if gable:
            rh = 2.8
            ym, xm = (y0 + y1) / 2, (x0 + x1) / 2
            gr = self.groups.get(chunk, "roof_tile")
            if (x1 - x0) >= (y1 - y0):
                gr.quad((x0, y0, H), (x1, y0, H), (x1, ym, H + rh), (x0, ym, H + rh),
                        (1, 1, 1, 1), outward=(0, -1, 1), uvs=((0, 0), (4, 0), (4, 1.2), (0, 1.2)))
                gr.quad((x0, y1, H), (x1, y1, H), (x1, ym, H + rh), (x0, ym, H + rh),
                        (1, 1, 1, 1), outward=(0, 1, 1), uvs=((0, 0), (4, 0), (4, 1.2), (0, 1.2)))
                gp.poly([(x0, y0, H), (x0, y1, H), (x0, ym, H + rh)], wc, outward=(-1, 0, 0))
                gp.poly([(x1, y0, H), (x1, y1, H), (x1, ym, H + rh)], wc, outward=(1, 0, 0))
            else:
                gr.quad((x0, y0, H), (x0, y1, H), (xm, y1, H + rh), (xm, y0, H + rh),
                        (1, 1, 1, 1), outward=(-1, 0, 1), uvs=((0, 0), (4, 0), (4, 1.2), (0, 1.2)))
                gr.quad((x1, y0, H), (x1, y1, H), (xm, y1, H + rh), (xm, y0, H + rh),
                        (1, 1, 1, 1), outward=(1, 0, 1), uvs=((0, 0), (4, 0), (4, 1.2), (0, 1.2)))
                gp.poly([(x0, y0, H), (x1, y0, H), (xm, y0, H + rh)], wc, outward=(0, -1, 0))
                gp.poly([(x0, y1, H), (x1, y1, H), (xm, y1, H + rh)], wc, outward=(0, 1, 0))
        else:
            gr = self.groups.get(chunk, "roof_gravel")
            gr.quad((x0, y0, H), (x1, y0, H), (x1, y1, H), (x0, y1, H), (1, 1, 1, 1),
                    outward=(0, 0, 1), uvs=((x0 / 4, y0 / 4), (x1 / 4, y0 / 4),
                                            (x1 / 4, y1 / 4), (x0 / 4, y1 / 4)))
            t = 0.3
            gp.box(x0, y0, H, x1, y0 + t, H + 0.6, wc, skip=("-z",))
            gp.box(x0, y1 - t, H, x1, y1, H + 0.6, wc, skip=("-z",))
            gp.box(x0, y0 + t, H, x0 + t, y1 - t, H + 0.6, wc, skip=("-z",))
            gp.box(x1 - t, y0 + t, H, x1, y1 - t, H + 0.6, wc, skip=("-z",))
            if style != 2:
                gp.box(x0 - 0.2, y0 - 0.2, H - 0.45, x1 + 0.2, y1 + 0.2, H - 0.08,
                       (0.74, 0.72, 0.66, 1.0), skip=("+z", "-z"))
            for _ in range(r.randint(1, 3)):
                w, d = r.uniform(1.6, 3.2), r.uniform(1.4, 3.0)
                if x1 - x0 < w + 4 or y1 - y0 < d + 4:
                    continue
                px = r.uniform(x0 + 2, x1 - 2 - w)
                py = r.uniform(y0 + 2, y1 - 2 - d)
                hh = r.choice((0.9, 1.2, 2.4))
                col = r.choice(((0.5, 0.5, 0.52, 1.0), (0.42, 0.43, 0.45, 1.0), wc))
                gp.box(px, py, H + 0.0, px + w, py + d, H + hh, col, skip=("-z",))
            if floors >= 12 or r.random() < 0.15:
                gp.cylinder(((x0 + x1) / 2, (y0 + y1) / 2, H), 0.07, 0.04, 7.0, 6,
                            (0.3, 0.3, 0.32, 1.0), caps=(False, False))
                rh = 7.0

        if balconies and avenue_face and floors >= 3 and style in (0, 1, 3, 5):
            a, ux, out, length = avenue_face
            ncell = int(length // 3)
            rail = (0.20, 0.22, 0.25, 1.0)
            slab = (0.55, 0.54, 0.52, 1.0)
            for f in range(2, min(floors, 6) + 1):
                zf = GROUND_H + FLOOR_H * (f - 1)
                for c in range(1, ncell, 2):
                    s0, s1 = c * 3.0 + 0.45, c * 3.0 + 2.55
                    self._face_box(gp, a, ux, out, s0, s1, 1.2, zf + 0.32, zf + 0.44, slab)
                    self._face_box(gp, a, ux, out, s0, s1, 0.06, zf + 0.44, zf + 1.40, rail)
                    # боковые щёки
                    self._face_box(gp, a, ux, out, s0, s0 + 0.06, 1.2, zf + 0.44, zf + 1.40, rail)
                    self._face_box(gp, a, ux, out, s1 - 0.06, s1, 1.2, zf + 0.44, zf + 1.40, rail)
        self.footprints.append((x0, y0, x1, y1, H + rh))
        if collide and self.col is not None:
            self.col.add_box((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, H + rh)

    # ------------------------------------------------------------ кварталы
    @staticmethod
    def _split(lo, hi, rng, wmin=9, wmax=16, gap=1.5):
        out = []
        y = lo
        while hi - y >= 18:
            rem = hi - y
            w = 3 * rng.randint(wmin, wmax)
            if rem - w < 24:
                w = int(rem // 3) * 3
            out.append((y, y + w))
            y += w + gap
        return out

    def _block(self, j, side, y0, y1):
        r = self.rng
        cols = [(config.BUILD_LINE_X, 67.5), (69.5, 119.5), (121.5, 168.0)]
        for ci, (cx0, cx1) in enumerate(cols):
            xa, xb = (cx0, cx1) if side > 0 else (-cx1, -cx0)
            if ci > 0 and (y1 - y0) > 120 and r.random() < 0.28:
                self.parks.append((min(xa, xb), y0 + 2, max(xa, xb), y1 - 2))
                continue
            lots = self._split(y0 + 2.0, y1 - 2.0, r)
            for li, (ly0, ly1) in enumerate(lots):
                if ci == 0:
                    bx0, bx1 = (xa, xb - r.uniform(0, 3)) if side > 0 else (xa + r.uniform(0, 3), xb)
                else:
                    bx0, bx1 = xa + r.uniform(0, 2), xb - r.uniform(0, 3)
                bx0, bx1 = min(bx0, bx1), max(bx0, bx1)
                style, floors = self._pick_style(ci)
                fronts = set()
                if ci == 0:
                    fronts.add("-x" if side > 0 else "+x")
                if li == 0:
                    fronts.add("-y")
                if li == len(lots) - 1:
                    fronts.add("+y")
                self.add_building(("b", j, side), bx0, ly0, bx1, ly1, floors, style, fronts,
                                  balconies=(ci == 0 and r.random() < 0.5))

    # ------------------------------------------------------------ кольцо и фон
    def _ring(self):
        r = self.rng
        Y, X, D = config.CITY_HALF_LENGTH, config.CITY_HALF_WIDTH, config.RING_DEPTH
        for name, fixed, rng_lo, rng_hi, horiz, front in (
                ("N", (Y, Y + D), -X - D, X + D, True, "-y"),
                ("S", (-Y - D, -Y), -X - D, X + D, True, "+y"),
                ("E", (X, X + D), -Y, Y, False, "-x"),
                ("W", (-X - D, -X), -Y, Y, False, "+x")):
            for (lo, hi) in self._split(rng_lo, rng_hi, r, 10, 15, gap=0.0):
                style, floors = self._pick_style(1)
                floors = max(5, min(floors, 12))
                if horiz:
                    box = (lo, fixed[0], hi, fixed[1])
                else:
                    box = (fixed[0], lo, fixed[1], hi)
                self.add_building(("ring", name), box[0], box[1], box[2], box[3],
                                  floors, style, {front}, balconies=False)

    def _skyline(self, count=60):
        r = self.rng
        Y = config.CITY_HALF_LENGTH
        for _ in range(count):
            if r.random() < 0.6:
                x = r.choice((-1, 1)) * r.uniform(235, 700)
                y = r.uniform(-Y - 300, Y + 300)
            else:
                x = r.uniform(-700, 700)
                y = r.choice((-1, 1)) * r.uniform(880, 1300)
            w, d = 3 * r.randint(8, 16), 3 * r.randint(8, 16)
            style = r.choice((2, 2, 3, 4, 0))
            self.add_building(("sky",), x, y, x + w, y + d, r.randint(8, 28), style,
                              fronts=(), collide=False, shop_var=0)

    # ------------------------------------------------------------ точка входа
    def generate(self):
        for (j, y0, y1) in config.block_ranges():
            for side in (-1, 1):
                self._block(j, side, y0, y1)
        self._ring()
        self._skyline()
        return self.groups.build(self.parent, self.textures, "bld")
