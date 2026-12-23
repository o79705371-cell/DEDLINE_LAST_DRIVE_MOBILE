"""Игровой мир: город, освещение, игрок, трафик, физика и столкновения."""
import math
import random

from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData,
                          GeomVertexFormat, GeomVertexWriter, OmniBoundingVolume,
                          TransparencyAttrib)

import config
from city.buildings import BuildingGenerator
from city.environment import Environment
from city.roads import RoadNetwork
from engine.lighting import Lighting
from engine.textures import TextureLibrary
from systems.collisions import CollisionWorld
from vehicles.player import PlayerCar
from vehicles.traffic import TrafficManager


class SkidMarks:
    """Следы шин: кольцевой буфер из динамических четырёхугольников."""

    def __init__(self, parent, capacity=700):
        self.capacity = capacity
        self.idx = 0
        self.last = [None] * 4
        self.vdata = GeomVertexData("skids", GeomVertexFormat.getV3c4(), Geom.UHDynamic)
        self.vdata.setNumRows(capacity * 4)
        prim = GeomTriangles(Geom.UHDynamic)
        for i in range(capacity):
            b = i * 4
            prim.addVertices(b, b + 1, b + 2)
            prim.addVertices(b, b + 2, b + 3)
        geom = Geom(self.vdata)
        geom.addPrimitive(prim)
        node = GeomNode("skidmarks")
        node.addGeom(geom)
        self.np = parent.attachNewNode(node)
        self.np.setTransparency(TransparencyAttrib.MAlpha)
        self.np.setDepthOffset(2)
        self.np.setLightOff()
        self.np.setShaderOff()
        self.np.setBin("fixed", 5)
        self.np.setDepthWrite(False)
        self.np.setTwoSided(True)
        self.np.node().setBounds(OmniBoundingVolume())
        self.np.node().setFinal(True)

    def add(self, wheel, x, y, intensity):
        last = self.last[wheel]
        if intensity < 0.15:
            self.last[wheel] = None
            return
        if last is None:
            self.last[wheel] = (x, y)
            return
        dx, dy = x - last[0], y - last[1]
        ln = math.hypot(dx, dy)
        if ln < 0.2:
            return
        if ln > 3.0:
            self.last[wheel] = (x, y)
            return
        nx, ny = -dy / ln * 0.14, dx / ln * 0.14
        row = (self.idx % self.capacity) * 4
        self.idx += 1
        vw = GeomVertexWriter(self.vdata, "vertex")
        cw = GeomVertexWriter(self.vdata, "color")
        vw.setRow(row)
        cw.setRow(row)
        a = min(0.65, 0.25 + 0.45 * intensity)
        for (px, py) in ((last[0] - nx, last[1] - ny), (last[0] + nx, last[1] + ny),
                         (x + nx, y + ny), (x - nx, y - ny)):
            vw.addData3f(px, py, 0.02)
            cw.addData4f(0.02, 0.02, 0.02, a)
        self.last[wheel] = (x, y)

    def clear(self):
        vw = GeomVertexWriter(self.vdata, "vertex")
        for i in range(self.capacity * 4):
            vw.setRow(i)
            vw.setData3f(0, 0, -50)
        self.idx = 0
        self.last = [None] * 4

    def destroy(self):
        self.np.removeNode()


class GameWorld:
    def __init__(self, base, settings, progress=None):
        self.base = base
        self.settings = settings
        self.progress = progress or (lambda text, frac: None)
        self.root = base.render.attachNewNode("world")
        self.col = CollisionWorld()
        self.time = 0.0
        self.acc = 0.0
        self.hits = 0
        self.top_speed = 0.0
        self.distance = 0.0
        self.last_hit_time = -10.0
        rng = random.Random(21)

        self.progress("Генерация текстур…", 0.05)
        self.textures = TextureLibrary()
        for name in ("avenue", "street", "sidewalk", "grass", "foliage", "roof_gravel", "roof_tile"):
            self.textures.get(name)
        for i in range(6):
            self.textures.get("facade%d" % i)
        for i in range(4):
            self.textures.get("shop%d" % i)

        self.progress("Дороги…", 0.25)
        self.roads = RoadNetwork(self.root, self.textures)
        self.roads.build()

        self.progress("Здания…", 0.4)
        self.buildings = BuildingGenerator(self.root, self.textures, self.col)
        self.buildings.generate()

        self.progress("Деревья, фонари, парки…", 0.65)
        self.env = Environment(self.root, self.textures, self.col, self.roads, self.buildings)
        self.env.build()

        self.progress("Освещение и небо…", 0.8)
        self.lighting = Lighting(base, self.root)
        self.lighting.apply(settings)

        self.progress("Автомобили…", 0.88)
        self.player = PlayerCar(self.root)
        self.spawn_player()
        self.skid = SkidMarks(self.root)
        self.traffic = TrafficManager(self.root, rng)
        self.traffic.set_count(settings["traffic"], self.player)
        self.player.sync()
        self.progress("Готово", 1.0)

    # ------------------------------------------------------------ игрок
    def spawn_player(self):
        x = config.lane_center(1, 1)
        self.player.respawn(x, -40.0, 0.0)

    def respawn_player(self):
        """Клавиша R: ставит машину на ближайшую полосу проспекта."""
        d = self.player.dyn
        y = max(-config.CITY_HALF_LENGTH + 30, min(config.CITY_HALF_LENGTH - 30, d.y))
        for sy in config.STREET_Y:       # не появляться на перекрёстке
            if abs(y - sy) < 16:
                y = sy - 20
        direction = 1 if math.cos(d.h) >= 0 else -1
        lane = 1
        x = config.lane_center(direction, lane)
        h = 0.0 if direction > 0 else math.pi
        self.player.respawn(x, y, h)
        self.traffic.clear_around(x, y, 45.0)
        self.skid.clear()

    # ------------------------------------------------------------ обновление
    def update(self, dt):
        self.time += dt
        self.acc += min(dt, config.MAX_FRAME_DT)
        pl = self.player
        self.traffic.update(dt, pl)
        steps = 0
        while self.acc >= config.PHYS_DT and steps < 8:
            pl.dyn.step(config.PHYS_DT)
            bodies = [pl.dyn]
            for b in self.traffic.dynamic_bodies():
                b.step(config.PHYS_DT)
                bodies.append(b)
            events = self.col.step(bodies)
            for A, B, sev in events:
                if A is pl.dyn or B is pl.dyn:
                    if sev > 2.0 and self.time - self.last_hit_time > 0.4:
                        self.hits += 1
                        self.last_hit_time = self.time
            self.acc -= config.PHYS_DT
            steps += 1
        if steps == 8:
            self.acc = 0.0
        d = pl.dyn
        self.top_speed = max(self.top_speed, d.speed_kmh)
        self.distance = d.distance
        pl.sync()
        self.traffic.sync()
        self._skid(d)
        self.lighting.update((d.x, d.y, 0.0), self.base.camera.getPos(self.base.render), dt)

    def _skid(self, d):
        sp = d.spec
        fx, fy = d.forward
        lx, ly = d.left
        half = 0.78
        for i, sgn in enumerate((1, -1)):          # левое/правое заднее колесо
            wx = d.x - fx * sp.b + lx * half * sgn
            wy = d.y - fy * sp.b + ly * half * sgn
            self.skid.add(i, wx, wy, d.skid)

    def stats(self):
        return dict(top_speed=self.top_speed, distance=self.distance, hits=self.hits,
                    time=self.time)

    def apply_settings(self):
        """Применяет графические настройки без перезапуска мира."""
        s = self.settings
        self.lighting.apply(s)
        self.traffic.set_count(s["traffic"], self.player)

    def destroy(self):
        self.traffic.destroy()
        self.player.destroy()
        self.skid.destroy()
        self.lighting.destroy()
        self.root.removeNode()
