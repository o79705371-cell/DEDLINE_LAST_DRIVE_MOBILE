"""Заражённые: пять типов, модели из кубиков, простой ИИ и анимация."""
import math

from engine.meshutil import MeshBuilder
from systems.progression import ZOMBIES


def _part(parent, name, pos, size, color):
    mb = MeshBuilder()
    mb.box(-size[0] / 2, -size[1] / 2, -size[2] / 2, size[0] / 2, size[1] / 2, size[2] / 2, color)
    n = parent.attachNewNode(mb.to_geomnode(name))
    n.setPos(*pos)
    return n


def _shade(c, k):
    return (min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k), 1.0)


class Zombie:
    def __init__(self, parent, kind, x, y, rng, hp_mul=1.0, human=False):
        self.human = human
        self.kind = kind
        self.spec = ZOMBIES[kind]
        self.rng = rng
        self.hp = self.spec["hp"] * hp_mul
        self.max_hp = self.hp
        self.x, self.y, self.z = x, y, 0.0
        self.active = True          # жив (для миникарты и целей)
        self.state = "idle"
        self.phase = rng.uniform(0, 6.28)
        self.gait = rng.uniform(0.85, 1.15)
        self.hit_cd = 0.0
        self.spit_cd = rng.uniform(1.0, 2.5)
        self.vx = self.vy = self.vz = 0.0
        self.spin = 0.0
        self.dead_t = 0.0
        self.eat_t = 0.0
        self.heading = 0.0
        self.acid = False
        self._build(parent)
        self.node.setPos(x, y, 0)

    @property
    def dyn(self):                  # совместимость с миникартой
        return self

    # ------------------------------------------------------------ модель
    def _build(self, parent):
        k = self.spec["scale"]
        base = self.spec["color"]
        j = 0.85 + 0.3 * self.rng.random()
        skin = _shade(base, j)
        cloth = _shade((0.18, 0.17, 0.20), 0.7 + 0.8 * self.rng.random())
        if self.human:
            skin = _shade(self.rng.choice([(0.85, 0.66, 0.52), (0.70, 0.52, 0.40), (0.50, 0.36, 0.28), (0.92, 0.78, 0.66)]), 1.0)
            cloth = self.rng.choice([(0.7, 0.15, 0.12), (0.15, 0.3, 0.6), (0.2, 0.5, 0.25), (0.8, 0.7, 0.2), (0.9, 0.9, 0.9), (0.3, 0.3, 0.35)])
            cloth = (cloth[0], cloth[1], cloth[2], 1.0)
        n = parent.attachNewNode("zombie_" + self.kind)
        self.node = n
        torso_w = 0.62 * k * (1.5 if self.kind == "bloater" else 1.0) * (1.25 if self.kind == "brute" else 1.0)
        torso_d = 0.36 * k * (1.7 if self.kind == "bloater" else 1.0)
        torso_h = 0.85 * k
        self.body = n.attachNewNode("body")
        self.body.setPos(0, 0, 0.62 * k)
        _part(self.body, "torso", (0, 0, 0.45 * k), (torso_w, torso_d, torso_h), cloth)
        head_s = 0.40 * k * (1.3 if self.kind in ("spitter", "brute") else 1.0)
        self.head = _part(self.body, "head", (0, 0.03 * k, 1.02 * k), (head_s, head_s * 0.95, head_s), skin)
        _part(self.body, "eyes", (0, head_s * 0.48 + 0.03 * k, 1.05 * k), (head_s * 0.7, 0.02, 0.05 * k),
              (0.05, 0.05, 0.06, 1.0) if self.human else (1.0, 0.15, 0.1, 1.0))
        if self.human:
            _part(self.body, "hair", (0, 0, 1.0 + head_s * 0.55 + 0.02), (head_s * 1.05, head_s * 1.0, 0.08 * k),
                  self.rng.choice([(0.1, 0.07, 0.05, 1), (0.4, 0.3, 0.1, 1), (0.05, 0.05, 0.06, 1)]))
        if self.kind == "bloater":
            for i in range(5):
                _part(self.body, "pustule", (self.rng.uniform(-0.4, 0.4) * k, torso_d * 0.55,
                                              self.rng.uniform(0.1, 0.7) * k), (0.16 * k, 0.12 * k, 0.16 * k),
                      (0.8, 0.9, 0.2, 1.0))
        if self.kind == "spitter":
            _part(self.body, "sac", (0, 0.1 * k, 0.78 * k), (0.3 * k, 0.2 * k, 0.2 * k), (0.4, 1.0, 0.3, 1.0))
        if self.kind == "brute":
            for sx in (-1, 1):
                _part(self.body, "shoulder", (sx * torso_w * 0.55, 0, 0.82 * k), (0.4 * k, 0.5 * k, 0.35 * k),
                      _shade(skin, 0.7))
        if self.kind == "soldier":
            _part(self.body, "helmet", (0, 0, 1.0 + head_s * 0.45), (head_s * 1.2, head_s * 1.2, head_s * 0.5), (0.20, 0.26, 0.16, 1))
            _part(self.body, "vest", (0, torso_d * 0.1, 0.55 * k), (torso_w * 1.15, torso_d * 1.2, 0.55 * k), (0.12, 0.14, 0.10, 1))
            _part(self.body, "pack", (0, -torso_d * 0.9, 0.5 * k), (0.4 * k, 0.25 * k, 0.5 * k), (0.18, 0.2, 0.14, 1))
        if self.kind == "screamer":
            _part(self.body, "mouth", (0, head_s * 0.5 + 0.03 * k, 0.95 * k), (head_s * 0.55, 0.03, head_s * 0.45), (0.02, 0.0, 0.0, 1))
        if self.kind == "burner":
            for i in range(6):
                _part(self.body, "ember", (self.rng.uniform(-0.25, 0.25) * k, torso_d * 0.55, self.rng.uniform(0.0, 0.8) * k),
                      (0.14 * k, 0.05, 0.14 * k), (1.0, 0.45, 0.05, 1))
        # ноги и руки на шарнирах
        self.legs, self.arms = [], []
        for sx in (-1, 1):
            piv = n.attachNewNode("leg")
            piv.setPos(sx * 0.17 * k, 0, 0.62 * k)
            _part(piv, "leg", (0, 0, -0.31 * k), (0.2 * k, 0.22 * k, 0.62 * k), _shade(cloth, 0.8))
            self.legs.append(piv)
            arm = self.body.attachNewNode("arm")
            arm.setPos(sx * (torso_w / 2 + 0.08 * k), 0, 0.82 * k)
            _part(arm, "arm", (0, 0.28 * k, 0), (0.15 * k, 0.6 * k, 0.15 * k), skin)
            if self.kind == "brute":
                _part(arm, "fist", (0, 0.62 * k, 0), (0.3 * k, 0.3 * k, 0.3 * k), _shade(skin, 0.85))
            self.arms.append(arm)

    # ------------------------------------------------------------ логика
    def face(self, tx, ty):
        self.heading = math.degrees(math.atan2(-(tx - self.x), (ty - self.y)))
        self.node.setH(self.heading)

    def move_toward(self, tx, ty, speed, dt):
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy)
        if dist < 0.01:
            return dist
        self.x += dx / dist * speed * dt
        self.y += dy / dist * speed * dt
        self.face(tx, ty)
        return dist

    def animate(self, t, moving, eating=False, run=False):
        ph = t * (11.0 if run else 7.0) * self.gait + self.phase
        if self.state == "dead":
            return
        if self.human:
            amp = (45 if run else 28) if moving else 2
            self.legs[0].setP(math.sin(ph) * amp)
            self.legs[1].setP(-math.sin(ph) * amp)
            self.arms[0].setP(-math.sin(ph) * amp * 0.9)
            self.arms[1].setP(math.sin(ph) * amp * 0.9)
            self.body.setP(14 if run else 0)
            return
        if self.kind == "crawler":
            self.body.setP(72)
            self.body.setZ(0.25 * self.spec["scale"])
            self.arms[0].setP(90 + math.sin(ph * 1.6) * 35)
            self.arms[1].setP(90 - math.sin(ph * 1.6) * 35)
            self.legs[0].setP(math.sin(ph) * 20)
            self.legs[1].setP(-math.sin(ph) * 20)
            return
        if self.kind == "screamer" and eating is False and moving is False:
            self.arms[0].setP(150 + math.sin(t * 20) * 8)
            self.arms[1].setP(150 - math.sin(t * 20) * 8)
            self.body.setP(-18)
            return
        sp = self.spec["speed"]
        amp = 25 + min(40, sp * 6) if moving else 4
        self.legs[0].setP(math.sin(ph) * amp)
        self.legs[1].setP(-math.sin(ph) * amp)
        if eating:
            a = -40 + math.sin(t * 14 + self.phase) * 35
            self.arms[0].setP(a)
            self.arms[1].setP(-40 - math.sin(t * 14 + self.phase) * 35)
            self.body.setP(18 + math.sin(t * 9 + self.phase) * 10)
        else:
            raise_a = 65 if self.kind != "runner" else 30
            self.arms[0].setP(raise_a + math.sin(ph) * 8)
            self.arms[1].setP(raise_a - math.sin(ph) * 8)
            self.body.setP(8 if self.kind != "runner" else 22)
            self.body.setR(math.sin(ph * 0.5) * (6 if sp < 3 else 3))

    def kill(self, vx, vy, power):
        self.active = False
        self.state = "dead"
        self.vx, self.vy = vx * 0.8, vy * 0.8
        self.vz = min(16.0, 4.0 + power * 0.35)
        self.spin = self.rng.uniform(-500, 500)
        for part in (self.body,):
            part.setP(0)
            part.setR(0)

    def fling(self, dt):
        """Полёт тела после смерти."""
        if self.z <= 0.0 and self.vz <= 0.0:
            self.dead_t += dt
            return
        self.vz -= 22.0 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.z += self.vz * dt
        if self.z <= 0.0:
            self.z = 0.0
            if abs(self.vz) > 3.0:
                self.vz = -self.vz * 0.3
                self.vx *= 0.5
                self.vy *= 0.5
            else:
                self.vz = 0.0
                self.vx = self.vy = 0.0
                self.node.setP(90)
        else:
            self.node.setP(self.node.getP() + self.spin * dt)
        self.node.setPos(self.x, self.y, self.z)

    def sync(self):
        self.node.setPos(self.x, self.y, self.z)

    def destroy(self):
        self.node.removeNode()
