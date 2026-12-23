"""Процедурная генерация геометрии: MeshBuilder и группировка по текстурам."""
import math
import random

from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData,
                          GeomVertexFormat, GeomVertexWriter)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    ln = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if ln < 1e-12:
        return (0.0, 0.0, 1.0)
    return (a[0] / ln, a[1] / ln, a[2] / ln)


_QUAD_UV = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))


class MeshBuilder:
    """Накапливает вершины (позиция, нормаль, цвет, uv) и треугольники.

    Лицевая сторона полигона — та, откуда обход вершин виден против часовой
    стрелки. Если передан outward, порядок вершин подбирается автоматически.
    """

    def __init__(self):
        self.verts = []
        self.tris = []

    # ------------------------------------------------------------ примитивы
    def poly(self, pts, color, outward=None, uvs=None, normals=None):
        pts = list(pts)
        n = _norm(_cross(_sub(pts[1], pts[0]), _sub(pts[-1], pts[0])))
        if uvs is None:
            uvs = list(_QUAD_UV) if len(pts) == 4 else [(0.0, 0.0)] * len(pts)
        else:
            uvs = list(uvs)
        nrm = list(normals) if normals is not None else None
        if outward is not None and _dot(n, outward) < 0:
            pts.reverse()
            uvs.reverse()
            if nrm is not None:
                nrm.reverse()
            n = (-n[0], -n[1], -n[2])
        if nrm is None:
            nrm = [n] * len(pts)
        c = color if len(color) == 4 else (color[0], color[1], color[2], 1.0)
        base = len(self.verts)
        for p, nn, uv in zip(pts, nrm, uvs):
            self.verts.append((p[0], p[1], p[2], nn[0], nn[1], nn[2],
                               c[0], c[1], c[2], c[3], uv[0], uv[1]))
        for i in range(1, len(pts) - 1):
            self.tris.append((base, base + i, base + i + 1))

    def quad(self, p0, p1, p2, p3, color, outward=None, uvs=None, normals=None):
        self.poly((p0, p1, p2, p3), color, outward, uvs, normals)

    def box(self, x0, y0, z0, x1, y1, z1, color, uv_scale=0.25, skip=()):
        """Параллелепипед по двум углам. skip — граничные грани, например '-z'."""
        s = uv_scale
        faces = {
            "+x": ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (1, 0, 0)),
            "-x": ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (-1, 0, 0)),
            "+y": ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (0, 1, 0)),
            "-y": ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0)),
            "+z": ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1)),
            "-z": ((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), (0, 0, -1)),
        }
        for name, (a, b, c, d, n) in faces.items():
            if name in skip:
                continue
            if name[1] == "x":
                uv = [(p[1] * s, p[2] * s) for p in (a, b, c, d)]
            elif name[1] == "y":
                uv = [(p[0] * s, p[2] * s) for p in (a, b, c, d)]
            else:
                uv = [(p[0] * s, p[1] * s) for p in (a, b, c, d)]
            self.poly((a, b, c, d), color, outward=n, uvs=uv, normals=[n] * 4)

    def cylinder(self, c, r0, r1, length, seg, color, axis="z",
                 caps=(True, True), uv_scale=1.0):
        """Цилиндр/конус; c — центр основания, ось задаётся axis ('x','y','z')."""
        cx, cy, cz = c

        def mv(a, b, t):
            if axis == "z":
                return (a, b, t)
            if axis == "x":
                return (t, a, b)
            return (a, t, b)

        def mp(a, b, t):
            v = mv(a, b, t)
            return (cx + v[0], cy + v[1], cz + v[2])

        for i in range(seg):
            a0 = 2 * math.pi * i / seg
            a1 = 2 * math.pi * (i + 1) / seg
            c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            cm, sm = math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2)
            p0 = mp(r0 * c0, r0 * s0, 0.0)
            p1 = mp(r0 * c1, r0 * s1, 0.0)
            p2 = mp(r1 * c1, r1 * s1, length)
            p3 = mp(r1 * c0, r1 * s0, length)
            n0 = mv(c0, s0, 0.0)
            n1 = mv(c1, s1, 0.0)
            uv = ((i / seg * uv_scale, 0.0), ((i + 1) / seg * uv_scale, 0.0),
                  ((i + 1) / seg * uv_scale, uv_scale), (i / seg * uv_scale, uv_scale))
            self.poly((p0, p1, p2, p3), color, outward=mv(cm, sm, 0.0), uvs=uv,
                      normals=[n0, n1, n1, n0])
        if caps[0] and r0 > 1e-6:
            ring = [mp(r0 * math.cos(2 * math.pi * i / seg),
                       r0 * math.sin(2 * math.pi * i / seg), 0.0) for i in range(seg)]
            self.poly(ring, color, outward=mv(0, 0, -1), uvs=[(0.0, 0.0)] * seg)
        if caps[1] and r1 > 1e-6:
            ring = [mp(r1 * math.cos(2 * math.pi * i / seg),
                       r1 * math.sin(2 * math.pi * i / seg), length) for i in range(seg)]
            self.poly(ring, color, outward=mv(0, 0, 1), uvs=[(0.0, 0.0)] * seg)

    def sphere(self, c, rad, seg, rings, color, jitter=0.0, rng=None):
        """Эллипсоид со сглаженными нормалями. jitter — разброс яркости граней."""
        cx, cy, cz = c
        rx, ry, rz = rad
        rnd = rng or random

        def P(th, ph):
            return (cx + rx * math.cos(ph) * math.cos(th),
                    cy + ry * math.cos(ph) * math.sin(th),
                    cz + rz * math.sin(ph))

        def N(th, ph):
            return _norm((math.cos(ph) * math.cos(th) / rx,
                          math.cos(ph) * math.sin(th) / ry,
                          math.sin(ph) / rz))

        for j in range(rings):
            ph0 = math.pi * j / rings - math.pi / 2
            ph1 = math.pi * (j + 1) / rings - math.pi / 2
            for i in range(seg):
                th0 = 2 * math.pi * i / seg
                th1 = 2 * math.pi * (i + 1) / seg
                col = color
                if jitter:
                    k = 1.0 + (rnd.random() - 0.5) * 2 * jitter
                    col = (min(1.0, color[0] * k), min(1.0, color[1] * k),
                           min(1.0, color[2] * k), 1.0)
                pts = (P(th0, ph0), P(th1, ph0), P(th1, ph1), P(th0, ph1))
                nr = [N(th0, ph0), N(th1, ph0), N(th1, ph1), N(th0, ph1)]
                mid = N((th0 + th1) / 2, (ph0 + ph1) / 2)
                uv = ((i / seg, j / rings), ((i + 1) / seg, j / rings),
                      ((i + 1) / seg, (j + 1) / rings), (i / seg, (j + 1) / rings))
                self.poly(pts, col, outward=mid, uvs=uv, normals=nr)

    def disc(self, c, r, seg, color, normal):
        """Плоский диск, повёрнутый к нормали (ось x/y/z по знаку нормали)."""
        cx, cy, cz = c
        ax = max(range(3), key=lambda i: abs(normal[i]))
        pts = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            u, v = r * math.cos(a), r * math.sin(a)
            if ax == 0:
                pts.append((cx, cy + u, cz + v))
            elif ax == 1:
                pts.append((cx + u, cy, cz + v))
            else:
                pts.append((cx + u, cy + v, cz))
        self.poly(pts, color, outward=normal)

    # ------------------------------------------------------------ вывод
    def to_geomnode(self, name="mesh"):
        n = len(self.verts)
        vdata = GeomVertexData(name, GeomVertexFormat.getV3n3c4t2(), Geom.UHStatic)
        vdata.setNumRows(n)
        vw = GeomVertexWriter(vdata, "vertex")
        nw = GeomVertexWriter(vdata, "normal")
        cw = GeomVertexWriter(vdata, "color")
        tw = GeomVertexWriter(vdata, "texcoord")
        for v in self.verts:
            vw.addData3f(v[0], v[1], v[2])
            nw.addData3f(v[3], v[4], v[5])
            cw.addData4f(v[6], v[7], v[8], v[9])
            tw.addData2f(v[10], v[11])
        prim = GeomTriangles(Geom.UHStatic)
        prim.setIndexType(Geom.NT_uint32)
        for a, b, c in self.tris:
            prim.addVertices(a, b, c)
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        node = GeomNode(name)
        node.addGeom(geom)
        return node


class MeshGroups:
    """Набор MeshBuilder'ов, сгруппированных по (чанк, текстура).

    Чанки нужны для отсечения невидимого, текстурные группы — чтобы число
    вызовов отрисовки было небольшим.
    """

    def __init__(self):
        self.groups = {}

    def get(self, chunk, tex=None):
        key = (chunk, tex)
        b = self.groups.get(key)
        if b is None:
            b = self.groups[key] = MeshBuilder()
        return b

    def build(self, parent, textures, name="geo"):
        """Создаёт узлы под parent. Ключ 'unlit' — объекты без освещения."""
        nodes = []
        for (chunk, tex), b in self.groups.items():
            if not b.verts:
                continue
            gn = b.to_geomnode("%s-%s-%s" % (name, chunk, tex))
            np_ = parent.attachNewNode(gn)
            if tex == "unlit":
                np_.setLightOff()
            elif tex is not None:
                np_.setTexture(textures.get(tex), 1)
            nodes.append(np_)
        return nodes
