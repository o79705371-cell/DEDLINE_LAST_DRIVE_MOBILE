"""Освещение: солнце с тенями, небо, облака, туман."""
import math

from panda3d.core import (AmbientLight, ColorBlendAttrib, DirectionalLight, Fog,
                          NodePath, TransparencyAttrib, Vec3, Vec4)

import config
from engine.meshutil import MeshBuilder
from engine.textures import array_to_texture, make_cloud, make_sunglow

import numpy as np

# sun_hp: (курс, наклон) — свет идёт вдоль +Y узла
PRESETS = {
    "morning": dict(sun_hp=(115, -22), sun=(1.0, 0.78, 0.58), ambient=(0.46, 0.46, 0.56),
                    fill=(0.20, 0.22, 0.30), top=(0.30, 0.48, 0.78), horizon=(0.90, 0.78, 0.66)),
    "day": dict(sun_hp=(35, -52), sun=(1.0, 0.95, 0.82), ambient=(0.50, 0.55, 0.64),
                fill=(0.22, 0.25, 0.32), top=(0.22, 0.45, 0.82), horizon=(0.72, 0.84, 0.95)),
    "sunset": dict(sun_hp=(-70, -12), sun=(1.0, 0.55, 0.28), ambient=(0.42, 0.36, 0.45),
                   fill=(0.20, 0.17, 0.25), top=(0.18, 0.25, 0.55), horizon=(0.98, 0.58, 0.35)),
}


class Lighting:
    def __init__(self, base, root):
        self.base = base
        self.root = root
        self.sun = None
        self.sun_np = None
        self.nodes = []
        self.sky = None
        self.clouds = None
        self.glow = None
        self.preset = PRESETS["day"]
        self._shadow_res = -1
        self._cloud_tex = array_to_texture("cloud", make_cloud(np.random.default_rng(3)),
                                           repeat=False)
        self._glow_tex = array_to_texture("sunglow", make_sunglow(), repeat=False,
                                          mipmap=False)

    # ------------------------------------------------------------ применение
    def apply(self, settings):
        """(Пере)создаёт освещение, небо и туман по настройкам."""
        render = self.base.render
        for n in self.nodes:
            render.clearLight(n)
            n.removeNode()
        self.nodes = []
        if self.sky is not None:
            self.sky.removeNode()
        self.preset = p = PRESETS.get(settings["time_of_day"], PRESETS["day"])
        amb = AmbientLight("ambient")
        amb.setColor(Vec4(p["ambient"][0], p["ambient"][1], p["ambient"][2], 1))
        an = render.attachNewNode(amb)
        render.setLight(an)
        self.nodes.append(an)
        fill = DirectionalLight("fill")
        fill.setColor(Vec4(p["fill"][0], p["fill"][1], p["fill"][2], 1))
        fn = render.attachNewNode(fill)
        fn.setHpr(p["sun_hp"][0] + 180, -25, 0)
        render.setLight(fn)
        self.nodes.append(fn)
        sun = DirectionalLight("sun")
        sun.setColor(Vec4(p["sun"][0], p["sun"][1], p["sun"][2], 1))
        res = config.SHADOW_RES.get(settings["shadows"], 2048)
        if res > 0:
            sun.setShadowCaster(True, res, res)
            lens = sun.getLens()
            lens.setFilmSize(110, 110)
            lens.setNearFar(10, 420)
        self.sun = sun
        self.sun_np = render.attachNewNode(sun)
        self.sun_np.setHpr(p["sun_hp"][0], p["sun_hp"][1], 0)
        render.setLight(self.sun_np)
        self.nodes.append(self.sun_np)
        if res > 0:
            render.setShaderAuto()
        else:
            render.clearShader()
        self._build_sky(settings["draw_distance"])
        self.set_fog(settings["draw_distance"])
        self.base.setBackgroundColor(p["horizon"][0], p["horizon"][1], p["horizon"][2])
        if settings["antialias"]:
            from panda3d.core import AntialiasAttrib
            render.setAntialias(AntialiasAttrib.MAuto)

    def set_fog(self, dist):
        p = self.preset
        fog = Fog("fog")
        fog.setColor(p["horizon"][0], p["horizon"][1], p["horizon"][2])
        fog.setLinearRange(dist * 0.35, dist)
        self.base.render.setFog(fog)
        self._fog = fog

    # ------------------------------------------------------------ небо
    def _build_sky(self, dist):
        p = self.preset
        R = dist * 1.05
        mb = MeshBuilder()
        top, hor = p["top"], p["horizon"]
        rings, seg = 8, 24
        for j in range(-2, rings):
            e0 = math.pi / 2 * (j / rings) if j >= 0 else -0.3 * (-j / 2.0)
            e1 = math.pi / 2 * ((j + 1) / rings) if j + 1 >= 0 else -0.3 * ((-j - 1) / 2.0)

            def col(e):
                t = max(0.0, min(1.0, e / (math.pi / 2))) ** 0.6
                return (hor[0] + (top[0] - hor[0]) * t, hor[1] + (top[1] - hor[1]) * t,
                        hor[2] + (top[2] - hor[2]) * t, 1.0)
            for i in range(seg):
                a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
                pts, cols = [], []
                for (a, e) in ((a0, e0), (a1, e0), (a1, e1), (a0, e1)):
                    pts.append((R * math.cos(e) * math.cos(a), R * math.cos(e) * math.sin(a),
                                R * math.sin(e)))
                    cols.append(col(e))
                base = len(mb.verts)
                for pt, c in zip(pts, cols):
                    mb.verts.append((pt[0], pt[1], pt[2], 0, 0, 1, c[0], c[1], c[2], 1.0, 0, 0))
                mb.tris.append((base, base + 2, base + 1))
                mb.tris.append((base, base + 3, base + 2))
        node = NodePath(mb.to_geomnode("sky"))
        node.setLightOff()
        node.setShaderOff()
        node.setFogOff()
        node.setTwoSided(True)
        node.setDepthWrite(False)
        node.setDepthTest(False)
        node.setBin("background", 0)
        node.reparentTo(self.base.render)
        self.sky = node
        # солнце
        fwd = self.sun_np.getQuat().getForward()
        d = -Vec3(fwd)
        self._sun_dir = d
        from panda3d.core import CardMaker
        cm = CardMaker("sunglow")
        s = R * 0.16
        cm.setFrame(-s, s, -s, s)
        glow = node.attachNewNode(cm.generate())
        glow.setTexture(self._glow_tex)
        glow.setTransparency(TransparencyAttrib.MAlpha)
        glow.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                             ColorBlendAttrib.OOne))
        glow.setPos(d * R * 0.9)
        glow.setBillboardPointEye()
        glow.setColorScale(p["sun"][0], p["sun"][1], p["sun"][2], 1)
        glow.setBin("background", 1)
        self.glow = glow
        # облака
        self.clouds = node.attachNewNode("clouds")
        import random
        rnd = random.Random(4)
        for _ in range(14):
            cm = CardMaker("cloud")
            w = R * rnd.uniform(0.18, 0.34)
            cm.setFrame(-w, w, -w * 0.5, w * 0.5)
            c = self.clouds.attachNewNode(cm.generate())
            c.setTexture(self._cloud_tex)
            c.setTransparency(TransparencyAttrib.MAlpha)
            az = rnd.uniform(0, 2 * math.pi)
            el = rnd.uniform(0.18, 0.7)
            c.setPos(R * 0.85 * math.cos(el) * math.cos(az), R * 0.85 * math.cos(el) * math.sin(az),
                     R * 0.85 * math.sin(el))
            c.setBillboardPointEye()
            c.setBin("background", 2)
            tint = 0.85 if self.preset is PRESETS["day"] else 0.9
            c.setColorScale(tint * (0.8 + 0.4 * p["sun"][0]), tint * (0.8 + 0.4 * p["sun"][1]),
                            tint * (0.8 + 0.4 * p["sun"][2]), 0.9)

    # ------------------------------------------------------------ каждый кадр
    def update(self, focus, cam_pos, dt):
        """focus — точка, вокруг которой строятся тени; cam_pos — позиция камеры."""
        if self.sky is not None:
            self.sky.setPos(cam_pos)
            self.clouds.setH(self.clouds.getH() + dt * 0.4)
        if self.sun_np is not None:
            fwd = self.sun_np.getQuat().getForward()
            fx = round(focus[0] / 2.0) * 2.0
            fy = round(focus[1] / 2.0) * 2.0
            self.sun_np.setPos(fx - fwd.x * 200.0, fy - fwd.y * 200.0, -fwd.z * 200.0)

    def destroy(self):
        for n in self.nodes:
            self.base.render.clearLight(n)
            n.removeNode()
        self.nodes = []
        if self.sky is not None:
            self.sky.removeNode()
            self.sky = None
        self.base.render.clearFog()
