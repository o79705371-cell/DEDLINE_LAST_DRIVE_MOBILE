"""Игровой HUD: спидометр, тахометр, передача, миникарта, повреждения, подсказки."""
import math

import numpy as np
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import (Camera, CardMaker, NodePath, OrthographicLens, TextNode,
                          TransparencyAttrib, Vec4)

import config
from config import T
from engine.meshutil import MeshBuilder
from engine.textures import array_to_texture

START_ANGLE, SWEEP = -135.0, 270.0
MAP_FILM = 260.0       # сколько метров умещается в миникарте
MAP_HALF = 0.29        # половина стороны карточки миникарты (aspect2d)


def make_dial(size, vmax, major, minor, red_from=None):
    """Рисует циферблат (фон, кольцо, риски, красная зона) в RGBA-массив."""
    ys, xs = np.mgrid[0:size, 0:size]
    c = (size - 1) / 2.0
    x = (xs - c) / (size / 2.0)
    y = (c - ys) / (size / 2.0)
    r = np.hypot(x, y)
    ang = np.degrees(np.arctan2(x, y))
    img = np.zeros((size, size, 4))
    bg = np.clip(0.035 + 0.11 * r ** 2, 0, 1)
    img[..., 0] = bg
    img[..., 1] = bg * 1.05
    img[..., 2] = bg * 1.25
    img[..., 3] = np.clip((0.99 - r) / 0.012, 0, 1) * 0.92
    ring = (r > 0.935) & (r < 0.985)
    metal = 0.42 + 0.36 * np.cos(np.radians(ang + 30.0))
    img[..., :3] = np.where(ring[..., None], metal[..., None] * np.array([1.0, 1.0, 1.05]),
                            img[..., :3])
    red_a = None
    if red_from is not None:
        red_a = START_ANGLE + SWEEP * red_from / vmax
        zone = (r > 0.80) & (r < 0.885) & (ang >= red_a) & (ang <= START_ANGLE + SWEEP)
        img[..., :3] = np.where(zone[..., None], np.array([0.75, 0.08, 0.08]), img[..., :3])
    v = 0.0
    while v <= vmax + 1e-6:
        a_deg = START_ANGLE + SWEEP * v / vmax
        a = math.radians(a_deg)
        is_major = abs(v / major - round(v / major)) < 1e-6
        along = x * math.sin(a) + y * math.cos(a)
        perp = x * math.cos(a) - y * math.sin(a)
        half = 0.014 if is_major else 0.006
        r0 = 0.78 if is_major else 0.86
        mask = (np.abs(perp) < half) & (along > r0) & (along < 0.93)
        col = np.array([0.95, 0.95, 0.95]) if is_major else np.array([0.62, 0.64, 0.68])
        if red_a is not None and a_deg >= red_a:
            col = np.array([1.0, 0.25, 0.2])
        img[..., :3] = np.where(mask[..., None], col, img[..., :3])
        v += minor
    cap = r < 0.07
    img[..., :3] = np.where(cap[..., None], np.array([0.5, 0.5, 0.55]), img[..., :3])
    return img


def _card(parent, l, r, b, t, color, order=None):
    """order — явный порядок отрисовки (у полупрозрачных карточек в 2D он иначе не определён)."""
    cm = CardMaker("card")
    cm.setFrame(l, r, b, t)
    np_ = parent.attachNewNode(cm.generate())
    np_.setColor(*color)
    np_.setTransparency(TransparencyAttrib.MAlpha)
    if order is not None:
        np_.setBin("fixed", order)
        np_.setDepthTest(False)
        np_.setDepthWrite(False)
    return np_


class Gauge:
    def __init__(self, parent, pos, radius, tex, vmax, major, font, label_r=0.66, label_scale=0.045,
                 div=1.0):
        self.vmax = vmax
        self.node = parent.attachNewNode("gauge")
        self.node.setPos(pos[0], 0, pos[1])
        cm = CardMaker("dial")
        cm.setFrame(-radius, radius, -radius, radius)
        face = self.node.attachNewNode(cm.generate())
        face.setTexture(tex)
        face.setTransparency(TransparencyAttrib.MAlpha)
        self.labels = []
        v = 0.0
        while v <= vmax + 1e-6:
            a = math.radians(START_ANGLE + SWEEP * v / vmax)
            lab = OnscreenText(text=str(int(round(v / div))), parent=self.node,
                               pos=(math.sin(a) * radius * label_r, math.cos(a) * radius * label_r
                                    - label_scale * 0.3),
                               scale=label_scale, fg=(0.92, 0.92, 0.92, 1), align=TextNode.ACenter,
                               font=font, mayChange=False)
            self.labels.append(lab)
            v += major
        self.pivot = self.node.attachNewNode("pivot")
        self.pivot.setPos(0, 0.01, 0)
        _card(self.pivot, -0.011 * radius / 0.4, 0.011 * radius / 0.4, -0.08 * radius / 0.4,
              0.80 * radius, (0.95, 0.20, 0.10, 1))
        self.value = 0.0

    def set(self, v, dt, speed=14.0):
        v = max(0.0, min(self.vmax * 1.03, v))
        self.value += (v - self.value) * min(1.0, dt * speed)
        self.pivot.setR(START_ANGLE + SWEEP * self.value / self.vmax)


class Minimap:
    """Вид сверху, рендерится второй камерой в текстуру; карта повёрнута по курсу."""

    def __init__(self, base, parent, world):
        self.base = base
        self.root = NodePath("minimap_scene")
        mb = MeshBuilder()
        z = 0.0
        for (x0, y0, x1, y1, col) in world.roads.map_rects:
            z += 0.001
            mb.quad((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z),
                    (col[0], col[1], col[2], 1.0), outward=(0, 0, 1))
        for (x0, y0, x1, y1, h) in world.buildings.footprints:
            if abs(x0) > 210 or abs(y0) > 840:
                continue
            k = 0.30 + min(0.25, h / 160.0)
            mb.quad((x0, y0, 1.0), (x1, y0, 1.0), (x1, y1, 1.0), (x0, y1, 1.0),
                    (k, k * 1.02, k * 1.12, 1.0), outward=(0, 0, 1))
        self.root.attachNewNode(mb.to_geomnode("map_geo"))
        self.root.setLightOff()
        self.root.setShaderOff()
        self.root.setFogOff()
        self.buf = base.win.makeTextureBuffer("minimap", 512, 512)
        self.buf.setClearColor(Vec4(0.08, 0.10, 0.08, 1))
        self.buf.setSort(-20)
        lens = OrthographicLens()
        lens.setFilmSize(MAP_FILM, MAP_FILM)
        lens.setNearFar(10, 1000)
        cam = Camera("minimap_cam")
        cam.setLens(lens)
        cam.setScene(self.root)
        self.cam = self.root.attachNewNode(cam)
        self.cam.setPos(0, 0, 500)
        self.cam.setHpr(0, -90, 0)
        dr = self.buf.makeDisplayRegion()
        dr.setCamera(self.cam)

        self.node = parent.attachNewNode("minimap")
        _card(self.node, -MAP_HALF - 0.012, MAP_HALF + 0.012, -MAP_HALF - 0.012, MAP_HALF + 0.012,
              (0.85, 0.86, 0.9, 0.9))
        cm = CardMaker("map")
        cm.setFrame(-MAP_HALF, MAP_HALF, -MAP_HALF, MAP_HALF)
        card = self.node.attachNewNode(cm.generate())
        card.setTexture(self.buf.getTexture())
        # стрелка игрока
        arrow = MeshBuilder()
        arrow.poly([(0, 0, 0.022), (-0.014, 0, -0.014), (0, 0, -0.006), (0.014, 0, -0.014)],
                   (1.0, 0.85, 0.1, 1.0), outward=(0, -1, 0))
        # геометрия лежит в плоскости XZ (aspect2d), нормаль в -Y смотрит на камеру
        self.arrow = self.node.attachNewNode(arrow.to_geomnode("arrow"))
        self.arrow.setY(-0.02)
        self.arrow.setTwoSided(True)
        self.arrow.setLightOff()
        self.dots = []
        for _ in range(32):
            d = _card(self.node, -0.007, 0.007, -0.007, 0.007, (0.95, 0.35, 0.2, 1))
            d.setY(-0.01)
            d.hide()
            self.dots.append(d)
        self.north = OnscreenText(text="N", parent=self.node, scale=0.05, fg=(1, 0.4, 0.3, 1),
                                  align=TextNode.ACenter, mayChange=True)

    def update(self, player_dyn, traffic_cars):
        d = player_dyn
        self.cam.setPos(d.x, d.y, 500)
        self.cam.setHpr(math.degrees(d.h), -90, 0)
        s, c = math.sin(d.h), math.cos(d.h)
        k = 2 * MAP_HALF / MAP_FILM
        i = 0
        for car in traffic_cars:
            if not car.active or i >= len(self.dots):
                continue
            dx, dy = car.dyn.x - d.x, car.dyn.y - d.y
            mx, mz = (dx * c + dy * s) * k, (-dx * s + dy * c) * k
            if abs(mx) < MAP_HALF - 0.01 and abs(mz) < MAP_HALF - 0.01:
                self.dots[i].setPos(mx, -0.01, mz)
                self.dots[i].show()
                i += 1
        for j in range(i, len(self.dots)):
            self.dots[j].hide()
        self.north.setPos(s * (MAP_HALF - 0.035), c * (MAP_HALF - 0.045) - 0.015)

    def destroy(self):
        self.base.graphicsEngine.removeWindow(self.buf)
        self.node.removeNode()
        self.root.removeNode()


class HUD:
    def __init__(self, base, world, settings, font):
        self.base = base
        self.world = world
        self.settings = settings
        self.font = font
        self.root = base.aspect2d.attachNewNode("hud")
        br = base.a2dBottomRight
        spec = world.player.spec
        redline = spec.redline / 1000.0
        vmax_rpm = math.ceil(redline)
        self.speedo = Gauge(br, (-0.47, 0.47), 0.42,
                            array_to_texture("dial_speed", make_dial(420, 280, 40, 10),
                                             repeat=False, aniso=1),
                            280, 40, font, label_scale=0.042)
        self.tacho = Gauge(br, (-1.12, 0.33), 0.30,
                           array_to_texture("dial_rpm", make_dial(320, vmax_rpm, 1, 0.5,
                                                                  red_from=redline * 0.9),
                                            repeat=False, aniso=1),
                           vmax_rpm * 1000.0 / 1000.0, 1, font, label_scale=0.036)
        self.tacho.vmax = float(vmax_rpm)
        self.speed_txt = OnscreenText(text="0", parent=self.speedo.node, pos=(0, -0.13), scale=0.15,
                                      fg=(1, 1, 1, 1), align=TextNode.ACenter, font=font,
                                      mayChange=True)
        OnscreenText(text=T("км/ч"), parent=self.speedo.node, pos=(0, -0.21), scale=0.045,
                     fg=(0.7, 0.75, 0.85, 1), align=TextNode.ACenter, font=font, mayChange=False)
        self.gear_txt = OnscreenText(text="N", parent=self.tacho.node, pos=(0, -0.09), scale=0.19,
                                     fg=(1.0, 0.65, 0.15, 1), align=TextNode.ACenter, font=font,
                                     mayChange=True)
        OnscreenText(text="x1000 RPM", parent=self.tacho.node, pos=(0, -0.20), scale=0.028,
                     fg=(0.7, 0.75, 0.85, 1), align=TextNode.ACenter, mayChange=False)
        self.hb_txt = OnscreenText(text="(P)", parent=self.speedo.node, pos=(0.0, 0.14), scale=0.06,
                                   fg=(1, 0.15, 0.1, 1), align=TextNode.ACenter, mayChange=True)
        self.hb_txt.hide()

        self.minimap = Minimap(base, base.a2dTopRight, world)
        self.minimap.node.setPos(-0.34, 0, -0.34)

        self.hints_visible = False
        self.toast = OnscreenText(text="", parent=base.a2dTopCenter, pos=(0, -0.2), scale=0.09,
                                  fg=(1, 0.3, 0.2, 0), shadow=(0, 0, 0, 0.0), align=TextNode.ACenter,
                                  font=font, mayChange=True)
        self.toast_t = 0.0
        self._last_hits = 0
        self._last_speed = -1
        self._last_gear = None
        self._last_cond = -1
        self.survival_txt = OnscreenText(text="", parent=base.a2dTopLeft, pos=(0.04,-0.24),
                                         scale=0.045, fg=(1.0,0.82,0.42,1),
                                         shadow=(0,0,0,.85), align=TextNode.ALeft,
                                         font=font, mayChange=True)
        self.story_txt = OnscreenText(text=T("ГЛАВА I — ПОСЛЕДНИЙ ВЫЕЗД"),
                                      parent=base.a2dTopCenter, pos=(0,-0.09), scale=.05,
                                      fg=(1,.72,.36,.95), shadow=(0,0,0,.9),
                                      align=TextNode.ACenter, font=font, mayChange=True)
        self._build_survival(base, world, font)

    def _bar(self, parent, x, z, w, color, label, font):
        """Полоска с подписью. Возвращает (заливка, текст, фон, подпись)."""
        bg = _card(parent, x, x + w, z, z + 0.03, (0.03, 0.04, 0.06, 0.7), order=20)
        fill = _card(parent, 0, 1, z + 0.004, z + 0.026, color, order=21)
        fill.setPos(x, 0, 0)
        fill.setSx(w)
        lab = OnscreenText(text=label, parent=parent, pos=(x - 0.02, z + 0.006), scale=0.032,
                           fg=(0.85, 0.9, 1, 1), shadow=(0, 0, 0, 0.8), align=TextNode.ARight,
                           font=font, mayChange=False)
        val = OnscreenText(text="", parent=parent, pos=(x + w / 2, z + 0.006), scale=0.028,
                           fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.8), align=TextNode.ACenter,
                           font=font, mayChange=True)
        return fill, val, bg, lab

    def _build_survival(self, base, world, font):
        bc = base.a2dBottomCenter.attachNewNode("bars")
        bc.setPos(-0.12, 0, 0.0)
        self.bars_root = bc
        W = 0.62
        self.b_hp = self._bar(bc, -0.30, 0.06, W, (0.85, 0.15, 0.12, 0.95), T("КУЗОВ"), font)
        self.b_fuel = self._bar(bc, -0.30, 0.11, W, (0.95, 0.72, 0.15, 0.95), T("ТОПЛИВО"), font)
        self.b_boost = self._bar(bc, -0.30, 0.16, W, (0.25, 0.65, 1.0, 0.95), T("УСКОРИТЕЛЬ"), font)
        self.b_ammo = self._bar(bc, -0.30, 0.21, W, (0.95, 0.9, 0.3, 0.95), T("ПАТРОНЫ"), font)
        self._bar_w = W
        for part in self.b_boost[2:]:
            if world.stats["boost_cap"] <= 0:
                part.hide()
        if world.stats["boost_cap"] <= 0:
            self.b_boost[0].hide()
            self.b_boost[1].hide()
        if world.stats["turret"] <= 0:
            for part in self.b_ammo:
                part.hide()
        # прогресс уровня: рамка, заливка, отметка финиша и бегунок машины
        tc = base.a2dTopCenter.attachNewNode("progress")
        tc.setPos(0, 0, -0.17)
        self.prog_w = 1.0
        _card(tc, -0.51, 0.51, -0.012, 0.032, (0.0, 0.0, 0.0, 0.55), order=30)
        _card(tc, -0.5, 0.5, 0.0, 0.02, (0.16, 0.18, 0.22, 0.95), order=31)
        self.prog_fill = _card(tc, 0, 1, 0.002, 0.018, (1.0, 0.6, 0.2, 1.0), order=32)
        self.prog_fill.setPos(-0.5, 0, 0)
        self.prog_fill.setSx(0.001)
        _card(tc, 0.485, 0.505, -0.012, 0.032, (0.3, 0.95, 0.45, 1.0), order=33)
        self.prog_car = _card(tc, -0.012, 0.012, -0.01, 0.03, (1.0, 1.0, 1.0, 1.0), order=34)
        self.prog_car.setPos(-0.5, 0, 0)
        self.prog_txt = OnscreenText(text="", parent=tc, pos=(0, -0.055), scale=0.04, fg=(0.95, 0.95, 1, 1),
                                     shadow=(0, 0, 0, 0.9), align=TextNode.ACenter, font=font, mayChange=True)
        self.prog_root = tc
        # лента событий
        lc = base.a2dLeftCenter.attachNewNode("feed")
        lc.setPos(0.05, 0, 0.1)
        self.feed = []
        for i in range(5):
            t = OnscreenText(text="", parent=lc, pos=(0, -i * 0.065), scale=0.047, fg=(1, 1, 1, 0),
                             shadow=(0, 0, 0, 0), align=TextNode.ALeft, font=font, mayChange=True)
            self.feed.append([t, 0.0, (1, 1, 1)])
        self.feed_root = lc
        # красное затемнение
        cm = CardMaker("vignette")
        cm.setFrame(-1, 1, -1, 1)
        self.vig = base.render2d.attachNewNode(cm.generate())
        self.vig.setColor(0.45, 0.0, 0.0, 0.0)
        self.vig.setTransparency(TransparencyAttrib.MAlpha)
        self.vig.setBin("fixed", 40)
        self.vig.setDepthTest(False)
        self.vig.setDepthWrite(False)
        # предупреждение
        self.warn = OnscreenText(text="", parent=base.a2dBottomCenter, pos=(-0.12, 0.33), scale=0.06,
                                 fg=(1, 0.3, 0.2, 1), shadow=(0, 0, 0, 0.9), align=TextNode.ACenter,
                                 font=font, mayChange=True)

    def _set_bar(self, bar, frac, text):
        frac = max(0.0, min(1.0, frac))
        bar[0].setSx(max(0.0005, self._bar_w * frac))
        bar[1].setText(text)

    def _update_survival(self, w, dt):
        self._set_bar(self.b_hp, w.hp / max(1.0, w.max_hp), "%d%%" % w.car_hp)
        self._set_bar(self.b_fuel, w.fuel / max(1.0, w.tank), "%.1f / %.0f L" % (w.fuel, w.tank))
        if w.stats["boost_cap"] > 0:
            self._set_bar(self.b_boost, w.boost / max(1.0, w.boost_cap), "%d%%" % int(100 * w.boost / w.boost_cap))
        if w.stats["turret"] > 0:
            self._set_bar(self.b_ammo, w.ammo / max(1.0, w.max_ammo), "%d / %d" % (int(w.ammo), int(w.max_ammo))
                          if w.ammo >= 1 else T("ПУСТО"))
            self.b_ammo[0].setColor(0.95, 0.9, 0.3, 0.95) if w.ammo >= 1 else self.b_ammo[0].setColor(0.9, 0.2, 0.1, 0.95)
        frac = max(0.0, min(1.0, w.distance / max(1.0, w.length)))
        self.prog_fill.setSx(max(0.001, frac * self.prog_w))
        self.prog_car.setX(-0.5 + frac * self.prog_w)
        self.prog_txt.setText("%.1f / %.1f %s" % (w.distance / 1000.0, w.length / 1000.0, T("км")))
        # ленты
        for ev in w.pop_events():
            for row in self.feed:
                if row[1] <= 0.0:
                    break
            else:
                row = min(self.feed, key=lambda r: r[1])
            row[0].setText(ev[0])
            row[1] = 3.2
            row[2] = ev[1]
        for row in self.feed:
            if row[1] > 0:
                row[1] -= dt
                a = max(0.0, min(1.0, row[1] / 0.8))
                row[0].setFg((row[2][0], row[2][1], row[2][2], a))
                row[0].setShadow((0, 0, 0, a * 0.8))
        # виньетка
        alpha = 0.0
        if w.mode == "dying":
            alpha = min(0.75, w.dying_t / 6.0)
        elif w.hp < 0.25 * w.max_hp and w.mode == "driving":
            alpha = 0.12 + 0.08 * math.sin(w.time * 6.0)
        self.vig.setColor(0.45, 0.0, 0.0, alpha)
        # предупреждения
        msg = ""
        if w.mode == "driving":
            if w.fuel <= 0:
                msg = T("НЕТ ТОПЛИВА!")
            elif w.fuel < 0.18 * w.tank and int(w.time * 2) % 2 == 0:
                msg = T("МАЛО ТОПЛИВА")
            elif w.engine_dead:
                msg = T("МОТОР УБИТ")
            elif w.stats["turret"] > 0 and w.ammo < 1:
                msg = T("НЕТ ПАТРОНОВ!")
        self.warn.setText(msg)

    def refresh_hints(self):
        pass

    def toggle_hints(self):
        pass

    def show(self):
        self.root.show()
        for n in (self.speedo.node, self.tacho.node, self.minimap.node):
            n.show()

    def update(self, dt):
        w = self.world
        d = w.player.dyn
        kmh = d.speed_kmh
        self.speedo.set(kmh, dt)
        self.tacho.set(d.rpm / 1000.0, dt, 18.0)
        k = int(round(kmh))
        if k != self._last_speed:
            self._last_speed = k
            self.speed_txt.setText(str(k))
        g = d.gear_label
        if g != self._last_gear:
            self._last_gear = g
            self.gear_txt.setText(g)
        if d.handbrake > 0.5:
            self.hb_txt.show()
        else:
            self.hb_txt.hide()
        self.minimap.update(d, w.traffic.cars)
        if hasattr(w, "story_text"):
            self.story_txt.setText(T(w.story_text))
        self.survival_txt.setText(T("ДЕНЬГИ: %d $   ЗАРАЖЁННЫЕ: %d%s") %
                                  (int(w.money), int(w.kills),
                                   ("   x%d" % w.combo) if w.combo >= 3 else ""))
        self._update_survival(w, dt)
        if w.hits != self._last_hits:
            self._last_hits = w.hits
            self.toast.setText(T("СТОЛКНОВЕНИЕ!"))
            self.toast_t = 1.2
        if self.toast_t > 0:
            self.toast_t -= dt
            a = max(0.0, min(1.0, self.toast_t / 0.6))
            self.toast.setFg((1, 0.3, 0.2, a))
            self.toast.setShadow((0, 0, 0, a * 0.8))

    def destroy(self):
        self.minimap.destroy()
        self.toast.destroy()
        for n in (self.bars_root, self.prog_root, self.feed_root, self.vig):
            n.removeNode()
        self.warn.destroy()
        for row in self.feed:
            row[0].destroy()
        self.survival_txt.destroy()
        self.story_txt.destroy()
        for n in (self.speedo.node, self.tacho.node):
            n.removeNode()
        self.root.removeNode()
