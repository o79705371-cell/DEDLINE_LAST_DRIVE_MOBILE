"""DEADLINE: LAST DRIVE — мир заезда: шоссе, препятствия, заражённые, топливо, ускоритель, турель."""
import copy
import math
import random
from pathlib import Path

from panda3d.core import (AmbientLight, DirectionalLight, Filename, Fog, PerspectiveLens, Spotlight,
                          Vec3, Vec4)

from engine.effects import FX
from engine.enemies import Zombie
from engine.meshutil import MeshBuilder
from engine.scenery import CHUNK, ChunkBuilder
import config
from systems.collisions import CollisionWorld
from systems.progression import (CARS, DIFFICULTY, FUEL_PER_M, LEVELS, car_levels, compute_stats, level_length_m,
                                 level_name, zombie_name)
from vehicles.bodykits import BodyKit
from vehicles.player import PlayerCar
from vehicles.visuals import Visuals

AHEAD = 4                  # сколько чанков строить впереди
PICKUPS = ("ammo", "repair")
LANES = (-5.6, -1.9, 1.9, 5.6)

# size (x, y, z), цвет, урон, множитель скорости после удара, деньги
OBS = {
    "wreck":      dict(size=(2.4, 4.8, 1.45), color=(0.16, 0.17, 0.18), dmg=14, slow=0.55, money=15),
    "barrier":    dict(size=(3.4, 1.0, 1.0), color=(0.46, 0.46, 0.43), dmg=18, slow=0.40, money=10),
    "barrel":     dict(size=(1.0, 1.0, 1.3), color=(0.62, 0.20, 0.06), dmg=6, slow=0.92, money=25, boom=1.0),
    "fuelbarrel": dict(size=(1.1, 1.1, 1.4), color=(0.75, 0.08, 0.05), dmg=10, slow=0.9, money=40, boom=1.7),
    "crate":      dict(size=(1.8, 1.8, 1.5), color=(0.45, 0.32, 0.18), dmg=5, slow=0.85, money=12),
    "spikes":     dict(size=(4.2, 1.2, 0.16), color=(0.30, 0.31, 0.33), dmg=6, slow=0.85, money=15),
    "fire":       dict(size=(3.0, 3.0, 0.30), color=(0.08, 0.05, 0.04), dmg=9, slow=0.95, money=0),
    "ramp":       dict(size=(3.8, 6.0, 1.1), color=(0.38, 0.38, 0.40), dmg=0, slow=1.0, money=0),
    "ammo":       dict(size=(0.8, 0.6, 0.5), color=(0.95, 0.80, 0.15), dmg=0, slow=1, money=0),
    "repair":     dict(size=(0.8, 0.8, 0.6), color=(0.90, 0.90, 0.95), dmg=0, slow=1, money=0),
}
TRIGGER = {"walker": 48, "runner": 75, "brute": 58, "bloater": 48, "spitter": 60,
           "crawler": 55, "soldier": 60, "screamer": 70, "burner": 60}
SIDE_LIMIT = {"tunnel": 9.8, "bridge": 8.0}


def _box(parent, name, pos, size, color, lit=True):
    mb = MeshBuilder()
    mb.box(-size[0] / 2, -size[1] / 2, -size[2] / 2, size[0] / 2, size[1] / 2, size[2] / 2,
           (color[0], color[1], color[2], 1.0))
    n = parent.attachNewNode(mb.to_geomnode(name))
    n.setPos(*pos)
    if not lit:
        n.setLightOff()
    return n


def _ramp_node(parent, w, l, h):
    mb = MeshBuilder()
    c = (0.38, 0.38, 0.40, 1)
    hw, hl = w / 2, l / 2
    mb.poly([(-hw, -hl, 0), (hw, -hl, 0), (hw, hl, h), (-hw, hl, h)], c, outward=(0, -1, 1))
    mb.poly([(-hw, hl, 0), (hw, hl, 0), (hw, hl, h), (-hw, hl, h)], (0.25, 0.25, 0.27, 1), outward=(0, 1, 0))
    mb.poly([(hw, -hl, 0), (hw, hl, 0), (hw, hl, h)], (0.30, 0.30, 0.32, 1), outward=(1, 0, 0))
    mb.poly([(-hw, -hl, 0), (-hw, hl, 0), (-hw, hl, h)], (0.30, 0.30, 0.32, 1), outward=(-1, 0, 0))
    for sx in (-1, 1):        # жёлтые полосы
        mb.poly([(sx * hw * 0.9 - 0.08, -hl, 0.02), (sx * hw * 0.9 + 0.08, -hl, 0.02),
                 (sx * hw * 0.9 + 0.08, hl, h + 0.02), (sx * hw * 0.9 - 0.08, hl, h + 0.02)],
                (0.9, 0.75, 0.1, 1), outward=(0, -1, 1))
    return parent.attachNewNode(mb.to_geomnode("ramp"))


class HighwayScene:
    def __init__(self):
        self.map_rects = [(-9, -100000, 9, 100000, (.18, .19, .20))]


class EmptyBuildings:
    footprints = []


class _NoSkid:
    def clear(self): pass
    def destroy(self): pass
    def add(self, *a): pass


class SurvivalWorld:
    ramp_pitch = 0.0
    aim_deg = 0.0

    def __init__(self, base, settings, progress, level_idx, car_idx, audio=None):
        self.base, self.settings, self.audio = base, settings, audio
        self.progress = progress or (lambda *_: None)
        self.level_idx, self.car_idx = level_idx, car_idx
        self.level = LEVELS[level_idx]
        self.length = level_length_m(level_idx)
        self.xlim = SIDE_LIMIT.get(self.level["biome"], 18.0)
        self.diff = DIFFICULTY.get(settings.get("difficulty", "normal"), DIFFICULTY["normal"])
        career = settings.setdefault("career", {})
        self.lv = car_levels(career, car_idx)
        self.stats = compute_stats(car_idx, self.lv, level_idx, self.diff["fuel"])
        self.rng = random.Random(level_idx * 7919 + 13)       # одинаковая трасса при каждой попытке
        self.fxrng = random.Random()
        self.root = base.render.attachNewNode("deadline_world")
        self.col = CollisionWorld()
        self.roads, self.buildings = HighwayScene(), EmptyBuildings()
        self.skid = _NoSkid()
        # состояние заезда
        self.mode = "driving"                 # driving / dying / finish / over
        self.time = 0.0
        self.hits = 0
        self.top_speed = 0.0
        self.distance = 0.0
        self.kills = 0
        self.destroyed = 0
        self.income = dict(distance=0, kills=0, obstacles=0, airtime=0, pickups=0, bonus=0)
        self.hp = self.max_hp = self.stats["hp"]
        self.fuel = self.tank = self.stats["tank"]
        self.boost = self.boost_cap = float(self.stats["boost_cap"])
        self.boost_idle = 0.0
        self.boosting = False
        self.input_boost = False
        self.ammo = self.max_ammo = self.stats["ammo"]
        self.turret_cd = 0.0
        self.turret_flash = 0.0
        self.engine_dead = False
        self.combo = 0
        self.combo_t = 0.0
        self.shake = 0.0
        self.popups = []
        self.result = None
        self.danger = 0.0
        self.z = 0.0
        self.vz = 0.0
        self.air_t = 0.0
        self.respawn_cd = 0.0
        self.stuck_t = 0.0
        self.dying_t = 0.0
        self.swarm_left = 0
        self.swarm_t = 0.0
        self.finish_t = 0.0
        self.eaters = 0
        self.burn_t = 0.0
        self.driver = None
        self.finish_phase = 0
        self.phase_t = 0.0
        self._ammo_warned = False
        self._fuel_warned = False
        self.last_fx_flame = 0.0
        self.obstacles, self.zombies, self.shots = [], [], []
        self.chunks, self.chunk_fires = {}, {}
        self.next_pattern_y = 70.0
        self.next_ammo_y = 420.0
        self.next_repair_y = 620.0
        self.story_text = level_name(level_idx).upper()
        self.progress(config.T("Прокладка шоссе…"), .15)
        self.fx = FX(base, self.root, self.fxrng)
        self.chunker = ChunkBuilder(level_idx * 31 + 5, self.length, self.level["fog"], self.level["biome"])
        self._lighting()
        self.progress(config.T("Освещение…"), .5)
        car = CARS[car_idx]
        self.player = PlayerCar(self.root, car["kind"], car["color"])
        d = self.player.dyn
        d.spec = copy.copy(d.spec)
        d.spec.torque *= self.stats["torque_mul"]
        d.spec.mu *= self.stats["grip"]
        self.player.respawn(0, 0, 0)
        self.kit = BodyKit(self.player, car.get("kit"))
        self.vis = Visuals(self.player)
        self.vis.rebuild(self.lv)
        self._headlights()
        self.traffic = type("T", (), {"cars": self.zombies, "update": lambda *a: None, "sync": lambda *a: None,
                                       "dynamic_bodies": lambda s: [], "destroy": lambda s: None,
                                       "set_count": lambda *a: None})()
        self.progress(config.T("Подготовка заражённого шоссе…"), .8)
        self.sounds = {}
        sdir = Path(__file__).resolve().parents[1] / "assets" / "sounds"
        for key, fn in (("blast", "explosion.wav"), ("hit", "impact.wav"), ("zombie", "zombie.wav"),
                        ("fire", "fire.wav")):
            try:
                self.sounds[key] = base.loader.loadSfx(Filename.fromOsSpecific(str(sdir / fn)))
            except Exception:
                pass
        self._stream(0.0)
        while self.next_pattern_y < 260:
            self._spawn_pattern(self.next_pattern_y)
            self.next_pattern_y += self.rng.uniform(34, 62) / self.level["density"]
        self.player.sync()
        self.progress(config.T("Готово"), 1.0)

    # ------------------------------------------------------------ свет и туман
    def _lighting(self):
        fog = self.level["fog"]
        tod = self.settings.get("time_of_day", "night")
        k = {"dusk": 1.7, "night": 1.0, "dawn": 2.0}.get(tod, 1.0)
        amb = AmbientLight("ambient")
        amb.setColor(Vec4(min(.6, .10 * k + fog[0]), min(.6, .12 * k + fog[1]), min(.7, .20 * k + fog[2]), 1))
        self.root.setLight(self.root.attachNewNode(amb))
        moon = DirectionalLight("moon")
        moon.setColor(Vec4(.20 * k, .24 * k, .38 * k, 1))
        mn = self.root.attachNewNode(moon)
        mn.setHpr(30, -50, 0)
        self.root.setLight(mn)
        f = Fog("night_fog")
        f.setColor(fog[0] * k * 0.8, fog[1] * k * 0.8, fog[2] * k * 0.9)
        f.setExpDensity(0.0105 / max(0.7, k * 0.7))
        self.root.setFog(f)
        self.base.setBackgroundColor(fog[0] * k, fog[1] * k, fog[2] * k * 1.1)
        self.fx.attach_light(self.root)

    def _headlights(self):
        lvl = self.lv["lights"]
        sp = Spotlight("headlights")
        lens = PerspectiveLens()
        lens.setFov(64)
        lens.setNearFar(0.6, 70 + 12 * lvl)
        sp.setLens(lens)
        sp.setColor(Vec4(1.2 + 0.1 * lvl, 1.15 + 0.1 * lvl, 0.95 + 0.05 * lvl, 1))
        sp.setExponent(8)
        sp.setAttenuation(Vec3(1, 0.003, 0.0004))
        self.hl_np = self.player.chassis.attachNewNode(sp)
        self.hl_np.setPos(0, 2.0, 0.9)
        self.hl_np.setP(-5)
        self.root.setLight(self.hl_np)

    # ------------------------------------------------------------ чанки
    def _stream(self, y):
        ci = int(y // CHUNK)
        for i in range(max(0, ci - 1), ci + AHEAD + 1):
            if i not in self.chunks and i * CHUNK <= self.length + 200:
                node, fires = self.chunker.build(self.root, i)
                self.chunks[i] = node
                self.chunk_fires[i] = fires
        for i in list(self.chunks):
            if i < ci - 2:
                self.chunks.pop(i).removeNode()
                self.chunk_fires.pop(i, None)

    # ------------------------------------------------------------ создание сущностей
    def _add_obs(self, kind, x, y):
        sp = OBS[kind]
        sx, sy, sz = sp["size"]
        if kind == "ramp":
            node = _ramp_node(self.root, sx, sy, sz)
            node.setPos(x, y, 0)
        elif kind in PICKUPS:
            node = _box(self.root, kind, (x, y, 0.9), (sx, sy, sz), sp["color"], lit=False)
            if kind == "repair":
                _box(node, "cross", (0, 0, 0), (sx * 0.3, sy * 1.05, sz * 1.05), (0.9, 0.1, 0.1), lit=False)
        else:
            node = _box(self.root, kind, (x, y, sz / 2), (sx, sy, sz), sp["color"])
            if kind == "wreck":
                _box(node, "cab", (0, -0.2, 0.7), (0.8, 0.45, 0.45), (0.11, 0.12, 0.13))
        o = dict(kind=kind, x=x, y=y, node=node, hit=False, cd=0.0, sx=sx, sy=sy, sz=sz, t=self.fxrng.random() * 6)
        self.obstacles.append(o)
        return o

    def _add_zombie(self, kind, x, y):
        z = Zombie(self.root, kind, x, y, self.fxrng, hp_mul=1.0 + 0.05 * self.level_idx)
        self.zombies.append(z)
        return z

    def _pick_zombie(self, allow=None):
        table = self.level["zombies"]
        kinds = [k for k in table if (allow is None or k in allow)]
        if not kinds:
            kinds = list(table)
        return self.rng.choices(kinds, [table[k] for k in kinds])[0]

    # ------------------------------------------------------------ шаблоны препятствий
    def _prog(self, y):
        return max(0.0, min(1.0, y / self.length))

    def _spawn_pattern(self, y):
        r = self.rng
        p = self._prog(y)
        zmul = self.diff["zombie"]
        table = [("scatter", 3.0), ("wall", 2.0 + 3 * p), ("slalom", 2.0), ("ramp", 2.2),
                 ("horde", 2.0 + 3 * p * zmul), ("cache", 1.2), ("convoy", 1.0 + 1.5 * p)]
        if self.level_idx >= 1 or p > 0.35:
            table.append(("ambush", 1.0 + 2.5 * p * zmul))
        name = r.choices([t[0] for t in table], [t[1] for t in table])[0]
        getattr(self, "_pat_" + name)(y, p)

    def _lane(self):
        return LANES[self.rng.randrange(4)]

    def _junk(self, p):
        w = [("wreck", 3.0), ("crate", 3.0), ("barrel", 3.0), ("spikes", 1.2),
             ("barrier", 1.5 if p > 0.15 or self.level_idx > 0 else 0.0), ("fuelbarrel", 1.0)]
        return self.rng.choices([a for a, _ in w], [b for _, b in w])[0]

    def _zgroup(self, y, n, x0=None, spread=4.0, kinds=None):
        r = self.rng
        cx = r.uniform(-5, 5) if x0 is None else x0
        for _ in range(max(1, int(n))):
            k = self._pick_zombie(kinds)
            lim = min(14.0, self.xlim - 0.8)
            self._add_zombie(k, max(-lim, min(lim, cx + r.uniform(-spread, spread))), y + r.uniform(-6, 6))

    def _pat_scatter(self, y, p):
        r = self.rng
        lanes = list(range(4))
        r.shuffle(lanes)
        for i in range(r.choice((2, 3, 3, 4))):
            self._add_obs(self._junk(p), LANES[lanes[i % 4]] + r.uniform(-0.5, 0.5), y + r.uniform(0, 20))
        if r.random() < 0.55:
            self._zgroup(y + 10, 1 + 2 * self.diff["zombie"] * (0.5 + p))

    def _pat_wall(self, y, p):
        r = self.rng
        gap = r.randrange(4)
        for i in range(4):
            if i != gap:
                self._add_obs("barrier" if (p > 0.25 and r.random() < 0.4) else "wreck", LANES[i], y + r.uniform(-1, 1))
        for _ in range(r.randint(1, 2)):
            self._add_obs("barrel", LANES[gap] + r.choice((-0.8, 0.8)), y - r.uniform(6, 14))
        if r.random() < 0.7:
            self._zgroup(y + 14, 2 + 3 * p * self.diff["zombie"], LANES[gap], 2.5, ("runner", "walker"))

    def _pat_slalom(self, y, p):
        r = self.rng
        seq = r.choice(([0, 2], [3, 1], [0, 3], [1, 3]))
        for i in range(r.randint(4, 6)):
            a = seq[i % 2]
            self._add_obs("wreck", LANES[a], y + i * 13)
            self._add_obs("crate", LANES[(a + 1) % 4], y + i * 13 + r.uniform(-2, 2))
        if p > 0.4:
            self._zgroup(y + 30, 2, None, 5.0, ("runner",))

    def _pat_ramp(self, y, p):
        r = self.rng
        lane = r.randrange(4)
        self._add_obs("ramp", LANES[lane], y)
        gy = y + r.uniform(26, 36)
        for i in range(4):          # огненная/шипастая полоса, которую надо перелететь
            self._add_obs(r.choice(("fire", "fire", "spikes")), LANES[i], gy + r.uniform(-1, 1))
        self._add_obs("ammo", LANES[lane], gy + 2)
        if p > 0.3:
            self._zgroup(gy + 6, 3 + 3 * p, None, 5.0)

    def _pat_horde(self, y, p):
        r = self.rng
        n = r.randint(6, 11) * self.diff["zombie"] * (0.6 + p)
        cx = r.uniform(-4, 4)
        self._zgroup(y, n, cx, 5.5)
        for _ in range(r.randint(1, 2)):
            self._add_obs(r.choice(("barrel", "fuelbarrel")), cx + r.uniform(-3, 3), y + r.uniform(-6, 6))

    def _pat_cache(self, y, p):
        r = self.rng
        lane = r.randrange(4)
        for k in ("ammo",) + (("repair",) if p > 0.25 else ()):
            self._add_obs(k, LANES[lane] + r.uniform(-1, 1), y + r.uniform(0, 8))
        for i in range(4):
            if i != lane:
                self._add_obs("wreck", LANES[i], y - 4 + r.uniform(-1, 1))
        self._zgroup(y + 10, 2 + 3 * p * self.diff["zombie"], LANES[lane], 3.0)

    def _pat_convoy(self, y, p):
        r = self.rng
        for i in range(r.randint(3, 5)):
            self._add_obs("wreck", self._lane(), y + i * 15)
            self._add_obs("fire", self._lane(), y + i * 15 + r.uniform(4, 9))
        self._add_obs("fuelbarrel", self._lane(), y + 40)

    def _pat_ambush(self, y, p):
        r = self.rng
        nb = 1 + (1 if p > 0.5 and r.random() < 0.6 else 0) + (1 if self.level_idx >= 3 and r.random() < 0.5 else 0)
        for _ in range(nb):
            side = r.choice((-1, 1))
            self._add_zombie(self._pick_zombie(("brute", "bloater", "spitter", "soldier", "screamer", "burner") if p > 0.15 else ("runner",)),
                             side * min(r.uniform(9.5, 13), self.xlim - 0.8), y + r.uniform(-4, 8))
        for _ in range(int(r.randint(2, 4) * self.diff["zombie"])):
            self._add_zombie(self._pick_zombie(("runner", "walker")), r.choice((-1, 1)) * min(r.uniform(10, 15), self.xlim - 0.8),
                             y + r.uniform(-10, 10))

    def _spawn_supplies(self):
        y, r = self.next_pattern_y, self.rng
        if y > self.next_ammo_y and self.stats["turret"]:
            self._add_obs("ammo", self._lane(), y + 3)
            self.next_ammo_y = y + r.uniform(450, 750)
        if y > self.next_repair_y:
            self._add_obs("repair", self._lane(), y + 9)
            self.next_repair_y = y + r.uniform(800, 1300)

    # ------------------------------------------------------------ вспомогательное
    def _snd(self, key, vol=0.5):
        s = self.sounds.get(key)
        if s:
            s.setVolume(vol * float(self.settings.get("sfx_volume", 0.8)))
            s.play()

    def _popup(self, text, color=(1, 0.85, 0.4)):
        self.popups.append((config.EV(text), color))
        if len(self.popups) > 6:
            self.popups.pop(0)

    def pop_events(self):
        out, self.popups = self.popups, []
        return out

    @property
    def money(self):
        return int(sum(self.income.values()) + min(self.distance, self.length) * 0.12)

    @property
    def armor(self):
        return int(self.stats["armor"] * 100)

    @property
    def car_hp(self):
        return max(0, int(100 * self.hp / max(1.0, self.max_hp)))

    # ------------------------------------------------------------ урон и взрывы
    def _damage_car(self, amount, src_x=None):
        if self.mode == "over":
            return
        amount = amount * self.diff["damage"] * (1.0 - self.stats["armor"])
        if amount <= 0.05:
            return
        d = self.player.dyn
        self.hp = max(0.0, self.hp - amount)
        fx, fy = d.forward
        px = src_x if src_x is not None else d.x + fx * 2.0
        py = d.y + fy * 2.0 if src_x is None or abs(src_x - d.x) < 1.0 else d.y
        d.on_impact(px, py, min(20.0, amount), True)
        self.hits += 1
        self.shake = max(self.shake, min(1.0, amount / 18.0))
        self.fx.sparks((d.x, d.y + 1.5, 0.8 + self.z), 6, 0.8)
        self._snd("hit", 0.45)
        if self.hp <= 0 and not self.engine_dead:
            self.engine_dead = True
            self.fx.explosion((d.x, d.y + 1.5, 1.0 + self.z), 1.0)
            self._snd("blast", 0.7)
            self._popup("МАШИНА СЛОМАНА!", (1, 0.3, 0.2))

    def _slow(self, k):
        d = self.player.dyn
        d.vx *= k
        d.vy *= k

    def _explode(self, x, y, size, harm_car=True):
        self.fx.explosion((x, y, 0.8), size)
        self._snd("blast", min(0.9, 0.5 * size))
        self.shake = max(self.shake, min(1.0, 0.5 * size))
        rad = 7.5 * size
        d = self.player.dyn
        for z in self.zombies:
            if z.active and math.hypot(z.x - x, z.y - y) < rad:
                self._kill_zombie(z, z.x - x, z.y - y, 40, "boom")
        if harm_car and math.hypot(d.x - x, d.y - y) < rad * 0.55 and self.z < 2.5:
            self._damage_car(14 * size)
        for o in self.obstacles:
            if o["kind"] in ("barrel", "fuelbarrel") and not o["hit"] and math.hypot(o["x"] - x, o["y"] - y) < rad * 0.5:
                o["hit"] = True
                o["node"].hide()
                self.destroyed += 1
                self.income["obstacles"] += OBS[o["kind"]]["money"]
                self._explode(o["x"], o["y"], OBS[o["kind"]]["boom"], True)

    def _kill_zombie(self, z, vx, vy, power, how):
        if not z.active:
            return
        n = math.hypot(vx, vy) or 1.0
        sp = min(18.0, 5 + power * 0.3)
        z.kill(vx / n * sp, vy / n * sp, power)
        self.kills += 1
        self.combo_t = 3.0
        self.combo += 1
        reward = int(z.spec["reward"] * (1 + 0.1 * min(self.combo - 1, 10)))
        self.income["kills"] += reward
        self.fx.blood((z.x, z.y, 1.0), (vx / n, vy / n), 9 if how != "turret" else 5)
        if self.combo >= 3:
            self._popup("%s x%d  +%d $" % (zombie_name(z.kind).upper(), self.combo, reward), (1, 0.7, 0.3))
        else:
            self._popup("+%d $" % reward, (0.9, 0.85, 0.6))
        self._snd("zombie", 0.25)
        if z.kind == "bloater":
            self._explode(z.x, z.y, 0.8, True)

    # ------------------------------------------------------------ главный цикл
    def update(self, dt):
        d = self.player.dyn
        self.time += dt
        self.respawn_cd = max(0.0, self.respawn_cd - dt)
        self.combo_t -= dt
        if self.combo_t <= 0:
            self.combo = 0
        self.shake = max(0.0, self.shake - dt * 2.2)

        self._drive_rules(dt, d)
        d.step(min(dt, .04))
        self.distance = max(self.distance, d.y)
        self.top_speed = max(self.top_speed, d.speed_kmh)
        self._road_edges(dt, d)
        self._ramps_and_air(dt, d)
        self._fuel(dt, d)
        self._stream(d.y)
        while d.y + 230 > self.next_pattern_y and self.next_pattern_y < self.length + 30:
            self._spawn_pattern(self.next_pattern_y)
            gap = self.rng.uniform(34, 62) / (self.level["density"] * (0.9 + 0.4 * self._prog(self.next_pattern_y)))
            self.next_pattern_y += gap
            self._spawn_supplies()
        self.player.sync()
        self.player.root.setZ(self.z)
        pit = math.degrees(d.pitch)
        if self.air_t > 0:
            pit += math.degrees(math.atan2(self.vz, max(10.0, d.speed))) * 0.75
        self.player.chassis.setP(pit + self.ramp_pitch)
        self._update_obstacles(dt, d)
        self._update_zombies(dt, d)
        self._update_shots(dt, d)
        self._turret(dt, d)
        self._emitters(dt, d)
        self.fx.update(dt)
        self.vis.update(dt, self.boosting, self.aim_deg, self.turret_flash > 0)
        self.turret_flash = max(0.0, self.turret_flash - dt)
        self._damage_visuals(dt, d)
        self._status(dt, d)
        self._burn(dt, d)
        self.kit.update(dt)
        if self.audio:
            self.audio.drive_sound(self.mode in ("driving", "finish") and not self.engine_dead,
                                   min(1.2, d.rpm / max(1.0, d.spec.redline)), self.boosting)

    # ------------------------------------------------------------ правила езды
    def _drive_rules(self, dt, d):
        locked = self.engine_dead or self.fuel <= 0 or self.mode != "driving"
        if locked:
            d.throttle = 0.0
            if self.mode in ("dying", "finish", "over"):
                d.set_controls(0, 0.35, 0, 0)
        self.boosting = False
        if (self.input_boost and not locked and self.boost > 0 and self.stats["boost_acc"] > 0):
            self.boosting = True
            fx, fy = d.forward
            if d.forward_speed < 80:
                acc = self.stats["boost_acc"] * (1.25 if self.air_t > 0 else 1.0)
                d.vx += fx * acc * dt
                d.vy += fy * acc * dt
            if self.air_t > 0:                 # в воздухе ракета ещё и держит машину: падение замедляется
                self.vz += 15.0 * dt
            self.boost = max(0.0, self.boost - 34.0 * dt)
            self.boost_idle = 0.0
            self.fuel = max(0.0, self.fuel - 0.02 * dt)
            self.shake = max(self.shake, 0.18)
            if self.fxrng.random() < 0.7:
                self.fx.flame((d.x - fx * 2.8, d.y - fy * 2.8, 0.6 + self.z), 0.7)
        else:
            self.boost_idle += dt
            if self.boost_idle > 2.5 and self.boost < self.boost_cap:
                self.boost = min(self.boost_cap, self.boost + 7.0 * dt)

    def _fuel(self, dt, d):
        if self.mode != "driving" or self.engine_dead:
            return
        use = d.speed * dt * FUEL_PER_M * self.diff["fuel"] * (0.7 + 0.5 * abs(d.throttle)) + 0.01 * dt
        self.fuel = max(0.0, self.fuel - use)
        if self.fuel <= 0 and not self._fuel_warned:
            self._fuel_warned = True
            self._popup("ТОПЛИВО КОНЧИЛОСЬ!", (1, 0.3, 0.2))

    def _road_edges(self, dt, d):
        if abs(d.x) > 7.5:
            sign = 1.0 if d.x > 0 else -1.0
            d.x = sign * 7.5
            lat = d.vx * sign
            if lat > 0:
                d.vx -= lat * sign
            d.vx *= (1.0 - 0.4 * dt)
            d.vy *= (1.0 - 0.8 * dt)
            if d.speed > 6 and self.fxrng.random() < 0.5:
                self.fx.sparks((d.x + sign * 0.9, d.y, 0.4), 3, 0.7)
            if d.speed > 14:
                self._damage_car(2.0 * dt * d.speed / 20.0, d.x + sign)

    def _ramps_and_air(self, dt, d):
        gz = 0.0
        on_ramp = None
        for o in self.obstacles:
            if o["kind"] != "ramp" or abs(o["y"] - d.y) > o["sy"] / 2 + 1.0:
                continue
            if abs(o["x"] - d.x) < o["sx"] / 2 + 0.3 and o["y"] - o["sy"] / 2 <= d.y <= o["y"] + o["sy"] / 2:
                frac = (d.y - (o["y"] - o["sy"] / 2)) / o["sy"]
                h = o["sz"] * frac
                if h > gz:
                    gz, on_ramp = h, (o, frac)
        self.ramp_pitch = 0.0
        if self.air_t > 0:
            self.air_t += dt
            self.vz -= 19.0 * dt
            self.z += self.vz * dt
            if self.z <= gz and self.vz < 0:
                impact = -self.vz
                self.z = gz
                self.vz = 0.0
                if self.air_t > 0.4:
                    bonus = int(self.air_t * 28)
                    self.income["airtime"] += bonus
                    self._popup("ПОЛЁТ %.1fs  +%d $" % (self.air_t, bonus), (0.5, 0.85, 1))
                if impact > 5.0:
                    self._damage_car((impact - 5.0) * 2.6 * (1.0 - 0.07 * self.stats["susp"]))
                    d._heave_v += min(1.5, impact * 0.08)
                    self.fx.sparks((d.x, d.y, 0.3), 12, 1.0)
                self.air_t = 0.0
            return
        self.z = gz
        if on_ramp is not None:
            o, frac = on_ramp
            self.ramp_pitch = math.degrees(math.atan2(o["sz"], o["sy"]))
            if frac > 0.82 and d.forward_speed > 6.0:
                self.vz = min(15.0, 3.0 + d.forward_speed * 0.26)
                self.air_t = 0.001
                self.z = gz + 0.05

    # ------------------------------------------------------------ препятствия
    def _update_obstacles(self, dt, d):
        fx, fy = d.forward
        lx, ly = d.left
        magnet = 2.2 + 0.7 * self.stats["light"]
        for o in self.obstacles[:]:
            if o["y"] < d.y - 25:
                o["node"].removeNode()
                self.obstacles.remove(o)
                continue
            o["t"] += dt
            k = o["kind"]
            if o.get("fly"):
                o["vz"] -= 20 * dt
                o["x"] += o["vx"] * dt
                o["y"] += o["vy"] * dt
                o["z"] += o["vz"] * dt
                if o["z"] < o["sz"] / 2:
                    o["z"] = o["sz"] / 2
                    o["vz"] = -o["vz"] * 0.3
                o["node"].setPos(o["x"], o["y"], o["z"])
                o["node"].setH(o["node"], o["spin"] * dt)
                o["life"] -= dt
                if o["life"] <= 0:
                    o["node"].removeNode()
                    self.obstacles.remove(o)
                continue
            if k == "ramp":
                continue
            if k in PICKUPS:
                if o["hit"]:
                    continue
                o["node"].setH(o["t"] * 120)
                o["node"].setZ(0.9 + 0.15 * math.sin(o["t"] * 3))
            elif o["hit"]:
                continue
            if self.mode == "over":
                continue
            rx, ry = o["x"] - d.x, o["y"] - d.y
            if abs(rx) > 12 or abs(ry) > 12:
                continue
            fwd, lat = rx * fx + ry * fy, rx * lx + ry * ly
            if k in PICKUPS:
                if abs(fwd) < d.hl + magnet and abs(lat) < d.hw + magnet and self.mode == "driving":
                    self._collect(o, d)
                continue
            if k == "fire":
                o["cd"] -= dt
                if abs(fwd) < o["sy"] / 2 + 1.8 and abs(lat) < o["sx"] / 2 + 0.9 and self.z < 0.8 and o["cd"] <= 0:
                    o["cd"] = 0.8
                    self._damage_car(OBS["fire"]["dmg"], o["x"])
                continue
            if abs(fwd) < o["sy"] / 2 + d.hl * 0.85 and abs(lat) < o["sx"] / 2 + d.hw * 0.9 and self.z < o["sz"] - 0.1:
                self._hit_obstacle(o, d, lat)

    def _collect(self, o, d):
        o["hit"] = True
        o["node"].hide()
        k = o["kind"]
        if k == "ammo":
            if self.stats["turret"]:
                add = 14 + 2 * self.stats["turret"]
                self.ammo = min(self.max_ammo, self.ammo + add)
                self._ammo_warned = False
                self._popup("ПАТРОНЫ +%d" % add, (1, 0.9, 0.3))
            else:
                self.income["pickups"] += 15
                self._popup("ЗАПЧАСТИ +15 $", (1, 0.9, 0.3))
        else:
            self.hp = min(self.max_hp, self.hp + self.max_hp * 0.3)
            for zn in d.damage:
                d.damage[zn] *= 0.6
            self._popup("РЕМОНТ +30%", (1, 1, 1))
        self.income["pickups"] += 8

    def _hit_obstacle(self, o, d, lat):
        k = o["kind"]
        sp = OBS[k]
        speed = d.speed
        st = self.stats
        o["hit"] = True
        if k == "spikes":
            self.destroyed += 1
            self.income["obstacles"] += sp["money"]
            self._popup("ПРЕПЯТСТВИЕ  +%d $" % sp["money"], (1, 0.85, 0.4))
            self._damage_car(sp["dmg"], o["x"])
            self._slow(0.88)
            self.fx.sparks((o["x"], o["y"], 0.3), 10, 1.0)
            return
        if k == "barrier":
            self.destroyed += 1
            self.income["obstacles"] += sp["money"]
            self._popup("ПРЕПЯТСТВИЕ  +%d $" % sp["money"], (1, 0.85, 0.4))
            if st["ram"] >= 3 and speed > 20:
                self._smash(o, d, 6)
                self._damage_car(sp["dmg"] * 0.5, o["x"])
                self._slow(0.7)
                return
            self._damage_car(sp["dmg"] * (0.6 + speed / 40), o["x"])
            self._slow(sp["slow"] + 0.04 * st["ram"])
            d.x += (1.0 if lat < 0 else -1.0) * 0.8
            return
        self.destroyed += 1
        self.income["obstacles"] += sp["money"]
        base = sp["dmg"] * (0.6 + speed / 40.0) * (1.0 - 0.06 * st["ram"])
        self._damage_car(base, o["x"])
        self._slow(min(0.98, sp["slow"] + 0.05 * st["ram"]))
        if "boom" in sp:
            o["node"].hide()
            self._explode(o["x"], o["y"], sp["boom"], True)
            return
        self._smash(o, d, 3)
        self.fx.sparks((o["x"], o["y"], 0.8), 10, 1.0)

    def _smash(self, o, d, power):
        o["fly"] = True
        o["z"] = o["sz"] / 2
        o["vx"] = (o["x"] - d.x) * 0.5 + self.fxrng.uniform(-4, 4)
        o["vy"] = d.vy * 0.7 + 2
        o["vz"] = 6.0 + power
        o["spin"] = self.fxrng.uniform(-400, 400)
        o["life"] = 2.0
        self._snd("hit", 0.35)

    # ------------------------------------------------------------ заражённые
    def _update_zombies(self, dt, d):
        t = self.time
        fx, fy = d.forward
        lx, ly = d.left
        eaters = 0
        near = 0
        dying = self.mode in ("dying", "over")
        for z in self.zombies[:]:
            if z.state == "dead":
                z.fling(dt)
                if z.y < d.y - 50 or z.dead_t > 10:
                    z.destroy()
                    self.zombies.remove(z)
                continue
            if z.y < d.y - 55 and not dying:
                z.destroy()
                self.zombies.remove(z)
                continue
            z.hit_cd -= dt
            dx, dy = d.x - z.x, d.y - z.y
            dist = math.hypot(dx, dy)
            if z.state == "idle":
                if dist < TRIGGER[z.kind] or dying:
                    z.state = "chase"
                else:
                    z.animate(t, False)
                    continue
            sp = z.spec["speed"] * (1.0 + 0.08 * self.level_idx)
            if dying:
                sp *= 1.9
            z.buff = getattr(z, "buff", 0.0) - dt
            if z.buff > 0:
                sp *= 1.6                      # крик подгоняет заражённых
            if dy < 0 and dist < 28 and z.kind != "spitter":
                near += 1
            if z.state == "eat":
                eaters += 1
                z.eat_t += dt
                z.face(d.x, d.y)
                z.animate(t, False, eating=True)
                continue
            if z.kind == "spitter" and not dying:
                if 12 < dist < 34 and dy < 0:
                    z.spit_cd -= dt
                    if z.spit_cd <= 0:
                        z.spit_cd = 2.2
                        self._spit(z, d)
                z.face(d.x, d.y)
                if dist > 16:
                    z.move_toward(d.x, d.y, sp, dt)
                z.animate(t, dist > 16)
            elif z.kind == "screamer" and not dying:
                z.face(d.x, d.y)
                if dist > 24:
                    z.move_toward(d.x, d.y, sp, dt)
                z.spit_cd -= dt
                if z.spit_cd <= 0 and dist < 70:
                    z.spit_cd = 4.5
                    self._scream(z)
                z.animate(t, dist > 24)
            else:
                lead = min(1.2, dist / max(8.0, d.speed + sp)) if z.kind == "runner" else 0.0
                tx, ty = d.x + d.vx * lead, d.y + d.vy * lead
                if dist > (1.7 if dying else 0.1):
                    z.move_toward(tx, ty, sp, dt)
                elif dying:
                    z.state = "eat"
                z.animate(t, True)
            z.x = max(-self.xlim, min(self.xlim, z.x))
            if z.kind == "burner" and z.active and dist < 90 and self.fxrng.random() < 0.35:
                self.fx.flame((z.x, z.y, 0.9), 0.55)
            z.sync()
            if self.mode == "driving" and z.active:
                rx, ry = z.x - d.x, z.y - d.y
                fwd, lat = rx * fx + ry * fy, rx * lx + ry * ly
                if z.hit_cd <= 0 and self.z < 1.1 and abs(fwd) < d.hl + 0.3 and abs(lat) < d.hw + 0.35:
                    self._zombie_hit(z, d)
                elif self.stats["blades"] and 0.9 < abs(lat) < 2.7 and abs(fwd) < d.hl:
                    z.hp -= (40 + (110 if self.stats["saws"] else 0)) * dt
                    if z.hp <= 0:
                        self._kill_zombie(z, rx, ry, 12, "blade")
        self.eaters = eaters
        self.danger = min(1.0, near / 6.0 + (0.5 if self.hp < 0.3 * self.max_hp else 0.0))

    def _scream(self, z):
        n = 0
        for o in self.zombies:
            if o.active and math.hypot(o.x - z.x, o.y - z.y) < 55:
                o.buff = 3.5
                if o.state == "idle":
                    o.state = "chase"
                n += 1
        self.shake = max(self.shake, 0.3)
        self.fx.sparks((z.x, z.y, 1.6), 4, 0.4)
        if self.time - getattr(self, "_scream_pop", -99) > 12:
            self._scream_pop = self.time
            self._popup("ВОПЛЬ! ЗАРАЖЁННЫЕ ЯРОСТНЕЕ", (1, 0.5, 0.3))

    def _burn(self, dt, d):
        if self.burn_t > 0 and self.mode == "driving":
            self.burn_t -= dt
            self._damage_car(5.0 * dt, None)
            if self.fxrng.random() < 0.6:
                self.fx.flame((d.x, d.y + 0.3, 1.0 + self.z), 0.9)

    def _zombie_hit(self, z, d):
        st = self.stats
        z.hit_cd = 0.45
        if z.kind == "burner" and self.burn_t <= 0:
            self.burn_t = 3.0
            self._popup("ГОРИМ!", (1, 0.45, 0.1))
        power = d.speed * (1.0 + 0.25 * st["ram"] + (0.2 if st["blades"] else 0.0))
        dmg = power * 3.6 + 8 * st["ram"]
        if dmg >= z.hp:
            self._kill_zombie(z, d.vx + (z.x - d.x), d.vy, power, "ram")
            self.fx.sparks((z.x, z.y, 0.8), 3, 0.5)
            self._slow(1.0 - max(0.01, 0.05 - 0.008 * st["ram"]) * z.spec["scale"])
            self.shake = max(self.shake, 0.25)
        else:
            z.hp -= dmg
            self._damage_car(z.spec["dmg"] * (0.7 + d.speed / 40.0), z.x)
            self._slow(0.62 if z.kind == "brute" else 0.85)
            z.y += 2.5
            self.fx.blood((z.x, z.y, 1.2), (0, 1), 6)
            self.shake = max(self.shake, 0.5)

    def _spit(self, z, d):
        t = max(0.3, math.hypot(d.x - z.x, d.y - z.y) / 22.0)
        tx, ty = d.x + d.vx * t, d.y + d.vy * t
        dx, dy = tx - z.x, ty - z.y
        n = math.hypot(dx, dy) or 1.0
        node = _box(self.root, "acid", (z.x, z.y, 1.6), (0.35, 0.35, 0.35), (0.3, 1.0, 0.2), lit=False)
        self.shots.append(dict(node=node, x=z.x, y=z.y, z=1.6, vx=dx / n * 22, vy=dy / n * 22,
                               vz=(1.0 - 1.6) / t, life=3.0))

    def _update_shots(self, dt, d):
        for s in self.shots[:]:
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
            s["z"] = max(0.2, s["z"] + s["vz"] * dt)
            s["life"] -= dt
            s["node"].setPos(s["x"], s["y"], s["z"])
            if self.fxrng.random() < 0.5:
                self.fx.acid((s["x"], s["y"], s["z"]), 1)
            if math.hypot(s["x"] - d.x, s["y"] - d.y) < 1.7 and s["z"] < 2.0 and self.mode == "driving":
                self._damage_car(7, s["x"])
                self.fx.acid((s["x"], s["y"], 1.0), 10)
                s["life"] = 0
            if s["life"] <= 0:
                s["node"].removeNode()
                self.shots.remove(s)

    # ------------------------------------------------------------ турель (ограниченная!)
    def _turret(self, dt, d):
        st = self.stats
        self.turret_cd -= dt
        if not st["turret"]:
            return
        best, bd = None, 1e9
        for z in self.zombies:
            if not z.active:
                continue
            rx, ry = z.x - d.x, z.y - d.y
            dist = math.hypot(rx, ry)
            if dist < st["turret_range"] and ry > -4 and dist < bd:
                best, bd = z, dist
        if best is not None:
            self.aim_deg = math.degrees(math.atan2(-(best.x - d.x), best.y - d.y)) - math.degrees(d.h)
        else:
            self.aim_deg *= 0.9
        if best is None or self.ammo < 1 or self.turret_cd > 0 or self.mode != "driving" or self.engine_dead:
            return
        self.turret_cd = st["turret_rate"]
        self.ammo -= 1
        if self.ammo < 1 and not self._ammo_warned:
            self._ammo_warned = True
            self._popup("ПАТРОНЫ КОНЧИЛИСЬ!", (1, 0.3, 0.2))
        self.turret_flash = 0.07
        if self.audio:
            self.audio.shot()
        miss = (not st["turret_sure"]) and self.fxrng.random() < min(0.45, 0.12 + d.speed / 140.0)
        if best.kind in ("walker", "runner", "crawler"):
            dmg = max(45.0, st["turret_dmg"])
        elif best.kind in ("brute", "soldier"):
            dmg = st["turret_dmg"] * 0.5
        else:
            dmg = st["turret_dmg"]
        for i in range(5):
            f = i / 5.0
            self.fx._spawn("add", (d.x + (best.x - d.x) * f, d.y + (best.y - d.y) * f, 1.7 - 0.6 * f),
                           (0, 0, 0), 0.08, 0.25, 0.05, (1, 0.9, 0.4, 1), (1, 0.5, 0.1, 0))
        if miss:
            self.fx.sparks((best.x + self.fxrng.uniform(-2, 2), best.y, 0.1), 3, 0.5)
            return
        best.hp -= dmg
        self.fx.blood((best.x, best.y, 1.2), (0, 1), 3)
        if best.hp <= 0:
            self._kill_zombie(best, best.x - d.x, best.y - d.y, 6, "turret")

    # ------------------------------------------------------------ огонь и дым
    def _emitters(self, dt, d):
        self.last_fx_flame -= dt
        if self.last_fx_flame > 0:
            return
        self.last_fx_flame = 0.1
        n = 0
        for o in self.obstacles:
            if o["kind"] == "fire" and abs(o["y"] - d.y) < 90 and o["y"] > d.y - 10 and not o.get("fly"):
                self.fx.flame((o["x"] + self.fxrng.uniform(-1, 1), o["y"] + self.fxrng.uniform(-1, 1), 0.3), 1.1)
                n += 1
        ci = int(d.y // CHUNK)
        for i in range(ci, ci + 2):
            for (x, y, z) in self.chunk_fires.get(i, ()):
                if y > d.y - 5 and abs(y - d.y) < 80 and n < 14:
                    self.fx.flame((x, y, z), 1.0)
                    n += 1

    def _damage_visuals(self, dt, d):
        frac = self.hp / max(1.0, self.max_hp)
        fx_, fy_ = d.forward
        if self.engine_dead or frac < 0.35:
            if self.fxrng.random() < 0.5:
                self.fx.smoke((d.x + fx_ * 1.6, d.y + fy_ * 1.6, 1.2 + self.z), 0.9, dark=self.engine_dead)
        if frac < 0.15 or (self.engine_dead and self.mode != "driving"):
            if self.fxrng.random() < 0.4:
                self.fx.flame((d.x + fx_ * 1.7, d.y + fy_ * 1.7, 1.0 + self.z), 0.9)

    # ------------------------------------------------------------ состояние заезда
    def _status(self, dt, d):
        self.story_text = "%d. %s" % (self.level_idx + 1, level_name(self.level_idx).upper())
        if self.mode == "driving":
            if d.y >= self.length:
                self.mode = "finish"
                self.finish_t = 0.0
                self.engine_dead = True
                self.fx.explosion((d.x, d.y + 1.5, 1.2), 1.2)
                self._snd("blast", 0.8)
                self._popup("ФИНИШ! МОТОР СДОХ", (0.4, 1, 0.5))
            elif (self.engine_dead or self.fuel <= 0) and d.speed < 1.8:
                self.stuck_t += dt
                if self.stuck_t > 0.9:
                    self._begin_dying()
            else:
                self.stuck_t = 0.0
        elif self.mode == "finish":
            self.finish_t += dt
            self._finish_scene(dt, d)
            if self.finish_phase >= 4 or self.finish_t > 20.0:
                self._end(True)
        elif self.mode == "dying":
            self.dying_t += dt
            self.swarm_t -= dt
            if self.swarm_left > 0 and self.swarm_t <= 0:
                self.swarm_t = 0.22
                self.swarm_left -= 1
                a = self.fxrng.uniform(0, math.tau)
                r = self.fxrng.uniform(22, 38)
                z = self._add_zombie(self._pick_zombie(("walker", "runner", "runner", "bloater", "crawler")),
                                     max(-self.xlim, min(self.xlim, d.x + math.cos(a) * r)), d.y + math.sin(a) * r)
                z.state = "chase"
            self.shake = max(self.shake, min(0.7, self.dying_t / 5.0))
            if self.dying_t > 6.5 or (self.eaters >= 7 and self.dying_t > 4.0):
                self._end(False)

    # ------------------------------------------------------------ поломка машины в конце уровня
    def _finish_scene(self, dt, d):
        """Мотор сдох: машина дрожит, из капота валит дым, водитель вылезает, смотрит под капот и уходит."""
        lx, ly = d.left
        fx, fy = d.forward
        self.player.chassis.setR(math.sin(self.finish_t * 38.0) * (2.0 if d.speed > 1 else 0.6))
        self.phase_t += dt
        if self.finish_phase == 0:
            if (d.speed < 1.2 and self.finish_t > 1.5) or self.finish_t > 6.0:
                self.driver = Zombie(self.root, "walker", d.x + lx * 1.2, d.y + ly * 1.2, self.fxrng, human=True)
                self.driver.state = "chase"
                self.finish_phase, self.phase_t = 1, 0.0
                self._popup("ВОДИТЕЛЬ ВЫБИРАЕТСЯ ИЗ МАШИНЫ", (0.8, 0.85, 1))
                self.fx.smoke((d.x + fx * 1.8, d.y + fy * 1.8, 1.3), 1.6, dark=True)
            return
        drv = self.driver
        t = self.time
        if self.fxrng.random() < 0.5:
            self.fx.smoke((d.x + fx * 1.8, d.y + fy * 1.8, 1.3), 1.3, dark=self.finish_phase < 3)
        if self.finish_phase == 1:                    # выходит из двери
            drv.move_toward(d.x + lx * 2.7, d.y + ly * 2.7, 1.6, dt)
            drv.animate(t, True)
            drv.sync()
            if self.phase_t > 1.6:
                self.finish_phase, self.phase_t = 2, 0.0
        elif self.finish_phase == 2:                  # идёт к капоту и хватается за голову
            tx, ty = d.x + lx * 1.6 + fx * (d.hl + 1.2), d.y + ly * 1.6 + fy * (d.hl + 1.2)
            dist = drv.move_toward(tx, ty, 1.8, dt)
            drv.animate(t, dist > 0.4)
            if dist <= 0.4:
                drv.face(d.x + fx * d.hl, d.y + fy * d.hl)
                drv.arms[0].setP(-150 + math.sin(t * 9) * 8)
                drv.arms[1].setP(-150 - math.sin(t * 9) * 8)
                if self.phase_t > 4.5:
                    self.finish_phase, self.phase_t = 3, 0.0
                    self._popup("МОТОР ПОГИБ. ПОРА ИСКАТЬ НОВУЮ МАШИНУ", (1, 0.8, 0.4))
            drv.sync()
        elif self.finish_phase == 3:                  # уходит по дороге
            drv.move_toward(drv.x + lx * 3.0, drv.y + 20.0, 2.2, dt)
            drv.animate(t, True)
            drv.sync()
            if self.phase_t > 3.2:
                self.finish_phase = 4

    def finish_cam(self):
        """Кадр камеры во время поломки: медленный облёт машины."""
        d = self.player.dyn
        a = math.radians(35 + self.finish_t * 14.0)
        R = 7.0 + d.hl * 1.4
        pos = (d.x + R * math.sin(a), d.y + R * math.cos(a), 2.6 + 0.4 * math.sin(self.finish_t * 0.5))
        return pos, (d.x, d.y + 0.8, 1.2)

    def _begin_dying(self):
        self.mode = "dying"
        self.dying_t = 0.0
        self.swarm_left = int(14 * self.diff["zombie"])
        self.swarm_t = 0.0
        self.eaters = 0
        self._popup("ОНИ ИДУТ...", (1, 0.2, 0.2))
        self._snd("zombie", 0.8)

    def _end(self, victory):
        if self.mode == "over":
            return
        self.mode = "over"
        self.income["distance"] = int(min(self.distance, self.length) * 0.12)
        if victory:
            self.income["bonus"] = 400 * (self.level_idx + 1)
        total = int(sum(self.income.values()) * self.diff["money"])
        self.result = dict(victory=victory, distance=min(self.distance, self.length), kills=self.kills,
                           destroyed=self.destroyed, hits=self.hits, top_speed=self.top_speed,
                           income=dict(self.income), mult=self.diff["money"], total=total,
                           level=self.level_idx, car=self.car_idx, time=self.time)

    # ------------------------------------------------------------ интерфейс для main
    def respawn_player(self):
        if self.respawn_cd > 0 or self.mode != "driving":
            return
        d = self.player.dyn
        self.respawn_cd = 8.0
        x = min(LANES, key=lambda l: abs(l - d.x))
        self.player.respawn(x, d.y, 0)
        self.z = 0.0
        self.vz = 0.0
        self.air_t = 0.0
        self._popup("МАШИНА ВОЗВРАЩЕНА НА ДОРОГУ", (0.8, 0.8, 1))

    def stats_summary(self):
        return {"top_speed": self.top_speed, "distance": self.distance, "hits": self.hits,
                "time": self.time, "money": 0, "kills": self.kills, "destroyed": self.destroyed}

    def apply_settings(self):
        pass

    def destroy(self):
        for z in self.zombies:
            z.destroy()
        self.zombies[:] = []
        if self.driver is not None:
            self.driver.destroy()
        self.kit.destroy()
        self.fx.destroy()
        self.player.destroy()
        self.root.clearLight()
        self.root.clearFog()
        self.root.removeNode()
