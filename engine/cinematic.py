"""Кинематографические сцены на движке: начало апокалипсиса и поиск новой машины."""
import math
import random

from direct.gui.OnscreenText import OnscreenText
from panda3d.core import (AmbientLight, CardMaker, DirectionalLight, Fog, PerspectiveLens, Spotlight,
                          TextNode, TransparencyAttrib, Vec3, Vec4)

import config
from config import TR
from engine.effects import FX
from engine.enemies import Zombie
from engine.scenery import ChunkBuilder
from systems import progression as P
from vehicles.bodykits import BodyKit
from vehicles.car import Car


def _smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


class Cinematic:
    def __init__(self, base, settings, font, audio):
        self.base, self.settings, self.font, self.audio = base, settings, font, audio
        self.active = False
        self.root = None
        self.rng = random.Random(11)

    # ------------------------------------------------------------ общий каркас
    def _begin(self, biome, fog, on_done, subtitle_style=True):
        self.on_done = on_done
        self.active = True
        self._gen = None
        self.t = 0.0
        self._wait = 0.0
        self.root = self.base.render.attachNewNode("cinematic")
        self.keys = []
        self.actors = []          # функции update(dt)
        self.cars, self.people, self.zombies = [], [], []
        self.kits = []
        self.fx = FX(self.base, self.root, self.rng)
        self.shake = 0.0
        # свет и туман
        amb = AmbientLight("c_amb")
        amb.setColor(Vec4(0.10 + fog[0], 0.12 + fog[1], 0.20 + fog[2], 1))
        self.root.setLight(self.root.attachNewNode(amb))
        moon = DirectionalLight("c_moon")
        moon.setColor(Vec4(0.22, 0.26, 0.40, 1))
        mn = self.root.attachNewNode(moon)
        mn.setHpr(30, -50, 0)
        self.root.setLight(mn)
        f = Fog("c_fog")
        f.setColor(fog[0] * 0.8, fog[1] * 0.8, fog[2] * 0.9)
        f.setExpDensity(0.012)
        self.root.setFog(f)
        self.base.setBackgroundColor(fog[0], fog[1], fog[2] * 1.1)
        self.fx.attach_light(self.root)
        cb = ChunkBuilder(3, 1e9, fog, biome)
        for i in range(0, 4):
            cb.build(self.root, i)
        self.base.camLens.setNearFar(0.3, 500)
        self.base.camLens.setFov(60)
        # оформление: чёрные полосы, затемнение, субтитры
        a2 = self.base.aspect2d
        self.ui = []
        for (b, t) in ((0.78, 2.0), (-2.0, -0.78)):
            cm = CardMaker("bar")
            cm.setFrame(-4, 4, b, t)
            n = a2.attachNewNode(cm.generate())
            n.setColor(0, 0, 0, 1)
            n.setBin("fixed", 60)
            self.ui.append(n)
        cm = CardMaker("fade")
        cm.setFrame(-1, 1, -1, 1)
        self.fade = self.base.render2d.attachNewNode(cm.generate())
        self.fade.setColor(0, 0, 0, 1)
        self.fade.setTransparency(TransparencyAttrib.MAlpha)
        self.fade.setBin("fixed", 70)
        self.fade.setDepthTest(False)
        self.ui.append(self.fade)
        self.fade_to, self.fade_a, self.fade_speed = 0.0, 1.0, 0.8
        self.sub = OnscreenText(text="", parent=a2, pos=(0, -0.86), scale=0.058, fg=(1, 1, 1, 0),
                                shadow=(0, 0, 0, 1), align=TextNode.ACenter, font=self.font, mayChange=True,
                                wordwrap=30)
        self.sub_t, self.sub_dur = 0.0, 0.0
        self.skip_txt = OnscreenText(text=TR("КОСНИТЕСЬ — пропустить", "TAP — skip", None,
                                             "DOTKNIJ — pomiń"),
                                     parent=a2, pos=(1.55, -0.95), scale=0.035, fg=(0.7, 0.72, 0.8, 0.8),
                                     align=TextNode.ARight, font=self.font, mayChange=False)
        self.base.accept("space", self.skip)
        self.base.accept("enter", self.skip)
        self.base.accept("mouse1", self.skip)

    def _say(self, text, dur=4.0):
        self.sub.setText(text)
        self.sub_t, self.sub_dur = 0.0, dur

    def _cam_keys(self, keys):
        """keys: [(t, (x,y,z), (lx,ly,lz))]"""
        self.keys = keys

    def _place_cam(self):
        ks = self.keys
        if not ks:
            return
        t = self.t
        if t <= ks[0][0]:
            pos, look = ks[0][1], ks[0][2]
        elif t >= ks[-1][0]:
            pos, look = ks[-1][1], ks[-1][2]
        else:
            for i in range(len(ks) - 1):
                if ks[i][0] <= t <= ks[i + 1][0]:
                    k = _smooth((t - ks[i][0]) / (ks[i + 1][0] - ks[i][0]))
                    a, b = ks[i], ks[i + 1]
                    pos = tuple(a[1][j] + (b[1][j] - a[1][j]) * k for j in range(3))
                    look = tuple(a[2][j] + (b[2][j] - a[2][j]) * k for j in range(3))
                    break
        sh = self.shake
        if sh > 0.01 and self.settings.get("camera_shake", True):
            pos = (pos[0] + self.rng.uniform(-sh, sh) * 0.15, pos[1] + self.rng.uniform(-sh, sh) * 0.15,
                   pos[2] + self.rng.uniform(-sh, sh) * 0.15)
        self.base.camera.setPos(*pos)
        self.base.camera.lookAt(look[0], look[1], look[2])

    # ------------------------------------------------------------ объекты
    def _car(self, kind, color, kit, x, y, h=0.0):
        c = Car(self.root, kind, color, player=False, name="cin_car")
        c.dyn.reset(x, y, h)
        c.sync()
        self.cars.append(c)
        k = BodyKit(c, kit)
        self.kits.append(k)
        return c

    def _drive(self, car, speed, dt):
        d = car.dyn
        d.y += speed * dt
        d.wheel_front += math.degrees(speed * dt / car.spec.wheel_r)
        d.wheel_rear = d.wheel_front
        car.sync()

    def _person(self, x, y, human=True, kind="walker"):
        z = Zombie(self.root, kind, x, y, self.rng, human=human)
        z.state = "chase"
        (self.people if human else self.zombies).append(z)
        return z

    def _headlights(self, car, power=1.0):
        sp = Spotlight("cin_head")
        lens = PerspectiveLens()
        lens.setFov(64)
        lens.setNearFar(0.6, 70)
        sp.setLens(lens)
        sp.setColor(Vec4(1.2 * power, 1.15 * power, 0.95 * power, 1))
        sp.setExponent(8)
        sp.setAttenuation(Vec3(1, 0.003, 0.0004))
        n = car.chassis.attachNewNode(sp)
        n.setPos(0, 2.0, 0.9)
        n.setP(-5)
        self.root.setLight(n)
        return n

    # ------------------------------------------------------------ цикл
    def update(self, dt):
        if not self.active:
            return
        self.t += dt
        self._wait -= dt
        while self._wait <= 0 and self.active and self._gen is not None:
            try:
                self._wait = next(self._gen)
            except StopIteration:
                self._gen = None
                self._finish()
                return
        for fn in list(self.actors):
            fn(dt)
        for k in self.kits:
            k.update(dt)
        self.fx.update(dt)
        self.shake = max(0.0, self.shake - dt * 1.5)
        self._place_cam()
        # затемнение
        self.fade_a += max(-self.fade_speed * dt, min(self.fade_speed * dt, self.fade_to - self.fade_a))
        self.fade.setColor(0, 0, 0, self.fade_a)
        # субтитры
        if self.sub_dur > 0:
            self.sub_t += dt
            a = min(1.0, self.sub_t / 0.5, max(0.0, (self.sub_dur - self.sub_t) / 0.6))
            self.sub.setFg((1, 1, 1, a))
            if self.sub_t >= self.sub_dur:
                self.sub_dur = 0
                self.sub.setText("")

    def skip(self):
        if self.active:
            self._gen = None
            self._finish()

    def _finish(self):
        cb = self.on_done
        self.stop()
        if cb:
            cb()

    def stop(self):
        if not self.active:
            return
        self.active = False
        self.base.ignore("space")
        self.base.ignore("enter")
        self.base.ignore("mouse1")
        if self.audio:
            self.audio.drive_sound(False)
        for z in self.people + self.zombies:
            z.destroy()
        for k in self.kits:
            k.destroy()
        for c in self.cars:
            c.destroy()
        self.sub.destroy()
        self.skip_txt.destroy()
        for n in self.ui:
            n.removeNode()
        self.fx.destroy()
        self.root.clearLight()
        self.root.clearFog()
        self.root.removeNode()
        self.root = None
        self.base.camera.setPos(0, 0, 0)
        self.base.camera.setHpr(0, 0, 0)

    # ============================================================ начало апокалипсиса
    def play_apocalypse(self, on_done):
        fog = (0.05, 0.06, 0.11)
        self._begin("city", fog, on_done)
        pages = P.intro_pages()
        r = self.rng
        # мирная улица: прохожие и машины
        civ = []
        for i in range(10):
            side = r.choice((-1, 1))
            z = self._person(side * r.uniform(9.8, 11.5), r.uniform(5, 90))
            z.dirn = r.choice((-1, 1))
            civ.append(z)
        for i in range(3):
            z = self._person(r.uniform(-4, 4), r.uniform(25, 60))
            z.dirn = r.choice((-1, 1))
            civ.append(z)
        carA = self._car("sedan", (0.2, 0.3, 0.55), None, -1.9, -70, 0)
        carB = self._car("hatch", (0.7, 0.2, 0.15), None, 5.6, -30, 0)
        carC = self._car("van", (0.8, 0.8, 0.75), None, 1.9, 130, math.pi)         # встречная
        hero = self._car("hatch", (0.55, 0.50, 0.30), None, 1.9, 150, 0)
        self._headlights(carA, 0.8)
        self._headlights(carB, 0.8)
        hero_lights = None
        state = {"panic": False, "zspawn": False, "boom": False, "hero": False, "carA_v": 14.0, "carB_v": 9.0,
                 "hero_v": 0.0, "caught": 0}
        gen_state = state

        def tick(dt):
            tm = self.t
            for z in civ:
                if z.state == "dead":
                    continue
                run = state["panic"]
                if z.state == "bitten":
                    continue
                spd = 5.2 if run else 1.4
                if run:
                    z.move_toward(z.x + (z.x * 0.05), z.y + 12.0, spd, dt)
                else:
                    z.y += z.dirn * 0.0
                    z.move_toward(z.x, z.y + z.dirn * 4.0, spd, dt)
                z.animate(tm, True, run=run)
                z.sync()
            if not carA.dyn.y > 60 and state["carA_v"]:
                self._drive(carA, state["carA_v"], dt)
            if state["boom"] is False:
                self._drive(carB, state["carB_v"], dt)
            if hero is not None:
                self._drive(hero, state["hero_v"], dt) if state["hero_v"] > 0 else None
            self._drive(carC, -8.0, dt) if carC.dyn.y > -20 else None
            # зомби
            for z in self.zombies:
                if z.state == "dead":
                    continue
                tgt = None
                best = 1e9
                for c in civ:
                    if c.state in ("dead", "bitten"):
                        continue
                    dd = math.hypot(c.x - z.x, c.y - z.y)
                    if dd < best:
                        best, tgt = dd, c
                if tgt is not None:
                    z.move_toward(tgt.x, tgt.y, z.spec["speed"] * (1.5 if z.kind == "runner" else 1.1) + 1.0, dt)
                    if best < 1.3 and tgt.state != "bitten":
                        tgt.state = "bitten"
                        tgt.node.setP(80)
                        self.fx.blood((tgt.x, tgt.y, 1.0), (0, 1), 8)
                        state["caught"] += 1
                else:
                    z.move_toward(0, z.y + 5, 2.0, dt)
                z.animate(tm, True)
                z.sync()

        self.actors.append(tick)

        def script():
            self._cam_keys([(0, (-3, -34, 14), (0, 30, 2)), (6, (-5, -12, 6), (-3, 34, 2)),
                            (11, (3, 6, 2.2), (-1, 34, 1.6)), (17, (6, 28, 2.6), (-2, 10, 1.5)),
                            (23, (2, 90, 3.0), (2, 140, 1.5)), (26, (2.0, 128, 2.4), (1.9, 146, 1.0)),
                            (31, (2.6, 150, 2.2), (1.9, 160, 1.0))])
            self.fade_to, self.fade_speed = 0.0, 0.8
            self._say(pages[0], 4.2)
            yield 5.0
            # взрыв машины, сирена
            state["boom"] = True
            carB.dyn.y = 38
            carB.dyn.x = -7.5
            carB.sync()
            self.fx.explosion((-7.5, 38, 1.0), 1.6)
            self.shake = 1.0
            if self.audio:
                self.audio.shot()
            state["panic"] = True
            yield 0.6
            for i in range(9):                         # заражённые вываливаются из переулков
                side = r.choice((-1, 1))
                self._person(side * r.uniform(12.5, 15), r.uniform(10, 50), human=False,
                             kind=r.choice(("walker", "runner", "runner", "crawler")))
            self._say(pages[1], 4.5)
            yield 4.0
            for i in range(8):
                side = r.choice((-1, 1))
                self._person(side * r.uniform(12.5, 15), r.uniform(0, 30), human=False,
                             kind=r.choice(("walker", "runner", "brute")))
            self.fx.explosion((6, 62, 1.0), 1.0)
            self.shake = 0.8
            self._say(pages[2], 4.5)
            yield 4.8
            self._say(pages[3], 4.5)
            yield 5.0
            # к герою: фары включаются
            self._headlights(hero, 1.3)
            state["panic"] = True
            self._say(pages[4], 4.5)
            yield 3.2
            state["hero_v"] = 4.0
            if self.audio:
                self.audio.drive_sound(True, 0.5, False)
            yield 1.5
            state["hero_v"] = 14.0
            self.fade_to, self.fade_speed = 1.0, 0.6
            yield 2.2

        self._gen = script()

    # ============================================================ новая машина
    def play_new_car(self, level_idx, old_idx, new_idx, on_done):
        lv = P.LEVELS[level_idx]
        self._begin(lv["biome"], lv["fog"], on_done)
        r = self.rng
        oc, nc = P.CARS[old_idx], P.CARS[new_idx]
        old = self._car(oc["kind"], oc["color"], oc.get("kit"), -4.5, 30, 0.3)
        new = self._car(nc["kind"], nc["color"], nc.get("kit"), 4.8, 52, -0.15)
        hero = self._person(-2.5, 30)
        hero.dirn = 1
        for i in range(4):                                       # преследователи
            self._person(r.uniform(-8, 8), r.uniform(-18, -8), human=False, kind=r.choice(("walker", "runner", "walker")))
        state = {"stage": 0, "speed": 0.0, "lights": None, "walk": 0.0}

        def tick(dt):
            tm = self.t
            if self.fxrng_smoke():
                self.fx.smoke((old.dyn.x + 0.5, old.dyn.y + 1.8, 1.4), 1.4, dark=True)
                if r.random() < 0.3:
                    self.fx.flame((old.dyn.x + 0.5, old.dyn.y + 1.8, 1.0), 0.8)
            if state["stage"] == 0:                              # идёт к новой машине
                dist = hero.move_toward(new.dyn.x - 1.8, new.dyn.y - 0.5, 2.6, dt)
                hero.animate(tm, True, run=True)
                hero.sync()
                if dist < 0.5:
                    state["stage"] = 1
                    hero.node.hide()
            if state["stage"] >= 1 and state["lights"] is None:
                state["lights"] = self._headlights(new, 1.3)
                if self.audio:
                    self.audio.drive_sound(True, 0.25, False)
                self.shake = 0.4
                self.fx.smoke((new.dyn.x, new.dyn.y - 2.4, 0.5), 1.0, dark=False)
            if state["stage"] == 2:                              # отъезд
                state["speed"] = min(26.0, state["speed"] + 11.0 * dt)
                self._drive(new, state["speed"], dt)
                if self.audio:
                    self.audio.drive_sound(True, min(1.0, 0.3 + state["speed"] / 30.0), False)
                if r.random() < 0.6:
                    self.fx.smoke((new.dyn.x, new.dyn.y - 2.4, 0.5), 0.9, dark=False)
            for z in self.zombies:
                if z.state == "dead":
                    continue
                z.move_toward(old.dyn.x, old.dyn.y, z.spec["speed"] + 0.9, dt)
                z.animate(tm, True)
                z.sync()

        self.fxrng_smoke = lambda: r.random() < 0.5
        self.actors.append(tick)

        def script():
            self._cam_keys([(0, (-12, 6, 5), (-4, 32, 1.2)), (5, (-6, 28, 2.0), (-3, 34, 1.3)),
                            (9, (4.5, 42, 2.0), (4.8, 52, 1.0)), (13, (9, 58, 3.0), (4.8, 54, 1.0)),
                            (17, (2, 40, 3.5), (4.8, 66, 1.0))])
            self.fade_to, self.fade_speed = 0.0, 0.8
            self._say(P.LEVELS[level_idx - 1]["end"]() if level_idx > 0 else "", 4.5)
            yield 4.6
            self._say(TR("Рядом стоит другая машина. Ключи ещё в замке.", "Another car stands nearby. The keys are still in it.",
                         None, "Obok stoi inne auto. Kluczyki są w stacyjce."), 4.0)
            yield 4.2
            while state["stage"] == 0:
                yield 0.2
            self._say(TR("Новая машина: ", "New car: ", None, "Nowy samochód: ") + P.car_name(new_idx), 3.5)
            yield 2.4
            state["stage"] = 2
            self.fade_to, self.fade_speed = 0.0, 0.8
            yield 3.6
            self._say(P.car_desc(new_idx), 3.0)
            yield 2.6
            self.fade_to, self.fade_speed = 1.0, 0.7
            yield 1.6

        self._gen = script()
