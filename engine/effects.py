"""Эффекты: взрывы с огненным шаром, дым, искры, обломки, кровь. Всё на billboard-частицах."""
import math
import random

import numpy as np
from panda3d.core import (CardMaker, ColorBlendAttrib, NodePath, PointLight, TransparencyAttrib,
                          Vec3, Vec4)

from engine.meshutil import MeshBuilder
from engine.textures import array_to_texture

MAX_PARTICLES = 420


def _glow_texture():
    n = 64
    ys, xs = np.mgrid[0:n, 0:n]
    r = np.hypot((xs - n / 2 + 0.5) / (n / 2), (ys - n / 2 + 0.5) / (n / 2))
    a = np.clip(1.0 - r, 0.0, 1.0) ** 1.6
    img = np.ones((n, n, 4))
    img[..., 3] = a
    return array_to_texture("fx_glow", img, repeat=False, mipmap=False, aniso=1)


class FX:
    def __init__(self, base, root, rng=None):
        self.base = base
        self.root = root.attachNewNode("fx")
        self.rng = rng or random.Random(7)
        self.tex = _glow_texture()
        cm = CardMaker("fx_card")
        cm.setFrame(-0.5, 0.5, -0.5, 0.5)
        self._card = NodePath(cm.generate())
        self._card.setTexture(self.tex)
        self._card.setLightOff()
        self._card.setDepthWrite(False)
        self._card.setTransparency(TransparencyAttrib.MAlpha)
        self._card_add = self._card.copyTo(NodePath("tmp"))
        self._card_add.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add, ColorBlendAttrib.O_incoming_alpha,
                                                       ColorBlendAttrib.O_one))
        mb = MeshBuilder()
        mb.box(-0.5, -0.5, -0.5, 0.5, 0.5, 0.5, (1, 1, 1, 1))
        self._cube = NodePath(mb.to_geomnode("fx_cube"))
        self.parts = []
        self.flash = PointLight("fx_flash")
        self.flash.setColor(Vec4(0, 0, 0, 1))
        self.flash.setAttenuation(Vec3(1, 0.0, 0.0025))
        self.flash_np = self.root.attachNewNode(self.flash)
        self.flash_t = 0.0
        self.flash_k = 0.0

    def attach_light(self, scene_root):
        scene_root.setLight(self.flash_np)

    # ------------------------------------------------------------ базовая частица
    def _spawn(self, kind, pos, vel, life, s0, s1, c0, c1, grav=0.0, drag=0.0, spin=0.0):
        if len(self.parts) >= MAX_PARTICLES:
            old = self.parts.pop(0)
            old["node"].removeNode()
        proto = {"add": self._card_add, "smoke": self._card, "cube": self._cube}[kind]
        n = proto.copyTo(self.root)
        n.setPos(*pos)
        if kind != "cube":
            n.setBillboardPointEye()
        else:
            n.setLightOff()
            n.setHpr(self.rng.uniform(0, 360), self.rng.uniform(0, 360), 0)
        self.parts.append(dict(node=n, kind=kind, pos=list(pos), vel=list(vel), life=life, max=life,
                               s0=s0, s1=s1, c0=c0, c1=c1, grav=grav, drag=drag, spin=spin))

    def update(self, dt):
        rng = self.rng
        for p in self.parts[:]:
            p["life"] -= dt
            if p["life"] <= 0:
                p["node"].removeNode()
                self.parts.remove(p)
                continue
            t = 1.0 - p["life"] / p["max"]
            v = p["vel"]
            v[2] -= p["grav"] * dt
            if p["drag"]:
                k = max(0.0, 1.0 - p["drag"] * dt)
                v[0] *= k
                v[1] *= k
                v[2] *= k
            pos = p["pos"]
            pos[0] += v[0] * dt
            pos[1] += v[1] * dt
            pos[2] += v[2] * dt
            if p["kind"] == "cube" and pos[2] < 0.05:
                pos[2] = 0.05
                v[2] = -v[2] * 0.35
                v[0] *= 0.6
                v[1] *= 0.6
            n = p["node"]
            n.setPos(pos[0], pos[1], pos[2])
            s = p["s0"] + (p["s1"] - p["s0"]) * t
            n.setScale(s)
            c0, c1 = p["c0"], p["c1"]
            n.setColorScale(*(c0[i] + (c1[i] - c0[i]) * t for i in range(4)))
            if p["spin"]:
                n.setR(n, p["spin"] * dt)
        # вспышка света
        if self.flash_t > 0:
            self.flash_t -= dt
            k = max(0.0, self.flash_t / 0.45) * self.flash_k
            self.flash.setColor(Vec4(1.0 * k, 0.55 * k, 0.2 * k, 1))
        else:
            self.flash.setColor(Vec4(0, 0, 0, 1))

    # ------------------------------------------------------------ готовые эффекты
    def explosion(self, pos, size=1.0):
        r = self.rng
        x, y, z = pos
        z = max(0.4, z)
        # яркое ядро
        self._spawn("add", (x, y, z), (0, 0, 1.0), 0.35, 1.5 * size, 7.0 * size, (1, 0.95, 0.7, 1), (1, 0.5, 0.1, 0))
        # огненные шары
        for _ in range(int(14 * size) + 6):
            a, e = r.uniform(0, math.tau), r.uniform(0.1, 1.2)
            sp = r.uniform(3, 11) * size
            self._spawn("add", (x, y, z), (math.cos(a) * sp, math.sin(a) * sp, e * sp * 0.8),
                        r.uniform(0.5, 1.1), 1.2 * size, r.uniform(3.5, 6.0) * size,
                        (1.0, r.uniform(0.55, 0.85), 0.2, 0.9), (0.9, 0.12, 0.02, 0), drag=1.8, grav=-2.0)
        # дым
        for _ in range(int(10 * size) + 4):
            a = r.uniform(0, math.tau)
            sp = r.uniform(1, 4) * size
            self._spawn("smoke", (x, y, z + 0.5), (math.cos(a) * sp, math.sin(a) * sp, r.uniform(2.5, 6.0)),
                        r.uniform(1.8, 3.4), 1.5 * size, r.uniform(5, 9) * size,
                        (0.12, 0.11, 0.10, 0.75), (0.02, 0.02, 0.02, 0), drag=0.7, grav=-0.8)
        # искры
        for _ in range(int(26 * size)):
            a, e = r.uniform(0, math.tau), r.uniform(0.2, 1.4)
            sp = r.uniform(8, 20) * size
            self._spawn("add", (x, y, z), (math.cos(a) * sp, math.sin(a) * sp, e * sp * 0.7),
                        r.uniform(0.4, 1.0), 0.22, 0.05, (1, 0.85, 0.4, 1), (1, 0.3, 0.05, 0), grav=18.0, drag=0.4)
        # обломки
        for _ in range(int(10 * size)):
            a = r.uniform(0, math.tau)
            sp = r.uniform(5, 13) * size
            self._spawn("cube", (x, y, z), (math.cos(a) * sp, math.sin(a) * sp, r.uniform(5, 14)),
                        r.uniform(1.2, 2.4), r.uniform(0.12, 0.35), r.uniform(0.1, 0.3),
                        (0.12, 0.10, 0.09, 1), (0.05, 0.05, 0.05, 1), grav=22.0)
        self.flash_np.setPos(x, y, z + 2)
        self.flash_t = 0.45
        self.flash_k = min(4.0, 2.2 * size)

    def flame(self, pos, scale=1.0):
        """Один «язык» пламени; вызывается периодически для горящих объектов."""
        r = self.rng
        x, y, z = pos
        self._spawn("add", (x + r.uniform(-0.5, 0.5) * scale, y + r.uniform(-0.5, 0.5) * scale, z),
                    (r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), r.uniform(2.0, 3.6)), r.uniform(0.5, 0.9),
                    r.uniform(0.9, 1.4) * scale, 0.2, (1.0, r.uniform(0.45, 0.7), 0.1, 0.85), (0.8, 0.05, 0.0, 0))
        if r.random() < 0.45:
            self._spawn("smoke", (x, y, z + 1.0 * scale), (r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), r.uniform(2, 3.5)),
                        r.uniform(1.4, 2.4), 0.8 * scale, 3.0 * scale, (0.1, 0.1, 0.1, 0.55), (0.02, 0.02, 0.02, 0))

    def smoke(self, pos, scale=1.0, dark=True):
        r = self.rng
        c = 0.10 if dark else 0.45
        self._spawn("smoke", pos, (r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), r.uniform(1.5, 3.0)),
                    r.uniform(1.4, 2.4), 0.7 * scale, 3.0 * scale, (c, c, c, 0.6), (c * 0.3, c * 0.3, c * 0.3, 0))

    def sparks(self, pos, n=8, power=1.0):
        r = self.rng
        for _ in range(n):
            a, e = r.uniform(0, math.tau), r.uniform(0.2, 1.2)
            sp = r.uniform(4, 11) * power
            self._spawn("add", pos, (math.cos(a) * sp, math.sin(a) * sp, e * sp), r.uniform(0.25, 0.6), 0.18, 0.04,
                        (1, 0.9, 0.5, 1), (1, 0.4, 0.1, 0), grav=16.0)

    def blood(self, pos, direction=(0, 1), n=10):
        r = self.rng
        dx, dy = direction
        for _ in range(n):
            sp = r.uniform(3, 9)
            self._spawn("cube", pos, (dx * sp + r.uniform(-3, 3), dy * sp + r.uniform(-3, 3), r.uniform(2, 7)),
                        r.uniform(0.5, 1.0), r.uniform(0.07, 0.16), 0.05,
                        (0.45, 0.02, 0.02, 1), (0.25, 0.01, 0.01, 1), grav=18.0)

    def acid(self, pos, n=8):
        r = self.rng
        for _ in range(n):
            a = r.uniform(0, math.tau)
            self._spawn("add", pos, (math.cos(a) * 3, math.sin(a) * 3, r.uniform(1, 4)), 0.5, 0.35, 0.1,
                        (0.4, 1.0, 0.2, 0.9), (0.2, 0.7, 0.1, 0), grav=8.0)

    def destroy(self):
        for p in self.parts:
            p["node"].removeNode()
        self.parts = []
        self.root.removeNode()
