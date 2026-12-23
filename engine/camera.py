"""Камера: от третьего лица (с коллизиями) и из салона."""
import math

from panda3d.core import Vec3


def _angle_lerp(a, b, t):
    d = (b - a + math.pi) % (2 * math.pi) - math.pi
    return a + d * t


class CameraController:
    CHASE, COCKPIT = 0, 1

    def __init__(self, base, collisions, settings):
        self.base = base
        self.col = collisions
        self.settings = settings
        self.mode = self.CHASE
        self.distance = 7.5
        self.yaw = 0.0               # абсолютный курс камеры, рад
        self.m_yaw = 0.0             # смещение мышью
        self.m_pitch = 0.0
        self.idle = 10.0
        self.pos = Vec3(0, 0, 3)
        self._fov = settings["fov"]
        self.car = None

    # ------------------------------------------------------------
    def attach(self, car):
        self.car = car
        self.reset()

    def reset(self):
        d = self.car.dyn
        self.yaw = d.h
        self.m_yaw = self.m_pitch = 0.0
        fx, fy = d.forward
        self.pos = Vec3(d.x - fx * self.distance, d.y - fy * self.distance, 3.0)
        if self.mode == self.COCKPIT:
            self._enter_cockpit()

    def toggle(self):
        if self.mode == self.CHASE:
            self.mode = self.COCKPIT
            self._enter_cockpit()
        else:
            self.mode = self.CHASE
            self.base.camera.reparentTo(self.base.render)
            self.reset()
        self.m_yaw = self.m_pitch = 0.0

    def _enter_cockpit(self):
        cam = self.base.camera
        cam.reparentTo(self.car.chassis)
        cam.setPos(*self.car.eye)
        cam.setHpr(0, 0, 0)

    def zoom(self, delta):
        self.distance = max(4.0, min(18.0, self.distance + delta))

    def add_mouse(self, dx, dy):
        if dx == 0 and dy == 0:
            return
        sens = self.settings["mouse_sensitivity"]
        self.m_yaw -= math.radians(dx * sens)
        inv = -1.0 if self.settings["invert_y"] else 1.0
        delta = math.radians(dy * sens) * inv
        if self.mode == self.COCKPIT:
            self.m_pitch -= delta        # мышь вверх — взгляд вверх
        else:
            self.m_pitch += delta        # мышь вниз — камера выше
        lim = 1.9 if self.mode == self.COCKPIT else math.pi
        self.m_yaw = max(-lim, min(lim, self.m_yaw)) if self.mode == self.COCKPIT else \
            (self.m_yaw + math.pi) % (2 * math.pi) - math.pi
        self.m_pitch = max(-0.55, min(1.1, self.m_pitch)) if self.mode == self.CHASE \
            else max(-0.6, min(0.6, self.m_pitch))
        self.idle = 0.0

    # ------------------------------------------------------------
    def update(self, dt):
        d = self.car.dyn
        self.idle += dt
        if self.idle > 2.0:
            k = math.exp(-2.2 * dt)
            self.m_yaw *= k
            self.m_pitch *= k
        speed = d.speed
        lens = self.base.camLens
        if self.mode == self.COCKPIT:
            self.base.camera.setHpr(math.degrees(self.m_yaw), math.degrees(self.m_pitch), 0)
            fov = self.settings["fov"] + 8 + min(8.0, speed * 0.08)
            self._fov += (fov - self._fov) * min(1.0, dt * 4)
            lens.setFov(self._fov)
            self.pos = self.base.camera.getPos(self.base.render)
            return
        # --- вид от третьего лица
        target_yaw = d.h
        if speed > 3.0 and d.forward_speed > 0:
            vel_yaw = math.atan2(-d.vx, d.vy)
            w = min(1.0, (speed - 3.0) / 10.0) * 0.55
            target_yaw = _angle_lerp(d.h, vel_yaw, w)
        self.yaw = _angle_lerp(self.yaw, target_yaw, 1.0 - math.exp(-3.2 * dt))
        yaw = self.yaw + self.m_yaw
        pitch = 0.20 + self.m_pitch
        dist = self.distance + min(2.5, speed * 0.03)
        fx, fy = -math.sin(yaw), math.cos(yaw)
        tx, ty, tz = d.x, d.y, 1.25
        want = Vec3(tx - fx * dist * math.cos(pitch), ty - fy * dist * math.cos(pitch),
                    tz + 0.8 + dist * math.sin(pitch))
        want.z = max(0.7, want.z)
        want = self._collide((tx, ty, tz), want)
        k = 1.0 - math.exp(-9.0 * dt)
        self.pos += (want - self.pos) * k
        self.pos = self._collide((tx, ty, tz), self.pos)
        self.pos.z = max(0.6, self.pos.z)
        cam = self.base.camera
        cam.setPos(self.pos)
        ax, ay = d.forward
        cam.lookAt(tx + ax * 2.0, ty + ay * 2.0, 1.1)
        fov = self.settings["fov"] + min(14.0, speed * 0.14)
        self._fov += (fov - self._fov) * min(1.0, dt * 4)
        lens.setFov(self._fov)

    def _collide(self, origin, p):
        """Укорачивает луч от машины к камере, если он упирается в здание."""
        t = self.col.raycast(origin, (p[0], p[1], p[2]), kinds=("building",))
        if t is None:
            return Vec3(p[0], p[1], p[2])
        t = max(0.12, t - 0.06)
        return Vec3(origin[0] + (p[0] - origin[0]) * t, origin[1] + (p[1] - origin[1]) * t,
                    origin[2] + (p[2] - origin[2]) * t)

    def focus_point(self):
        d = self.car.dyn
        return (d.x, d.y, 0.0)
