"""Визуальные улучшения машины: двигатель из капота, шипы, лезвия, пилы, турель, ускоритель."""
import math

from panda3d.core import NodePath

from engine.meshutil import MeshBuilder

STEEL = (0.34, 0.36, 0.40, 1)
DARKSTEEL = (0.14, 0.15, 0.17, 1)
CHROME = (0.70, 0.72, 0.78, 1)
RUST = (0.40, 0.22, 0.12, 1)
HOT = (1.0, 0.45, 0.10, 1)


class Visuals:
    """Создаёт и хранит узлы улучшений на car.chassis."""

    def __init__(self, car):
        self.car = car
        self.root = None
        self.saws = []
        self.flame = None
        self.turret_yaw = None
        self.barrels = []
        self.gun_flash = None
        self.spin_t = 0.0
        self.lv = {}

    # ------------------------------------------------------------
    def _node(self, name, mb, lit=True):
        n = self.root.attachNewNode(mb.to_geomnode(name))
        if not lit:
            n.setLightOff()
        return n

    def clear(self):
        if self.root is not None:
            self.root.removeNode()
        self.root = None
        self.saws, self.barrels = [], []
        self.flame = self.turret_yaw = self.gun_flash = None

    def rebuild(self, lv):
        """lv — словарь уровней улучшений."""
        self.clear()
        self.lv = dict(lv)
        car = self.car
        st, sp = car.style, car.spec
        self.root = car.chassis.attachNewNode("mods")
        L2, W2 = st["L"] / 2, st["W"] / 2
        yo = (sp.a - sp.b) / 2.0
        front, rear = L2 + yo, -L2 + yo
        hood = st["hood"]
        roof = st["roof"]

        self._engine(lv["engine"], front, W2, hood, st)
        self._tires(lv["tires"])
        self._fuel(lv["fuel"], rear, W2, st, roof)
        self._booster(lv["booster"], rear, st)
        self._armor(lv["armor"], front, rear, W2, st)
        self._ram(lv["ram"], front, W2, st)
        self._turret(lv["turret"], yo, roof, st)
        self._hull(lv["hull"], front, rear, W2, st, roof, yo)
        self._lights(lv["lights"], front, W2, roof, st, yo)

    # ------------------------------------------------------------ двигатель
    def _engine(self, lvl, front, W2, hood, st):
        if lvl <= 0:
            return
        mb = MeshBuilder()
        k = min(1.0, lvl / 8.0)
        yc = front - 1.15
        hw = 0.30 + 0.25 * k
        h = 0.10 + 0.55 * k * (1.0 if lvl >= 3 else 0.5)
        z0 = hood - 0.04
        # блок и крышка
        mb.box(-hw, yc - 0.55, z0, hw, yc + 0.55, z0 + h, DARKSTEEL if lvl < 5 else (0.22, 0.10, 0.08, 1))
        mb.box(-hw * 0.7, yc - 0.40, z0 + h, hw * 0.7, yc + 0.40, z0 + h + 0.05, CHROME)
        if lvl >= 3:       # воздухозаборник
            mb.box(-0.16, yc - 0.20, z0 + h + 0.05, 0.16, yc + 0.20, z0 + h + 0.22 + 0.04 * lvl, CHROME)
        if lvl >= 5:       # выхлопные трубы
            for sx in (-1, 1):
                for i in range(3):
                    mb.cylinder((sx * (hw + 0.05), yc - 0.35 + i * 0.35, z0 + 0.05), 0.045, 0.045,
                                0.25 + 0.05 * lvl, 8, CHROME, axis="z", caps=(False, True))
        if lvl >= 7:       # нагнетатель
            mb.cylinder((-0.25, yc + 0.55, z0 + h * 0.5), 0.17, 0.17, 0.5, 12, HOT, axis="x")
        self._node("engine_mod", mb)

    # ------------------------------------------------------------ шины
    def _tires(self, lvl):
        car = self.car
        sp = car.spec
        sx = 1.0 + 0.07 * lvl
        sr = 1.0 + 0.035 * lvl
        car.wheel_z = sp.wheel_r * sr
        for steer, spin in car.wheels:
            spin.setScale(sx, sr, sr)
            if lvl >= 5:
                spin.setColorScale(1.0, 0.75, 0.4, 1)
            elif lvl >= 3:
                spin.setColorScale(0.85, 0.85, 0.95, 1)
            else:
                spin.setColorScale(1, 1, 1, 1)

    # ------------------------------------------------------------ топливо
    def _fuel(self, lvl, rear, W2, st, roof):
        if lvl <= 0:
            return
        mb = MeshBuilder()
        for i in range(min(3, (lvl + 1) // 2)):       # канистры на багажнике
            mb.box(-0.55 + i * 0.38, rear + 0.05, st["deck"] + 0.02, -0.25 + i * 0.38, rear + 0.35,
                   st["deck"] + 0.36, (0.15, 0.40, 0.15, 1))
        if lvl >= 5:                                  # бак на крыше
            mb.cylinder((-0.5, rear + 1.0, roof + 0.30), 0.28, 0.28, 1.0, 14, (0.6, 0.6, 0.62, 1), axis="x")
            mb.box(-0.55, rear + 0.9, roof, -0.45, rear + 1.1, roof + 0.1, DARKSTEEL)
            mb.box(0.45, rear + 0.9, roof, 0.55, rear + 1.1, roof + 0.1, DARKSTEEL)
        self._node("fuel_mod", mb)

    # ------------------------------------------------------------ ускоритель
    def _booster(self, lvl, rear, st):
        if lvl <= 0:
            return
        mb = MeshBuilder()
        r = 0.13 + 0.015 * lvl
        for sx in (-0.45, 0.45):
            mb.cylinder((sx, rear - 0.05, st["z0"] + 0.40), r, r * 1.35, 0.55, 12, (0.20, 0.21, 0.24, 1), axis="y")
            mb.cylinder((sx, rear - 0.07, st["z0"] + 0.40), r * 0.9, r * 0.9, 0.04, 12, (0.9, 0.35, 0.1, 1),
                        axis="y")
        self._node("booster_mod", mb)
        fl = MeshBuilder()
        for sx in (-0.45, 0.45):
            fl.cylinder((sx, rear - 0.1, st["z0"] + 0.40), 0.01, r * 1.2, 1.0, 8, (1.0, 0.55, 0.15, 1),
                        axis="y", caps=(False, False))
        self.flame = self._node("booster_flame", fl, lit=False)
        # конус направлен внутрь машины — отражаем по Y, чтобы факел шёл назад
        self.flame.setSy(-1.0)
        self.flame.setTwoSided(True)
        self.flame.hide()

    # ------------------------------------------------------------ броня
    def _armor(self, lvl, front, rear, W2, st):
        if lvl <= 0:
            return
        mb = MeshBuilder()
        col = STEEL if lvl < 6 else DARKSTEEL
        zlo, zhi = st["z0"] + 0.25, st["belt"] - 0.02
        for sx in (-1, 1):                               # боковые листы
            x = sx * (W2 + 0.02)
            mb.box(x - 0.03, rear + 0.9, zlo, x + 0.03, front - 0.9, zhi - 0.1 * min(lvl, 2), col)
        if lvl >= 2:                                      # капот/багажник
            mb.box(-W2 * 0.8, front - 1.0, st["hood"] - 0.02, W2 * 0.8, front - 0.2, st["hood"] + 0.03, col)
        if lvl >= 3:                                      # шипы
            n = 5
            for sx in (-1, 1):
                for i in range(n):
                    y = rear + 1.0 + i * (front - rear - 2.0) / (n - 1)
                    self._spike(mb, sx * (W2 + 0.05), y, (zlo + zhi) / 2, sx, 0, 0.10 + 0.012 * lvl,
                                0.32 + 0.04 * lvl, CHROME)
        if lvl >= 4:                                      # лезвия
            for sx in (-1, 1):
                for y in (front - 1.0, rear + 1.0):
                    pts = [(sx * (W2 + 0.02), y - 0.5, zlo + 0.05),
                           (sx * (W2 + 0.55 + 0.05 * lvl), y, zlo + 0.12),
                           (sx * (W2 + 0.55 + 0.05 * lvl), y + 0.05, zlo + 0.16),
                           (sx * (W2 + 0.02), y + 0.5, zlo + 0.18)]
                    mb.poly(pts, CHROME, outward=(0, 0, 1))
                    mb.poly(pts, CHROME, outward=(0, 0, -1))
        self._node("armor_mod", mb)
        if lvl >= 6:                                      # вращающиеся пилы у колёс
            for sx in (-1, 1):
                for y in (front - 0.9, rear + 0.9):
                    saw = self._saw_disc(sx, y, W2, st)
                    self.saws.append(saw)

    def _spike(self, mb, x, y, z, sx, sy, r, ln, col):
        """Конус вдоль оси X: остриё наружу (sx=±1)."""
        if sx > 0:
            mb.cylinder((x, y, z), r, 0.0, ln, 6, col, axis="x", caps=(True, False))
        else:
            mb.cylinder((x - ln, y, z), 0.0, r, ln, 6, col, axis="x", caps=(False, True))

    def _saw_disc(self, sx, y, W2, st):
        mb = MeshBuilder()
        R = 0.50
        mb.cylinder((-0.03, 0, 0), R, R, 0.06, 16, (0.55, 0.57, 0.62, 1), axis="x")
        for i in range(10):
            a = 2 * math.pi * i / 10
            ca, sa = math.cos(a), math.sin(a)
            mb.poly([(-0.03, R * ca - 0.07 * sa, R * sa + 0.07 * ca),
                     (0.03, R * ca - 0.07 * sa, R * sa + 0.07 * ca),
                     (0.03, (R + 0.16) * ca, (R + 0.16) * sa),
                     (-0.03, (R + 0.16) * ca, (R + 0.16) * sa)], CHROME, outward=(0, ca, sa))
        node = self.root.attachNewNode(mb.to_geomnode("saw"))
        node.setPos(sx * (W2 + 0.42), y, st["z0"] + 0.45)
        return node

    # ------------------------------------------------------------ таран
    def _ram(self, lvl, front, W2, st):
        if lvl <= 0:
            return
        mb = MeshBuilder()
        col = STEEL if lvl < 5 else DARKSTEEL
        w = W2 * 0.98
        mb.box(-w, front - 0.05, st["z0"] + 0.08, w, front + 0.12 + 0.03 * lvl, st["z0"] + 0.38, col)
        if lvl >= 3:           # шипы бампера
            for i in range(5):
                x = -w + (i + 0.5) * (2 * w / 5)
                mb.cylinder((x, front + 0.12 + 0.03 * lvl, st["z0"] + 0.23), 0.06, 0.0, 0.28 + 0.03 * lvl, 6, CHROME,
                            axis="y", caps=(True, False))
        if lvl >= 6:           # отвал
            top = st["z0"] + 0.85
            ln = 0.9 + 0.05 * lvl
            mb.poly([(-w, front + 0.12, st["z0"] + 0.08), (w, front + 0.12, st["z0"] + 0.08),
                     (w * 0.7, front + ln, st["z0"] + 0.10), (-w * 0.7, front + ln, st["z0"] + 0.10)],
                    DARKSTEEL, outward=(0, 0, -1))
            mb.poly([(-w, front + 0.12, top), (w, front + 0.12, top),
                     (w * 0.7, front + ln, st["z0"] + 0.15), (-w * 0.7, front + ln, st["z0"] + 0.15)],
                    STEEL, outward=(0, 1, 1))
        self._node("ram_mod", mb)

    # ------------------------------------------------------------ турель
    def _turret(self, lvl, yo, roof, st):
        if lvl <= 0:
            return
        self.turret_yaw = self.root.attachNewNode("turret_yaw")
        self.turret_yaw.setPos(0, yo - 0.1, roof + 0.02)
        mb = MeshBuilder()
        s = 0.8 + 0.06 * lvl
        mb.cylinder((0, 0, 0), 0.30 * s, 0.30 * s, 0.14, 14, DARKSTEEL)
        mb.box(-0.26 * s, -0.28 * s, 0.14, 0.26 * s, 0.28 * s, 0.34 + 0.02 * lvl, STEEL)
        if lvl >= 5:
            mb.box(-0.40 * s, -0.20 * s, 0.14, -0.26 * s, 0.20 * s, 0.38, (0.55, 0.45, 0.15, 1))
        n = 1 if lvl < 3 else 2 if lvl < 7 else 4
        for i in range(n):
            x = 0.0 if n == 1 else (i - (n - 1) / 2.0) * 0.12
            mb.cylinder((x, 0.2, 0.24 + 0.02 * lvl), 0.035 + 0.004 * lvl, 0.035 + 0.004 * lvl,
                        0.55 + 0.05 * lvl, 8, CHROME, axis="y")
        n_node = self.turret_yaw.attachNewNode(mb.to_geomnode("turret"))
        self.barrels = [n_node]
        fl = MeshBuilder()
        fl.box(-0.07, 0.75 + 0.05 * lvl, 0.18 + 0.02 * lvl, 0.07, 1.05 + 0.05 * lvl, 0.34 + 0.02 * lvl, (1.0, 0.85, 0.3, 1))
        self.gun_flash = self.turret_yaw.attachNewNode(fl.to_geomnode("muzzle"))
        self.gun_flash.setLightOff()
        self.gun_flash.hide()

    # ------------------------------------------------------------ кузов
    def _hull(self, lvl, front, rear, W2, st, roof, yo):
        if lvl <= 0:
            return
        mb = MeshBuilder()
        cf, cr = st["cab"][-1][0] + yo, st["cab"][0][0] + yo
        if lvl >= 1:           # каркас на крыше
            for sx in (-1, 1):
                mb.box(sx * 0.62 - 0.03, cr + 0.1, roof, sx * 0.62 + 0.03, cf - 0.1, roof + 0.05, STEEL)
            for y in (cr + 0.2, (cr + cf) / 2, cf - 0.3):
                mb.box(-0.62, y - 0.03, roof, 0.62, y + 0.03, roof + 0.05, STEEL)
        if lvl >= 3:           # решётки на стёкла
            for sx in (-1, 1):
                for i in range(4):
                    y = cr + 0.5 + i * 0.35
                    mb.box(sx * (st["hwb"] * st["W"] + 0.02) - 0.015, y - 0.02, st["belt"] + 0.02,
                           sx * (st["hwb"] * st["W"] + 0.02) + 0.015, y + 0.02, roof - 0.08, DARKSTEEL)
        if lvl >= 5:           # лист на капоте и задняя защита
            mb.box(-W2 * 0.85, front - 0.9, st["hood"] + 0.03, W2 * 0.85, front - 0.1, st["hood"] + 0.10, DARKSTEEL)
            mb.box(-W2 * 0.85, rear + 0.1, st["deck"] + 0.02, W2 * 0.85, rear + 0.2, st["deck"] + 0.5, DARKSTEEL)
        if lvl >= 7:           # дополнительные шипы на крыше
            for i in range(4):
                mb.cylinder((-0.45 + i * 0.3, (cr + cf) / 2, roof + 0.05), 0.05, 0.0, 0.35, 6, CHROME, caps=(True, False))
        self._node("hull_mod", mb)

    # ------------------------------------------------------------ фары
    def _lights(self, lvl, front, W2, roof, st, yo):
        if lvl <= 0:
            return
        mb = MeshBuilder()
        cf = st["cab"][-1][0] + yo
        n = min(4, lvl)
        for i in range(n):
            x = (i - (n - 1) / 2.0) * 0.30
            mb.box(x - 0.09, cf - 0.35, roof + 0.02, x + 0.09, cf - 0.15, roof + 0.18, (1.0, 0.97, 0.8, 1))
        mb.box(-0.5, cf - 0.38, roof, 0.5, cf - 0.12, roof + 0.03, DARKSTEEL)
        self._node("lights_mod", mb, lit=False)

    # ------------------------------------------------------------ анимация
    def update(self, dt, boosting=False, aim_deg=None, firing=False):
        self.spin_t += dt
        for s in self.saws:
            s.setP(self.spin_t * 900.0)
        if self.flame is not None:
            if boosting:
                self.flame.show()
                k = 0.8 + 0.5 * math.sin(self.spin_t * 60.0)
                self.flame.setScale(1.0, -(1.0 + 0.3 * k) * (0.6 + 0.05 * self.lv.get("booster", 1)), 1.0)
            else:
                self.flame.hide()
        if self.turret_yaw is not None and aim_deg is not None:
            self.turret_yaw.setH(aim_deg)
        if self.gun_flash is not None:
            if firing:
                self.gun_flash.show()
            else:
                self.gun_flash.hide()
