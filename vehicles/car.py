"""Процедурные 3D-модели автомобилей и класс Car (модель + физика)."""
import math

from panda3d.core import NodePath, TransparencyAttrib

from engine.meshutil import MeshBuilder
from engine.physics import SPECS, VehicleDynamics

DARK = (0.045, 0.045, 0.05, 1.0)
GLASS = (0.07, 0.11, 0.15, 0.66)
SILVER = (0.62, 0.63, 0.67, 1.0)
HEAD = (1.0, 0.95, 0.78, 1.0)
TAIL = (0.85, 0.04, 0.04, 1.0)
PLATE = (0.86, 0.82, 0.62, 1.0)

# L, W — длина/ширина; belt — линия капота/багажника под стёклами;
# cab — станции кабины (y, уровень 'b' пояс / 'r' крыша);
# segs — (боковое стекло 'g'/'p', верх 'g'/'p') для каждого сегмента кабины.
STYLES = {
    "sport": dict(L=4.80, W=1.90, z0=0.20, belt=0.90, deck=0.90, hood=0.80, roof=1.30,
                  cab=[(-1.20, "b"), (-0.62, "r"), (0.12, "r"), (0.88, "b")],
                  segs=[("g", "g"), ("g", "p"), ("g", "g")], hwb=0.41, hwt=0.33,
                  ww=0.29, spoiler=True),
    "sedan": dict(L=4.60, W=1.82, z0=0.22, belt=0.97, deck=0.97, hood=0.88, roof=1.46,
                  cab=[(-1.25, "b"), (-0.68, "r"), (0.25, "r"), (1.00, "b")],
                  segs=[("g", "g"), ("g", "p"), ("g", "g")], hwb=0.43, hwt=0.36,
                  ww=0.22, spoiler=False),
    "hatch": dict(L=3.95, W=1.74, z0=0.22, belt=0.95, deck=1.00, hood=0.86, roof=1.48,
                  cab=[(-1.62, "b"), (-1.40, "r"), (0.15, "r"), (0.78, "b")],
                  segs=[("g", "g"), ("g", "p"), ("g", "g")], hwb=0.43, hwt=0.37,
                  ww=0.20, spoiler=False),
    "suv": dict(L=4.70, W=1.95, z0=0.30, belt=1.10, deck=1.12, hood=1.02, roof=1.78,
                cab=[(-2.15, "b"), (-2.05, "r"), (0.45, "r"), (1.05, "b")],
                segs=[("g", "g"), ("g", "p"), ("g", "g")], hwb=0.46, hwt=0.42,
                ww=0.25, spoiler=False),
    "pickup": dict(L=5.20, W=1.95, z0=0.30, belt=1.08, deck=1.00, hood=1.00, roof=1.75,
                   cab=[(-0.15, "b"), (0.15, "r"), (1.00, "r"), (1.50, "b")],
                   segs=[("g", "g"), ("g", "p"), ("g", "g")], hwb=0.46, hwt=0.42,
                   ww=0.25, spoiler=False),
    "truck": dict(L=7.20, W=2.40, z0=0.52, belt=1.80, deck=1.40, hood=1.70, roof=3.10,
                  cab=[(0.90, "b"), (1.15, "r"), (2.30, "r"), (2.80, "b")],
                  segs=[("g", "g"), ("g", "p"), ("g", "g")], hwb=0.46, hwt=0.44,
                  ww=0.30, spoiler=False),
    "van": dict(L=5.00, W=1.95, z0=0.30, belt=1.15, deck=1.15, hood=1.05, roof=2.05,
                cab=[(-2.46, "r"), (-0.80, "r"), (0.90, "r"), (1.45, "b")],
                segs=[("p", "p"), ("g", "p"), ("g", "g")], hwb=0.46, hwt=0.44,
                ww=0.24, spoiler=False),
}

_PROTOS = {}
_WHEELS = {}


def _shade(c, k):
    return (min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k), 1.0)


def _ring(hw, bot, top):
    return [(-0.80 * hw, bot), (0.80 * hw, bot), (hw, bot + 0.12), (hw, top - 0.20),
            (0.86 * hw, top), (-0.86 * hw, top), (-hw, top - 0.20), (-hw, bot + 0.12)]


def _inset(pts, f, outward):
    cx = sum(p[0] for p in pts) / 4
    cy = sum(p[1] for p in pts) / 4
    cz = sum(p[2] for p in pts) / 4
    ln = math.sqrt(sum(o * o for o in outward)) or 1.0
    o = [v / ln * 0.012 for v in outward]
    return [(cx + (p[0] - cx) * (1 - f) + o[0], cy + (p[1] - cy) * (1 - f) + o[1],
             cz + (p[2] - cz) * (1 - f) + o[2]) for p in pts]


def _body_stations(st):
    L2 = st["L"] / 2
    z0, belt, deck, hood = st["z0"], st["belt"], st["deck"], st["hood"]
    cab_rear = st["cab"][0][0]
    cab_front = st["cab"][-1][0]
    out = [(-L2, 0.84, z0 + 0.10, deck - 0.10), (-L2 + 0.15, 0.97, z0, deck - 0.02)]
    if -L2 + 0.60 < cab_rear - 0.1:
        out.append((-L2 + 0.60, 1.0, z0, deck))
    out.append((cab_rear, 1.0, z0, belt))
    out.append((cab_front, 1.0, z0, belt))
    out.append((L2 - 0.75, 1.0, z0, hood))
    out.append((L2 - 0.15, 0.97, z0, hood - 0.07))
    out.append((L2, 0.84, z0 + 0.12, hood - 0.14))
    return out


def _build_shell(kind, color, taxi, player):
    """Возвращает NodePath-прототип со всеми частями кузова."""
    st = STYLES[kind]
    spec = SPECS[kind]
    L2, W = st["L"] / 2, st["W"]
    z0, belt, roof = st["z0"], st["belt"], st["roof"]
    paint = (color[0], color[1], color[2], 1.0)
    body, trim, glass = MeshBuilder(), MeshBuilder(), MeshBuilder()
    lf, lr, inter = MeshBuilder(), MeshBuilder(), MeshBuilder()

    # ---- нижний корпус (лофт по сечениям)
    sts = _body_stations(st)
    rings = []
    for (y, wf, bot, top) in sts:
        rings.append((y, [(x, z) for x, z in _ring(wf * W / 2, bot, top)],
                      (bot + top) / 2))
    for s in range(len(rings) - 1):
        ya, ra, zca = rings[s]
        yb, rb, zcb = rings[s + 1]
        for i in range(8):
            j = (i + 1) % 8
            a0, a1 = ra[i], ra[j]
            b0, b1 = rb[i], rb[j]
            mx = (a0[0] + a1[0]) / 2
            mz = (a0[1] + a1[1]) / 2 - (zca + zcb) / 2
            col = DARK if i == 0 else paint
            body.quad((a0[0], ya, a0[1]), (a1[0], ya, a1[1]),
                      (b1[0], yb, b1[1]), (b0[0], yb, b0[1]),
                      col, outward=(mx, 0.0, mz))
    body.poly([(x, rings[0][0], z) for x, z in rings[0][1]], paint, outward=(0, -1, 0))
    body.poly([(x, rings[-1][0], z) for x, z in rings[-1][1]], paint, outward=(0, 1, 0))

    # ---- кабина
    hwb, hwt = st["hwb"] * W, st["hwt"] * W
    stations = [(y, roof if lv == "r" else belt) for y, lv in st["cab"]]
    for k in range(len(stations) - 1):
        ya, za = stations[k]
        yb, zb = stations[k + 1]
        side_g, top_g = st["segs"][k]
        for sx in (-1, 1):
            q = [(sx * hwb, ya, belt), (sx * hwb, yb, belt),
                 (sx * hwt, yb, zb), (sx * hwt, ya, za)]
            if za == belt and zb == belt:
                continue
            body.quad(*q, paint, outward=(sx, 0, 0))
            if side_g == "g":
                gq = _inset(q, 0.13, (sx, 0, 0))
                glass.quad(*gq, GLASS, outward=(sx, 0, 0))
        top = [(-hwt, ya, za), (hwt, ya, za), (hwt, yb, zb), (-hwt, yb, zb)]
        body.quad(*top, paint, outward=(0, 0, 1))
        if top_g == "g":
            glass.quad(*_inset(top, 0.10, (0, 0, 1)), GLASS, outward=(0, 0, 1))
    if st["cab"][0][1] == "r":
        ya, za = stations[0]
        body.quad((-hwb, ya, belt), (hwb, ya, belt), (hwt, ya, za), (-hwt, ya, za),
                  paint, outward=(0, -1, 0))

    # ---- детали кузова
    hwn = 0.84 * W / 2
    zn = (z0 + 0.12 + st["hood"] - 0.14) / 2
    trim.box(-hwn * 0.62, L2 - 0.02, zn - 0.13, hwn * 0.62, L2 + 0.012, zn + 0.05, DARK)
    trim.box(-hwn, L2 - 0.20, z0 + 0.04, hwn, L2 + 0.02, z0 + 0.22, DARK)
    trim.box(-hwn, -L2 - 0.02, z0 + 0.04, hwn, -L2 + 0.20, z0 + 0.22, DARK)
    trim.box(-0.26, L2 + 0.01, z0 + 0.25, 0.26, L2 + 0.02, z0 + 0.36, PLATE)
    trim.box(-0.26, -L2 - 0.02, z0 + 0.30, 0.26, -L2 - 0.01, z0 + 0.41, PLATE)
    for hx in (-0.62 * hwn, 0.62 * hwn):
        lf.box(hx - 0.17, L2 - 0.03, zn + 0.0, hx + 0.17, L2 + 0.03, zn + 0.12, HEAD)
    zt = st["deck"] - 0.26
    if kind == "sport":
        lr.box(-hwn * 0.95, -L2 - 0.03, zt, hwn * 0.95, -L2 + 0.02, zt + 0.09, TAIL)
    else:
        for hx in (-0.68 * hwn, 0.68 * hwn):
            lr.box(hx - 0.2, -L2 - 0.03, zt, hx + 0.2, -L2 + 0.02, zt + 0.12, TAIL)
    wb = spec.wheelbase
    for sx in (-1, 1):
        hw = 0.5 * W
        for wy in (wb / 2, -wb / 2):
            trim.disc((sx * (hw + 0.004), wy, spec.wheel_r), spec.wheel_r + 0.09, 14,
                      (0.02, 0.02, 0.025, 1.0), (sx, 0, 0))
        ymid = (st["cab"][-1][0] + st["cab"][0][0]) / 2
        trim.box(sx * (hw + 0.002) - 0.004, st["cab"][-1][0] - 0.35, z0 + 0.25,
                 sx * (hw + 0.002) + 0.004, st["cab"][-1][0] - 0.34, belt - 0.05, DARK)
        trim.box(sx * (hw + 0.002) - 0.004, ymid, z0 + 0.25,
                 sx * (hw + 0.002) + 0.004, ymid + 0.01, belt - 0.05, DARK)
        body.box(sx * (hwb + 0.10) - 0.07, st["cab"][-1][0] - 0.30, belt + 0.02,
                 sx * (hwb + 0.10) + 0.07, st["cab"][-1][0] - 0.12, belt + 0.14, paint)
    if st["spoiler"]:
        ys = -L2 + 0.30
        trim.box(-0.75, ys - 0.14, st["deck"] + 0.16, 0.75, ys + 0.14, st["deck"] + 0.19, DARK)
        for sx in (-0.5, 0.5):
            trim.box(sx - 0.03, ys - 0.05, st["deck"] - 0.02, sx + 0.03, ys + 0.05,
                     st["deck"] + 0.17, DARK)
        for sx in (-0.5, 0.5):
            trim.cylinder((sx, -L2 - 0.02, z0 + 0.16), 0.045, 0.045, 0.12, 8, SILVER,
                          axis="y", caps=(False, True))
    if taxi:
        body.box(-0.30, -0.25, roof, 0.30, 0.25, roof + 0.16, (0.95, 0.80, 0.12))
        lr.box(-0.22, -0.01, roof + 0.05, 0.22, 0.01, roof + 0.12, (0.95, 0.9, 0.5))

    # ---- салон (для вида от первого лица и силуэтов за стёклами)
    k = W / 1.9
    ex = -0.36 * k
    cf = st["cab"][-1][0]
    ys = cf - 1.05
    interior = (0.10, 0.10, 0.11, 1.0)
    fabric = (0.17, 0.16, 0.15, 1.0)
    inter.box(-hwb + 0.04, cf - 0.55, belt - 0.24, hwb - 0.04, cf - 0.02, belt + 0.03, interior)
    inter.box(-hwb + 0.04, cf - 0.55, belt - 0.24, hwb - 0.04, cf - 0.45, belt + 0.10, interior)
    for sx in (ex, -ex):
        inter.box(sx - 0.23, ys - 0.25, belt - 0.32, sx + 0.23, ys + 0.25, belt - 0.17, fabric)
        inter.box(sx - 0.22, ys - 0.34, belt - 0.22, sx + 0.22, ys - 0.25, belt + 0.38, fabric)
    inter.box(-0.55, ys - 1.0, belt - 0.32, 0.55, ys - 0.55, belt - 0.17, fabric)
    inter.box(-0.55, ys - 1.07, belt - 0.22, 0.55, ys - 0.98, belt + 0.30, fabric)
    r_front = [s for s in stations if s[1] == roof]
    if r_front:
        y_a, y_b = r_front[0][0], r_front[-1][0]
        inter.quad((-hwt + 0.02, y_a, roof - 0.015), (hwt - 0.02, y_a, roof - 0.015),
                   (hwt - 0.02, y_b, roof - 0.015), (-hwt + 0.02, y_b, roof - 0.015),
                   (0.20, 0.19, 0.18, 1.0), outward=(0, 0, -1))
        for sx in (-1, 1):
            inter.quad((sx * (hwb - 0.03), cf, belt), (sx * (hwb - 0.03), cf - 0.11, belt),
                       (sx * (hwt - 0.03), y_b - 0.11, roof), (sx * (hwt - 0.03), y_b, roof),
                       interior, outward=(-sx, 0, 0))
    shell = NodePath("shell")
    for name, mb in (("body", body), ("trim", trim), ("glass", glass),
                     ("lights_f", lf), ("lights_r", lr), ("interior", inter)):
        if not mb.verts:
            continue
        np_ = shell.attachNewNode(mb.to_geomnode(name))
        if name == "glass":
            np_.setTransparency(TransparencyAttrib.MAlpha)
            np_.setDepthWrite(False)
            np_.setBin("fixed", 20)
        elif name in ("lights_f", "lights_r"):
            np_.setLightOff()
        elif name == "interior":
            np_.setTwoSided(True)
    # руль: отдельный узел для вращения
    if player:
        pivot = shell.attachNewNode("sw_pos")
        pivot.setPos(ex, cf - 0.62, belt + 0.12)
        pivot.setP(-28)
        rot = pivot.attachNewNode("sw_rot")
        sw = MeshBuilder()
        seg = 16
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            for (r_in, r_out, col) in ((0.15, 0.19, (0.06, 0.06, 0.07, 1.0)),):
                pts_f = [(r_in * math.cos(a0), 0.015, r_in * math.sin(a0)),
                         (r_out * math.cos(a0), 0.015, r_out * math.sin(a0)),
                         (r_out * math.cos(a1), 0.015, r_out * math.sin(a1)),
                         (r_in * math.cos(a1), 0.015, r_in * math.sin(a1))]
                sw.quad(*pts_f, col, outward=(0, 1, 0))
                sw.quad(*[(p[0], -0.015, p[2]) for p in pts_f], col, outward=(0, -1, 0))
                sw.quad((r_out * math.cos(a0), -0.015, r_out * math.sin(a0)),
                        (r_out * math.cos(a1), -0.015, r_out * math.sin(a1)),
                        (r_out * math.cos(a1), 0.015, r_out * math.sin(a1)),
                        (r_out * math.cos(a0), 0.015, r_out * math.sin(a0)),
                        col, outward=(math.cos(a0), 0, math.sin(a0)))
        sw.box(-0.15, -0.012, -0.02, 0.15, 0.012, 0.02, (0.06, 0.06, 0.07, 1.0))
        sw.box(-0.02, -0.012, -0.15, 0.02, 0.012, 0.0, (0.06, 0.06, 0.07, 1.0))
        swn = rot.attachNewNode(sw.to_geomnode("steering_wheel"))
        swn.setTwoSided(True)
    return shell


def _wheel_proto(radius, width, side):
    key = (round(radius, 3), round(width, 3), side)
    if key in _WHEELS:
        return _WHEELS[key]
    tire, rim = MeshBuilder(), MeshBuilder()
    x0 = -width / 2
    tire.cylinder((x0, 0, 0), radius, radius, width, 18, (0.035, 0.035, 0.04, 1.0), axis="x",
                  caps=(True, True))
    rr = radius * 0.66
    xo = side * (width / 2 + 0.004)
    rim.disc((xo, 0, 0), rr, 18, SILVER, (side, 0, 0))
    rim.disc((xo + side * 0.001, 0, 0), rr * 0.22, 10, (0.15, 0.15, 0.17, 1.0), (side, 0, 0))
    for i in range(5):
        a = 2 * math.pi * i / 5
        c, s = math.cos(a), math.sin(a)
        px, pz = -s, c
        w = 0.035
        pts = [(xo + side * 0.002, rr * 0.2 * c + w * px, rr * 0.2 * s + w * pz),
               (xo + side * 0.002, rr * 0.95 * c + w * 1.3 * px, rr * 0.95 * s + w * 1.3 * pz),
               (xo + side * 0.002, rr * 0.95 * c - w * 1.3 * px, rr * 0.95 * s - w * 1.3 * pz),
               (xo + side * 0.002, rr * 0.2 * c - w * px, rr * 0.2 * s - w * pz)]
        rim.quad(*pts, (0.30, 0.30, 0.33, 1.0), outward=(side, 0, 0))
    proto = NodePath("wheel_proto")
    proto.attachNewNode(tire.to_geomnode("tire"))
    proto.attachNewNode(rim.to_geomnode("rim"))
    _WHEELS[key] = proto
    return proto


class Car:
    """Автомобиль: физическое тело + иерархия узлов Panda3D."""

    def __init__(self, parent, kind, color, taxi=False, player=False, name="car"):
        self.kind = kind
        self.spec = SPECS[kind]
        self.style = STYLES[kind]
        self.color = tuple(color)
        self.player = player
        self.dyn = VehicleDynamics(self.spec)
        self.root = parent.attachNewNode(name)
        self.chassis = self.root.attachNewNode("chassis")
        key = (kind, self.color, taxi, player)
        proto = _PROTOS.get(key)
        if proto is None:
            proto = _PROTOS[key] = _build_shell(kind, self.color, taxi, player)
        self.shell = proto.copyTo(self.chassis)
        self.shell.setY((self.spec.a - self.spec.b) / 2)
        self.body_np = self.shell.find("body")
        self.tail_np = self.shell.find("lights_r")
        self.steer_np = self.shell.find("**/sw_rot") if player else None
        self.wheels = []        # (steer_node, spin_node)
        sp, st = self.spec, self.style
        wx = st["W"] / 2 - st["ww"] / 2 - 0.02
        self.wheel_z = sp.wheel_r
        for i, (x, y) in enumerate(((-wx, sp.a), (wx, sp.a), (-wx, -sp.b), (wx, -sp.b))):
            steer = self.root.attachNewNode("wheel%d" % i)
            steer.setPos(x, y, sp.wheel_r)
            spin = _wheel_proto(sp.wheel_r, st["ww"], -1 if x < 0 else 1).copyTo(steer)
            self.wheels.append((steer, spin))
        self.eye = (-0.36 * st["W"] / 1.9, st["cab"][-1][0] - 1.0 + (sp.a - sp.b) / 2,
                    st["belt"] + 0.22)
        self._dmg_shown = -1.0
        self._braking = None
        self.visible = True

    # ------------------------------------------------------------
    def sync(self):
        """Переносит состояние физики на узлы сцены."""
        d = self.dyn
        self.root.setPos(d.x, d.y, 0.0)
        self.root.setH(math.degrees(d.h))
        self.chassis.setPos(0, 0, d.heave * 0.4)
        self.chassis.setHpr(0, math.degrees(d.pitch), math.degrees(d.roll))
        tr = d.wheel_travel()
        steer_deg = math.degrees(d.steer)
        for i, (sn, spn) in enumerate(self.wheels):
            sn.setZ(self.wheel_z - max(-0.06, min(0.06, tr[i] * 0.5)))
            if i < 2:
                sn.setH(steer_deg)
                spn.setP(-d.wheel_front)
            else:
                spn.setP(-d.wheel_rear)
        braking = d.brake > 0.05 or d.handbrake > 0.5
        if braking != self._braking and not self.tail_np.isEmpty():
            self._braking = braking
            k = 1.9 if braking else 0.7
            self.tail_np.setColorScale(k, k, k, 1)
        if self.steer_np is not None and not self.steer_np.isEmpty():
            self.steer_np.setR(-steer_deg * 7.0)
        dmg = round(d.damage_total, 2)
        if dmg != self._dmg_shown:
            self._dmg_shown = dmg
            k = 1.0 - 0.5 * dmg
            self.body_np.setColorScale(k, k, k, 1)
            # Progressive visible deformation of the body shell by impact zone.
            front = d.damage.get("front", 0.0)
            rear = d.damage.get("rear", 0.0)
            sides = d.damage.get("left", 0.0) + d.damage.get("right", 0.0)
            self.body_np.setSx(max(0.86, 1.0 - sides * 0.07))
            self.body_np.setSy(max(0.88, 1.0 - (front + rear) * 0.045))

    def set_visible(self, flag):
        if flag != self.visible:
            self.visible = flag
            if flag:
                self.root.show()
            else:
                self.root.hide()

    def destroy(self):
        self.root.removeNode()
