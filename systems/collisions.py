"""2D-столкновения: ориентированные прямоугольники (OBB) и окружности.

Модуль не зависит от Panda3D. Динамическое тело (автомобиль) должно иметь
атрибуты x, y, h, vx, vy, r, mass, inertia, hl, hw и метод
on_impact(px, py, severity, static).
"""
import math


def make_obb(cx, cy, heading, hu, hv):
    """OBB: u — ось «вперёд» (-sin h, cos h), v — ось «влево» (-cos h, -sin h)."""
    s, c = math.sin(heading), math.cos(heading)
    return (cx, cy, -s, c, -c, -s, hu, hv)


def _corners(o):
    cx, cy, ux, uy, vx, vy, hu, hv = o
    out = []
    for su in (-1, 1):
        for sv in (-1, 1):
            out.append((cx + su * hu * ux + sv * hv * vx,
                        cy + su * hu * uy + sv * hv * vy))
    return out


def _inside(o, px, py, margin=0.08):
    cx, cy, ux, uy, vx, vy, hu, hv = o
    dx, dy = px - cx, py - cy
    return (abs(dx * ux + dy * uy) <= hu + margin and
            abs(dx * vx + dy * vy) <= hv + margin)


def sat_obb(a, b):
    """SAT для двух OBB. Возвращает (глубина, nx, ny, px, py) или None.

    Нормаль направлена от b к a.
    """
    dx, dy = a[0] - b[0], a[1] - b[1]
    best = 1e18
    bn = None
    for axis in ((a[2], a[3]), (a[4], a[5]), (b[2], b[3]), (b[4], b[5])):
        ax, ay = axis
        ra = (abs(a[6] * (a[2] * ax + a[3] * ay)) +
              abs(a[7] * (a[4] * ax + a[5] * ay)))
        rb = (abs(b[6] * (b[2] * ax + b[3] * ay)) +
              abs(b[7] * (b[4] * ax + b[5] * ay)))
        dist = dx * ax + dy * ay
        overlap = ra + rb - abs(dist)
        if overlap <= 0.0:
            return None
        if overlap < best:
            best = overlap
            bn = (ax, ay) if dist >= 0 else (-ax, -ay)
    pts = [p for p in _corners(a) if _inside(b, p[0], p[1])]
    pts += [p for p in _corners(b) if _inside(a, p[0], p[1])]
    if pts:
        px = sum(p[0] for p in pts) / len(pts)
        py = sum(p[1] for p in pts) / len(pts)
    else:
        px, py = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
    return best, bn[0], bn[1], px, py


def obb_vs_circle(a, ccx, ccy, r):
    """OBB против окружности. Нормаль — от окружности к OBB."""
    cx, cy, ux, uy, vx, vy, hu, hv = a
    dx, dy = ccx - cx, ccy - cy
    lu = dx * ux + dy * uy
    lv = dx * vx + dy * vy
    qu = max(-hu, min(hu, lu))
    qv = max(-hv, min(hv, lv))
    du, dv = lu - qu, lv - qv
    dist = math.hypot(du, dv)
    if dist >= r:
        return None
    if dist > 1e-6:
        nu, nv = -du / dist, -dv / dist       # от окружности к коробке
        depth = r - dist
    else:                                      # центр внутри коробки
        pu, pv = hu - abs(lu), hv - abs(lv)
        if pu < pv:
            nu, nv = (-1.0 if lu > 0 else 1.0), 0.0
            depth = pu + r
        else:
            nu, nv = 0.0, (-1.0 if lv > 0 else 1.0)
            depth = pv + r
    nx = nu * ux + nv * vx
    ny = nu * uy + nv * vy
    return depth, nx, ny, cx + qu * ux + qv * vx, cy + qu * uy + qv * vy


class StaticBox:
    __slots__ = ("obb", "height", "kind", "stamp", "x0", "y0", "x1", "y1")

    def __init__(self, cx, cy, hx, hy, height, ang, kind):
        self.obb = make_obb(cx, cy, ang, hy, hx)   # u-ось «вперёд» = +Y при ang=0
        self.height = height
        self.kind = kind
        self.stamp = 0
        pts = _corners(self.obb)
        self.x0 = min(p[0] for p in pts)
        self.x1 = max(p[0] for p in pts)
        self.y0 = min(p[1] for p in pts)
        self.y1 = max(p[1] for p in pts)


class StaticCircle:
    __slots__ = ("cx", "cy", "r", "height", "kind", "stamp", "x0", "y0", "x1", "y1")

    def __init__(self, cx, cy, r, height, kind):
        self.cx, self.cy, self.r = cx, cy, r
        self.height = height
        self.kind = kind
        self.stamp = 0
        self.x0, self.x1 = cx - r, cx + r
        self.y0, self.y1 = cy - r, cy + r


class CollisionWorld:
    """Пространственная сетка статических препятствий + решатель импульсов."""

    RESTITUTION = 0.22
    FRICTION = 0.35

    def __init__(self, cell=30.0):
        self.cell = cell
        self.grid = {}
        self.statics = []
        self._stamp = 0
        self.events = []        # (body, severity, static) за последний шаг

    # ------------------------------------------------------------ статика
    def _register(self, o):
        c = self.cell
        for ix in range(int(math.floor(o.x0 / c)), int(math.floor(o.x1 / c)) + 1):
            for iy in range(int(math.floor(o.y0 / c)), int(math.floor(o.y1 / c)) + 1):
                self.grid.setdefault((ix, iy), []).append(o)
        self.statics.append(o)

    def add_box(self, cx, cy, hx, hy, height=10.0, ang=0.0, kind="building"):
        """hx — полуразмер по X, hy — по Y (при ang=0)."""
        o = StaticBox(cx, cy, hx, hy, height, ang, kind)
        self._register(o)
        return o

    def add_circle(self, cx, cy, r, height=5.0, kind="pole"):
        o = StaticCircle(cx, cy, r, height, kind)
        self._register(o)
        return o

    def query(self, x0, y0, x1, y1):
        self._stamp += 1
        st = self._stamp
        c = self.cell
        out = []
        for ix in range(int(math.floor(x0 / c)), int(math.floor(x1 / c)) + 1):
            for iy in range(int(math.floor(y0 / c)), int(math.floor(y1 / c)) + 1):
                for o in self.grid.get((ix, iy), ()):
                    if o.stamp != st:
                        o.stamp = st
                        if o.x1 >= x0 and o.x0 <= x1 and o.y1 >= y0 and o.y0 <= y1:
                            out.append(o)
        return out

    # ------------------------------------------------------------ лучи
    def raycast(self, p0, p1, kinds=("building",)):
        """Луч p0->p1 (x,y,z). Возвращает долю t (0..1) первого попадания или None."""
        x0, y0, z0 = p0
        x1, y1, z1 = p1
        cands = self.query(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        best = None
        dx, dy = x1 - x0, y1 - y0
        for o in cands:
            if o.kind not in kinds or not isinstance(o, StaticBox):
                continue
            cx, cy, ux, uy, vx, vy, hu, hv = o.obb
            ox, oy = x0 - cx, y0 - cy
            lo_u, lo_v = ox * ux + oy * uy, ox * vx + oy * vy
            ld_u, ld_v = dx * ux + dy * uy, dx * vx + dy * vy
            tmin, tmax = 0.0, 1.0
            ok = True
            for lo, ld, h in ((lo_u, ld_u, hu), (lo_v, ld_v, hv)):
                if abs(ld) < 1e-9:
                    if abs(lo) > h:
                        ok = False
                        break
                else:
                    ta, tb = (-h - lo) / ld, (h - lo) / ld
                    if ta > tb:
                        ta, tb = tb, ta
                    tmin, tmax = max(tmin, ta), min(tmax, tb)
                    if tmin > tmax:
                        ok = False
                        break
            if not ok:
                continue
            if z0 + (z1 - z0) * tmin > o.height:
                continue
            if best is None or tmin < best:
                best = tmin
        return best

    # ------------------------------------------------------------ решатель
    def _resolve(self, A, B, nx, ny, depth, px, py, static):
        """Импульсное разрешение контакта. Нормаль — от B к A. B=None: статика."""
        invA = 1.0 / A.mass
        invIA = 1.0 / A.inertia
        if B is None:
            invB = invIB = 0.0
        else:
            invB = 1.0 / B.mass
            invIB = 1.0 / B.inertia
        total = invA + invB
        corr = max(depth - 0.005, 0.0) * 0.85
        if B is None:
            A.x += nx * corr
            A.y += ny * corr
        else:
            A.x += nx * corr * invA / total
            A.y += ny * corr * invA / total
            B.x -= nx * corr * invB / total
            B.y -= ny * corr * invB / total
        rax, ray = px - A.x, py - A.y
        vax, vay = A.vx - A.r * ray, A.vy + A.r * rax
        if B is None:
            rbx = rby = 0.0
            vbx = vby = 0.0
        else:
            rbx, rby = px - B.x, py - B.y
            vbx, vby = B.vx - B.r * rby, B.vy + B.r * rbx
        rvx, rvy = vax - vbx, vay - vby
        vn = rvx * nx + rvy * ny
        if vn >= 0.0:
            return
        e = self.RESTITUTION if -vn > 1.5 else 0.0
        ca = rax * ny - ray * nx
        cb = rbx * ny - rby * nx
        denom = invA + invB + ca * ca * invIA + cb * cb * invIB
        j = -(1.0 + e) * vn / denom
        A.vx += j * nx * invA
        A.vy += j * ny * invA
        A.r += (rax * (j * ny) - ray * (j * nx)) * invIA
        if B is not None:
            B.vx -= j * nx * invB
            B.vy -= j * ny * invB
            B.r -= (rbx * (j * ny) - rby * (j * nx)) * invIB
        # трение вдоль поверхности контакта
        tx, ty = rvx - vn * nx, rvy - vn * ny
        tl = math.hypot(tx, ty)
        if tl > 1e-4:
            tx, ty = tx / tl, ty / tl
            ca = rax * ty - ray * tx
            cb = rbx * ty - rby * tx
            dt_ = invA + invB + ca * ca * invIA + cb * cb * invIB
            jt = max(-self.FRICTION * j, min(self.FRICTION * j, -(rvx * tx + rvy * ty) / dt_))
            A.vx += jt * tx * invA
            A.vy += jt * ty * invA
            A.r += (rax * (jt * ty) - ray * (jt * tx)) * invIA
            if B is not None:
                B.vx -= jt * tx * invB
                B.vy -= jt * ty * invB
                B.r -= (rbx * (jt * ty) - rby * (jt * tx)) * invIB
        severity = -vn
        A.on_impact(px, py, severity, static)
        if B is not None:
            B.on_impact(px, py, severity, False)
        self.events.append((A, B, severity))

    def step(self, bodies):
        """Один шаг: тело-статика и тело-тело. bodies — список динамических тел."""
        self.events = []
        for A in bodies:
            ext = A.hl + 0.2
            obb = make_obb(A.x, A.y, A.h, A.hl, A.hw)
            for o in self.query(A.x - ext, A.y - ext, A.x + ext, A.y + ext):
                if isinstance(o, StaticBox):
                    res = sat_obb(obb, o.obb)
                else:
                    res = obb_vs_circle(obb, o.cx, o.cy, o.r)
                if res is None:
                    continue
                depth, nx, ny, px, py = res
                self._resolve(A, None, nx, ny, depth, px, py, True)
                obb = make_obb(A.x, A.y, A.h, A.hl, A.hw)
        n = len(bodies)
        for i in range(n):
            A = bodies[i]
            for j in range(i + 1, n):
                B = bodies[j]
                lim = A.hl + B.hl
                if abs(A.x - B.x) > lim or abs(A.y - B.y) > lim:
                    continue
                res = sat_obb(make_obb(A.x, A.y, A.h, A.hl, A.hw),
                              make_obb(B.x, B.y, B.h, B.hl, B.hw))
                if res is None:
                    continue
                depth, nx, ny, px, py = res
                self._resolve(A, B, nx, ny, depth, px, py, False)
        return self.events
