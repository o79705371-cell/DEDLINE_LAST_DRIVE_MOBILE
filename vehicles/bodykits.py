"""Детали кузова, которые делают разные машины узнаваемыми: мигалки, лестница, кузов КамАЗа и т.д."""
import math

from engine.meshutil import MeshBuilder

STEEL = (0.38, 0.40, 0.44, 1)
DARK = (0.08, 0.08, 0.09, 1)
WHITE = (0.92, 0.92, 0.94, 1)
RED = (0.80, 0.05, 0.05, 1)


class BodyKit:
    def __init__(self, car, kit):
        self.car, self.kit = car, kit
        self.t = 0.0
        self.flash = []          # узлы мигалок: (node, phase)
        self.root = None
        if kit:
            self._build(kit)

    # ------------------------------------------------------------
    def _node(self, mb, name, lit=True):
        n = self.root.attachNewNode(mb.to_geomnode(name))
        if not lit:
            n.setLightOff()
        return n

    def _build(self, kit):
        car = self.car
        st, sp = car.style, car.spec
        self.root = car.chassis.attachNewNode("bodykit")
        yo = (sp.a - sp.b) / 2.0
        self.L2, self.W2 = st["L"] / 2, st["W"] / 2
        self.yo, self.st = yo, st
        getattr(self, "_" + kit)()

    def _lightbar(self, y, z, w=0.9, flash=True):
        for sx, col in ((-1, (1.0, 0.1, 0.1, 1)), (1, (0.15, 0.3, 1.0, 1))):
            mb = MeshBuilder()
            mb.box(sx * w / 2 - w / 4, y - 0.12, z, sx * w / 2 + w / 4, y + 0.12, z + 0.16, col)
            n = self._node(mb, "light", lit=False)
            self.flash.append((n, 0.0 if sx < 0 else 1.0))
        mb = MeshBuilder()
        mb.box(-w / 2 - 0.05, y - 0.15, z - 0.03, w / 2 + 0.05, y + 0.15, z, DARK)
        self._node(mb, "bar_base")

    # ------------------------------------------------------------ наборы
    def _taxi(self):
        st, yo = self.st, self.yo
        cy = (st["cab"][1][0] + st["cab"][2][0]) / 2 + yo
        mb = MeshBuilder()
        mb.box(-0.35, cy - 0.15, st["roof"], 0.35, cy + 0.15, st["roof"] + 0.17, (1.0, 0.95, 0.6, 1))
        self._node(mb, "taxi_sign", lit=False)
        mb = MeshBuilder()              # шашечки по бортам
        for sx in (-1, 1):
            for i in range(10):
                if i % 2 == 0:
                    y = -1.7 + i * 0.34 + yo
                    x = sx * (self.W2 * 0.92 + 0.02)
                    mb.box(x - 0.01, y, 0.62, x + 0.01, y + 0.34, 0.74, (0.05, 0.05, 0.05, 1))
        self._node(mb, "checkers")

    def _pickup(self):
        st, yo = self.st, self.yo
        rear, cab = -self.L2 + 0.05 + yo, st["cab"][0][0] + yo - 0.05
        d = st["deck"]
        mb = MeshBuilder()
        for sx in (-1, 1):
            x = sx * (self.W2 * 0.9)
            mb.box(x - 0.04, rear, d, x + 0.04, cab, d + 0.42, _shade(self.car.color, 0.8))
        mb.box(-self.W2 * 0.9, rear, d, self.W2 * 0.9, rear + 0.07, d + 0.42, _shade(self.car.color, 0.8))
        mb.box(-self.W2 * 0.9, cab - 0.07, d, self.W2 * 0.9, cab, d + 0.5, _shade(self.car.color, 0.8))
        mb.box(-0.55, cab - 0.55, d, 0.0, cab - 0.12, d + 0.35, (0.35, 0.22, 0.10, 1))     # ящики в кузове
        mb.box(0.1, cab - 1.0, d, 0.7, cab - 0.3, d + 0.3, (0.45, 0.45, 0.15, 1))
        self._node(mb, "pickup_bed")

    def _ambulance(self):
        st, yo = self.st, self.yo
        mb = MeshBuilder()
        for sx in (-1, 1):
            x = sx * (self.W2 * 0.96 + 0.015)
            mb.box(x - 0.012, -self.L2 + 0.2 + yo, 0.8, x + 0.012, self.L2 - 0.9 + yo, 1.05, RED)
            mb.box(x - 0.012, -1.4 + yo, 1.4, x + 0.012, -0.9 + yo, 1.9, RED)           # крест
            mb.box(x - 0.012, -1.15 + yo, 1.25, x + 0.012, -1.05 + yo, 2.05, WHITE)
        self._node(mb, "stripes")
        self._lightbar(st["cab"][-2][0] + yo + 0.1, st["roof"] + 0.02, 1.0)

    def _police(self):
        st, yo = self.st, self.yo
        mb = MeshBuilder()
        mb.box(-0.8, self.L2 + yo - 0.1, 0.3, 0.8, self.L2 + yo + 0.12, 0.95, DARK)         # кенгурятник
        for sx in (-0.5, 0.0, 0.5):
            mb.box(sx - 0.04, self.L2 + yo - 0.05, 0.35, sx + 0.04, self.L2 + yo + 0.2, 1.1, DARK)
        for sx in (-1, 1):
            x = sx * (self.W2 * 0.96 + 0.015)
            mb.box(x - 0.012, -self.L2 + 0.3 + yo, 0.8, x + 0.012, self.L2 - 0.4 + yo, 0.95, WHITE)
        self._node(mb, "police_kit")
        self._lightbar(st["cab"][-2][0] + yo, st["roof"] + 0.02, 1.0)

    def _firetruck(self):
        st, yo = self.st, self.yo
        rear, cab = -self.L2 + 0.05 + yo, st["cab"][0][0] + yo - 0.05
        d = st["deck"]
        mb = MeshBuilder()
        # красные отсеки с алюминиевыми шторками
        mb.box(-self.W2 * 0.95, rear, d, self.W2 * 0.95, cab, d + 1.15, RED)
        for sx in (-1, 1):
            x = sx * (self.W2 * 0.95 + 0.01)
            for i in range(4):
                y0 = rear + 0.3 + i * (cab - rear - 0.4) / 4
                mb.box(x - 0.01, y0, d + 0.12, x + 0.01, y0 + (cab - rear - 0.6) / 4, d + 1.0, (0.65, 0.66, 0.70, 1))
        self._node(mb, "fire_body")
        # лестница
        mb = MeshBuilder()
        for sx in (-0.35, 0.35):
            mb.box(sx - 0.04, rear + 0.1, d + 1.2, sx + 0.04, st["cab"][-1][0] + yo - 0.2, d + 1.32, (0.7, 0.7, 0.72, 1))
        y = rear + 0.3
        while y < st["cab"][-1][0] + yo - 0.3:
            mb.box(-0.35, y, d + 1.25, 0.35, y + 0.05, d + 1.3, (0.7, 0.7, 0.72, 1))
            y += 0.35
        self._node(mb, "ladder")
        # водяная пушка и мигалка
        mb = MeshBuilder()
        mb.cylinder((0, cab - 0.6, d + 1.15), 0.12, 0.12, 0.3, 10, (0.8, 0.8, 0.82, 1), axis="z")
        self._node(mb, "monitor")
        self._lightbar(st["cab"][1][0] + yo + 0.2, st["roof"] + 0.02, 1.2)

    def _armored(self):
        st, yo = self.st, self.yo
        mb = MeshBuilder()
        for sx in (-1, 1):
            x = sx * (self.W2 * 0.98 + 0.03)
            mb.box(x - 0.03, -self.L2 + 0.3 + yo, 0.5, x + 0.03, self.L2 - 0.7 + yo, 1.35, (0.20, 0.22, 0.25, 1))
        mb.box(-self.W2 * 0.95, self.L2 + yo - 0.1, 0.3, self.W2 * 0.95, self.L2 + yo + 0.14, 0.85, (0.15, 0.16, 0.18, 1))
        mb.cylinder((0, -0.3 + yo, st["roof"]), 0.45, 0.45, 0.22, 14, (0.18, 0.20, 0.22, 1), axis="z")
        mb.box(-0.06, -0.3 + yo, st["roof"] + 0.1, 0.06, 0.7 + yo, st["roof"] + 0.2, DARK)
        self._node(mb, "armor_kit")
        mb = MeshBuilder()           # узкие бойницы
        for sx in (-1, 1):
            x = sx * (self.W2 * 0.98 + 0.04)
            for i in range(3):
                y = -1.4 + i * 1.3 + yo
                mb.box(x - 0.005, y, 1.3, x + 0.005, y + 0.6, 1.4, (0.02, 0.02, 0.03, 1))
        self._node(mb, "slits", lit=False)

    def _kamaz(self):
        st, yo = self.st, self.yo
        rear, cab = -self.L2 + 0.05 + yo, st["cab"][0][0] + yo - 0.1
        d = st["deck"]
        mb = MeshBuilder()
        mb.box(-self.W2 * 0.97, rear, d, self.W2 * 0.97, cab, d + 1.55, (0.33, 0.36, 0.22, 1))    # кузов-кунг
        for i in range(6):                                                                       # рёбра тента
            y = rear + 0.2 + i * (cab - rear - 0.4) / 5
            mb.box(-self.W2 * 0.99, y, d + 0.1, self.W2 * 0.99, y + 0.07, d + 1.58, (0.22, 0.24, 0.14, 1))
        for sx in (-1, 1):                                                                       # баки и выхлоп
            mb.cylinder((sx * (self.W2 * 0.95), 0.2 + yo, 0.55), 0.22, 0.22, 1.2, 12, STEEL, axis="y")
            mb.cylinder((sx * (self.W2 * 0.95), cab + 0.1, d), 0.07, 0.07, 1.9, 8, (0.2, 0.2, 0.22, 1), axis="z")
        mb.box(-self.W2 * 0.8, self.L2 + yo - 0.05, 0.45, self.W2 * 0.8, self.L2 + yo + 0.22, 1.0, DARK)  # бампер
        self._node(mb, "kamaz_kit")

    # ------------------------------------------------------------ анимация
    def update(self, dt):
        self.t += dt
        for n, ph in self.flash:
            on = int(self.t * 5.0 + ph) % 2 == 0
            n.setColorScale(1, 1, 1, 1) if on else n.setColorScale(0.15, 0.15, 0.15, 1)

    def destroy(self):
        if self.root is not None:
            self.root.removeNode()
            self.root = None


def _shade(c, k):
    return (min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k), 1.0)
