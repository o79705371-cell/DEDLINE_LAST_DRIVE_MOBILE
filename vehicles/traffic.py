"""Гражданский трафик: движение по полосам, дистанция, обгоны, перестроения."""
import math
import random

import config
from engine.physics import SPECS
from vehicles.car import Car

PALETTE = [
    ("silver", (0.60, 0.62, 0.66)), ("graphite", (0.16, 0.17, 0.19)),
    ("black", (0.05, 0.05, 0.06)), ("navy", (0.08, 0.14, 0.34)),
    ("forest", (0.08, 0.28, 0.16)), ("burgundy", (0.38, 0.06, 0.12)),
    ("sand", (0.66, 0.58, 0.40)), ("orange", (0.85, 0.40, 0.08)),
    ("teal", (0.10, 0.42, 0.46)), ("blue", (0.15, 0.30, 0.72)),
    ("red", (0.70, 0.10, 0.10)), ("grey", (0.38, 0.39, 0.42)),
]
KINDS = [("sedan", 35), ("hatch", 25), ("suv", 20), ("van", 8), ("taxi", 7), ("sport", 5)]

B_COMFORT = 4.5       # комфортное замедление, м/с^2
TAU = 1.0             # желаемый интервал, с
WALL_Y = config.CITY_HALF_LENGTH - 6.0


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class TrafficCar(Car):
    def __init__(self, parent, kind, color, taxi, index):
        super().__init__(parent, kind, color, taxi=taxi, name="traffic%d" % index)
        self.active = False
        self.direction = 1
        self.lane = 1
        self.pref = 1
        self.lane_x = 0.0
        self.v0 = 16.0
        self.kin = False
        self.kin_speed = 0.0
        self.gap = 999.0
        self.lead_v = 0.0
        self.think_t = 0.0
        self.change_cd = 0.0
        self.bad_t = 0.0
        self.still_t = 0.0
        self.off_t = 0.0


class TrafficManager:
    MAX = 30

    def __init__(self, parent, rng=None):
        self.rng = rng or random.Random(7)
        self.count = 0
        self.cars = []
        kinds = [k for k, w in KINDS for _ in range(w)]
        for i in range(self.MAX):
            kind = self.rng.choice(kinds)
            taxi = kind == "taxi"
            if taxi:
                kind, col = "sedan", (0.93, 0.74, 0.10)
            else:
                col = self.rng.choice(PALETTE)[1]
            c = TrafficCar(parent, kind, col, taxi, i)
            c.set_visible(False)
            self.cars.append(c)

    # ---------------------------------------------------------------- спавн
    def _clear(self, me, lx, y):
        for o in self.cars:
            if o is not me and o.active and abs(o.dyn.y - y) < 32 and abs(o.dyn.x - lx) < 3.2:
                return False
        return True

    def _deactivate(self, c):
        c.active = False
        c.set_visible(False)

    def _spawn(self, c, pd, initial=False):
        rng = self.rng
        for _ in range(30):
            direction = rng.choice((1, -1))
            lane = rng.choice((0, 1, 1, 2, 2))
            if initial:
                dy = rng.uniform(-700, 700)
                if abs(dy) < 150:
                    continue
            else:
                dy = rng.choice((-1, 1)) * rng.uniform(260, 520)
            y = _clamp(pd.y + dy, -760.0, 760.0)
            lx = config.lane_center(direction, lane)
            if math.hypot(pd.x - lx, y - pd.y) < 200.0 or not self._clear(c, lx, y):
                continue
            c.direction, c.lane, c.lane_x = direction, lane, lx
            c.v0 = rng.uniform(12.0, 20.0) * (0.85 if c.kind == "van" else 1.0)
            c.pref = 2 if c.v0 < 14.5 else (1 if rng.random() < 0.8 else 0)
            h = 0.0 if direction > 0 else math.pi
            speed = c.v0 * 0.9
            c.dyn.reset(lx, y, h, speed)
            c.dyn.repair()
            c.kin = True
            c.kin_speed = speed
            c.gap, c.lead_v, c.change_cd = 999.0, 0.0, rng.uniform(0, 4)
            c.bad_t = c.still_t = c.off_t = 0.0
            c.active = True
            c.set_visible(True)
            c.sync()
            return True
        self._deactivate(c)
        return False

    def set_count(self, n, player):
        self.count = max(0, min(self.MAX, int(n)))
        for i, c in enumerate(self.cars):
            if i >= self.count and c.active:
                self._deactivate(c)
            elif i < self.count and not c.active:
                self._spawn(c, player.dyn, initial=True)

    def clear_around(self, x, y, radius):
        """Убирает машины рядом с точкой (после возрождения игрока)."""
        for c in self.cars:
            if c.active and math.hypot(c.dyn.x - x, c.dyn.y - y) < radius:
                self._deactivate(c)

    def destroy(self):
        for c in self.cars:
            c.destroy()
        self.cars = []

    # ---------------------------------------------------------------- ИИ
    def _lane_free(self, c, idx, others):
        xt = config.lane_center(c.direction, idx)
        d = c.dyn
        me_v = d.forward_speed
        for o in others:
            if o is c:
                continue
            od = o.dyn
            if abs(od.x - xt) > 2.5:
                continue
            s = (od.y - d.y) * c.direction
            vr = od.vy * c.direction - me_v
            if -(12.0 + max(0.0, vr) * 2.2) < s < 20.0 + max(0.0, -vr) * 1.5:
                return False
        return True

    def _think(self, c, others):
        d = c.dyn
        fx, fy = d.forward
        gap, lead_v = 999.0, 0.0
        for o in others:
            if o is c:
                continue
            od = o.dyn
            s = (od.x - d.x) * fx + (od.y - d.y) * fy
            if s <= 0.0 or s > 70.0:
                continue
            if abs(od.x - d.x) > 2.1 and abs(od.x - c.lane_x) > 2.1:
                continue
            g = s - d.hl - od.hl
            if g < gap:
                gap, lead_v = g, od.vx * fx + od.vy * fy
        wall = (WALL_Y - d.y if c.direction > 0 else d.y + WALL_Y) - d.hl
        if wall < gap and wall < 90.0:
            gap, lead_v = wall, 0.0
        c.gap, c.lead_v = gap, lead_v
        c.change_cd -= 0.14
        if c.change_cd > 0.0:
            return
        closing = max(0.0, d.forward_speed - lead_v)
        blocked = gap < 30.0 + 2.6 * closing and lead_v < c.v0 - 2.5 and gap < wall
        if blocked:
            if c.lane > 0 and self._lane_free(c, c.lane - 1, others):
                c.lane -= 1
                c.change_cd = 5.0
            elif c.lane < config.LANES_PER_DIR - 1 and gap < 12.0 + 1.8 * closing and \
                    self._lane_free(c, c.lane + 1, others):
                c.lane += 1
                c.change_cd = 4.0
        elif c.lane < c.pref and (gap > 60.0) and self._lane_free(c, c.lane + 1, others):
            c.lane += 1
            c.change_cd = 6.0
        elif c.lane > c.pref and gap > 60.0 and self._lane_free(c, c.lane - 1, others):
            c.lane -= 1
            c.change_cd = 6.0

    @staticmethod
    def _desired_speed(c):
        v = c.v0
        if c.gap < 150.0:
            bt = B_COMFORT * TAU
            safe = -bt + math.sqrt(bt * bt + max(0.0, c.lead_v) ** 2 +
                                   2.0 * B_COMFORT * max(0.0, c.gap - 3.0))
            v = min(v, safe)
        return max(0.0, v)

    def _control(self, c, v_des):
        d = c.dyn
        u = d.forward_speed
        err = v_des - u
        if err > 0.0:
            throttle, brake = min(0.6, err * 0.5), 0.0
        else:
            throttle, brake = 0.0, min(1.0, -err * 0.4)
        if v_des < 0.5 and u < 1.0:
            throttle, brake = 0.0, 0.6
        fx, fy = d.forward
        lx, ly = d.left
        look = 6.0 + 0.55 * abs(u)
        tx, ty = c.lane_x - d.x, c.direction * look
        fwd, lat = tx * fx + ty * fy, tx * lx + ty * ly
        alpha = math.atan2(lat, fwd)
        dist = math.hypot(tx, ty)
        delta = math.atan(2.0 * d.spec.wheelbase * math.sin(alpha) / max(dist, 1.0))
        steer = _clamp(delta / max(d.max_steer_now(u), 1e-3), -1.0, 1.0)
        d.set_controls(throttle, brake, steer, 0.0)

    def _kin_step(self, c, v_des, dt):
        c.kin_speed += _clamp(v_des - c.kin_speed, -B_COMFORT * dt, 2.5 * dt)
        d = c.dyn
        y = d.y + c.direction * c.kin_speed * dt
        d.set_kinematic(c.lane_x, y, 0.0 if c.direction > 0 else math.pi, c.kin_speed)

    def _to_dynamic(self, c):
        c.kin = False
        c.dyn.auto_gear()

    def _to_kin(self, c):
        d = c.dyn
        c.kin = True
        c.kin_speed = max(0.0, d.forward_speed)

    def _on_lane(self, c):
        d = c.dyn
        want = 0.0 if c.direction > 0 else math.pi
        err = (d.h - want + math.pi) % (2 * math.pi) - math.pi
        return abs(d.x - c.lane_x) < 0.6 and abs(err) < 0.12 and d.damage_total < 0.3

    def _needs_recycle(self, c, dist, dt):
        d = c.dyn
        if dist > 480.0:
            return True
        if dist > 100.0 and ((c.direction > 0 and d.y > 735.0) or (c.direction < 0 and d.y < -735.0)):
            return True
        if c.kin:
            return False
        want = 0.0 if c.direction > 0 else math.pi
        err = abs((d.h - want + math.pi) % (2 * math.pi) - math.pi)
        c.off_t = c.off_t + dt if abs(d.x) > 16.0 else 0.0
        c.bad_t = c.bad_t + dt if err > 1.2 else 0.0
        c.still_t = c.still_t + dt if (d.speed < 0.4 and c.gap > 12.0) else 0.0
        return c.off_t > 3.0 or c.bad_t > 4.0 or c.still_t > 25.0

    # ---------------------------------------------------------------- кадр
    def update(self, dt, player):
        pd = player.dyn
        actives = [c for c in self.cars if c.active]
        everyone = actives + [player]
        for c in actives:
            d = c.dyn
            dist = math.hypot(d.x - pd.x, d.y - pd.y)
            c.think_t -= dt
            if c.think_t <= 0.0:
                c.think_t = 0.12 + self.rng.random() * 0.05
                self._think(c, everyone)
            tx = config.lane_center(c.direction, c.lane)
            c.lane_x += _clamp(tx - c.lane_x, -2.1 * dt, 2.1 * dt)
            if c.kin and dist < 190.0:
                self._to_dynamic(c)
            elif not c.kin and dist > 230.0 and self._on_lane(c):
                self._to_kin(c)
            v_des = self._desired_speed(c)
            if c.kin:
                self._kin_step(c, v_des, dt)
            else:
                self._control(c, v_des)
            if self._needs_recycle(c, dist, dt):
                self._spawn(c, pd)
        if len(actives) < self.count:
            for c in self.cars[:self.count]:
                if not c.active:
                    self._spawn(c, pd)
                    break

    def dynamic_bodies(self):
        return [c.dyn for c in self.cars if c.active and not c.kin]

    def sync(self):
        for c in self.cars:
            if c.active:
                c.sync()
