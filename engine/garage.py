"""3D-гараж: комната, подъёмник, свет и машина с видимыми улучшениями."""
import math
import random

from panda3d.core import (AmbientLight, Fog, PerspectiveLens, Point3, PointLight, Spotlight, Vec3, Vec4)

from engine.meshutil import MeshBuilder
from vehicles.bodykits import BodyKit
from vehicles.car import Car
from vehicles.visuals import Visuals

Z_UP = (0, 0, 1)


def _room():
    rng = random.Random(4)
    lit, glow = MeshBuilder(), MeshBuilder()
    H = 8.0
    # пол: бетонная «шахматка»
    for i in range(-8, 8):
        for j in range(-8, 8):
            k = 0.85 + 0.25 * rng.random() + (0.06 if (i + j) % 2 else 0.0)
            c = (0.13 * k, 0.13 * k, 0.14 * k, 1.0)
            lit.quad((i * 2, j * 2, 0), ((i + 1) * 2, j * 2, 0), ((i + 1) * 2, (j + 1) * 2, 0), (i * 2, (j + 1) * 2, 0),
                     c, outward=Z_UP)
    wall = (0.20, 0.20, 0.22, 1)
    lit.quad((-16, 14, 0), (16, 14, 0), (16, 14, H), (-16, 14, H), wall, outward=(0, -1, 0))     # задняя
    lit.quad((-16, -14, 0), (-16, 14, 0), (-16, 14, H), (-16, -14, H), wall, outward=(1, 0, 0))   # левая
    lit.quad((16, 14, 0), (16, -14, 0), (16, -14, H), (16, 14, H), wall, outward=(-1, 0, 0))      # правая
    lit.quad((16, -14, 0), (-16, -14, 0), (-16, -14, H), (16, -14, H), wall, outward=(0, 1, 0))   # передняя
    lit.quad((-16, -14, H), (16, -14, H), (16, 14, H), (-16, 14, H), (0.08, 0.08, 0.09, 1), outward=(0, 0, -1))
    # балки потолка
    for x in range(-12, 13, 6):
        lit.box(x - 0.25, -14, H - 0.6, x + 0.25, 14, H, (0.10, 0.10, 0.11, 1))
    # ворота на задней стене — полосы
    for i in range(14):
        z = 0.2 + i * 0.5
        lit.box(-7, 13.9, z, 7, 14.0, z + 0.4, (0.28 + 0.01 * (i % 2), 0.27, 0.25, 1))
    glow.box(-7.2, 13.85, 7.0, 7.2, 13.88, 7.1, (0.9, 0.6, 0.1, 1))
    # стеллажи слева и справа
    for side in (-1, 1):
        x = side * 14.6
        for lvl in range(4):
            lit.box(x - 0.6, -10, 0.4 + lvl * 1.6, x + 0.6, 10, 0.5 + lvl * 1.6, (0.30, 0.17, 0.08, 1))
        for px in (-10, -3, 3, 10):
            lit.box(x - 0.6, px - 0.1, 0, x + 0.6, px + 0.1, 6.8, (0.18, 0.18, 0.2, 1))
        for lvl in range(4):
            y = -9.0
            while y < 9:
                w = rng.uniform(0.8, 2.0)
                h = rng.uniform(0.4, 1.1)
                col = rng.choice([(0.35, 0.25, 0.12), (0.15, 0.3, 0.15), (0.4, 0.4, 0.42), (0.55, 0.12, 0.08)])
                lit.box(x - 0.45, y, 0.5 + lvl * 1.6, x + 0.45, y + w, 0.5 + lvl * 1.6 + h, (col[0], col[1], col[2], 1))
                y += w + rng.uniform(0.2, 0.8)
    # бочки и покрышки
    for (x, y) in ((-9, 11), (-7.5, 11.5), (9, 11), (10.5, 10.5), (-11, -9)):
        lit.cylinder((x, y, 0), 0.5, 0.5, 1.1, 12, (0.55, 0.17, 0.06, 1), axis="z")
    for i in range(6):
        lit.cylinder((8, -10, i * 0.28), 0.55, 0.55, 0.26, 14, (0.04, 0.04, 0.045, 1), axis="z")
    for i in range(5):
        lit.cylinder((-8, -11, i * 0.28), 0.55, 0.55, 0.26, 14, (0.04, 0.04, 0.045, 1), axis="z")
    # верстак
    lit.box(-9, 6, 0, -5, 7.5, 1.0, (0.25, 0.2, 0.12, 1))
    lit.box(-8.9, 6.05, 1.0, -5.1, 7.45, 1.08, (0.35, 0.33, 0.30, 1))
    # подъёмник-платформа под машиной
    lit.cylinder((0, 0, 0), 3.4, 3.4, 0.16, 28, (0.16, 0.16, 0.18, 1), axis="z")
    for a in range(0, 360, 30):
        r = math.radians(a)
        glow.box(3.2 * math.cos(r) - 0.12, 3.2 * math.sin(r) - 0.12, 0.17,
                 3.2 * math.cos(r) + 0.12, 3.2 * math.sin(r) + 0.12, 0.19, (1.0, 0.7, 0.1, 1))
    # лампы
    for (x, y) in ((-5, -4), (5, -4), (-5, 6), (5, 6), (0, 0)):
        lit.box(x - 0.03, y - 0.03, H - 2.2, x + 0.03, y + 0.03, H - 0.6, (0.1, 0.1, 0.1, 1))
        glow.box(x - 0.8, y - 0.2, H - 2.3, x + 0.8, y + 0.2, H - 2.2, (1.0, 0.95, 0.8, 1))
    return lit, glow


class GarageScene:
    def __init__(self, base):
        self.base = base
        self.root = base.render.attachNewNode("garage")
        lit, glow = _room()
        self.root.attachNewNode(lit.to_geomnode("room"))
        g = self.root.attachNewNode(glow.to_geomnode("room_glow"))
        g.setLightOff()
        amb = AmbientLight("g_amb")
        amb.setColor(Vec4(0.30, 0.31, 0.38, 1))
        self.root.setLight(self.root.attachNewNode(amb))
        self.lights = []
        for pos, col in (((6, -6, 6.5), (1.3, 1.1, 0.85)), ((-7, 5, 5), (0.35, 0.55, 1.1)),
                         ((0, 8, 5), (0.9, 0.5, 0.25))):
            pl = PointLight("g_pl")
            pl.setColor(Vec4(col[0], col[1], col[2], 1))
            pl.setAttenuation(Vec3(1, 0.0, 0.012))
            pn = self.root.attachNewNode(pl)
            pn.setPos(*pos)
            self.root.setLight(pn)
            self.lights.append(pn)
        sp = Spotlight("g_spot")
        lens = PerspectiveLens()
        lens.setFov(55)
        sp.setLens(lens)
        sp.setColor(Vec4(1.6, 1.55, 1.4, 1))
        sp.setExponent(6)
        spn = self.root.attachNewNode(sp)
        spn.setPos(0, 0, 7.5)
        spn.setP(-90)
        self.root.setLight(spn)
        self.car = None
        self.kit = None
        self.vis = None
        self.car_idx = -1
        self.angle = 215.0
        self.dist = 8.2
        self.height = 2.6
        self.pulse = 0.0
        self.t = 0.0
        self.root.hide()

    def show(self, car_idx, color, kind, lv, kit=None):
        if car_idx != self.car_idx:
            if self.kit is not None:
                self.kit.destroy()
            if self.car is not None:
                self.car.destroy()
            self.car = Car(self.root, kind, color, player=False, name="garage_car")
            self.car.dyn.reset(0, 0, 0)
            self.car.sync()
            self.car.root.setPos(0, 0, 0.16)
            self.kit = BodyKit(self.car, kit)
            self.vis = Visuals(self.car)
            self.car_idx = car_idx
        self.vis.rebuild(lv)
        self.root.show()
        self.base.setBackgroundColor(0.02, 0.02, 0.03)
        self.base.camLens.setNearFar(0.3, 120)
        self.base.camLens.setFov(48)
        self._cam()

    def refresh(self, lv):
        self.vis.rebuild(lv)
        self.pulse = 1.0

    def zoom(self, d):
        self.dist = max(5.0, min(13.0, self.dist + d))

    def nudge(self, deg):
        self.angle += deg

    def _cam(self):
        a = math.radians(self.angle)
        cam = self.base.camera
        cam.setPos(self.dist * math.sin(a), self.dist * math.cos(a), self.height)
        cam.lookAt(Point3(0, 0, 0.95))

    def update(self, dt):
        self.t += dt
        self.angle += 11.0 * dt
        if self.pulse > 0:
            self.pulse = max(0.0, self.pulse - dt * 2.5)
            k = 1.0 + 0.035 * math.sin(self.pulse * math.pi)
            self.car.root.setScale(k)
        else:
            self.car.root.setScale(1.0)
        self.vis.update(dt, False, 12.0 * math.sin(self.t * 0.8), False)
        if self.kit is not None:
            self.kit.update(dt)
        self._cam()

    def hide(self):
        self.root.hide()

    def destroy(self):
        if self.kit is not None:
            self.kit.destroy()
        if self.car is not None:
            self.car.destroy()
        self.root.clearLight()
        self.root.removeNode()
