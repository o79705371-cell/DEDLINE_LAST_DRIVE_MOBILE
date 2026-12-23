"""Дороги: проспект, поперечные улицы, кварталы-тротуары, бордюры, разметка."""
import config
from engine.meshutil import MeshBuilder, MeshGroups

CURB_COLOR = (0.62, 0.61, 0.58, 1.0)
WHITE = (0.86, 0.86, 0.80, 1.0)
UP = (0.0, 0.0, 1.0)


class RoadNetwork:
    def __init__(self, parent, textures):
        self.parent = parent
        self.textures = textures
        self.blocks = config.block_ranges()
        self.median_segments = []      # (y0, y1) газонов между перекрёстками
        self.map_rects = []            # для миникарты: (x0, y0, x1, y1, цвет)

    def build(self):
        g = MeshGroups()
        mark = MeshBuilder()
        A, SW = config.AVENUE_HALF_W, config.STREET_HALF_W
        Y = config.CITY_HALF_LENGTH
        X = config.CITY_HALF_WIDTH
        H = config.CURB_H

        # --- проспект
        g.get("road", "avenue").quad(
            (-A, -Y, 0.0), (A, -Y, 0.0), (A, Y, 0.0), (-A, Y, 0.0),
            (1, 1, 1, 1), outward=UP,
            uvs=((0, -Y / 16.0), (1, -Y / 16.0), (1, Y / 16.0), (0, Y / 16.0)))
        self.map_rects.append((-A, -Y, A, Y, (0.30, 0.31, 0.34)))

        # --- поперечные улицы (две «руки» от проспекта)
        for sy in config.STREET_Y:
            for sx in (-1, 1):
                xa, xb = sorted((sx * A, sx * X))
                g.get("road", "street").quad(
                    (xa, sy - SW, 0.0), (xb, sy - SW, 0.0), (xb, sy + SW, 0.0),
                    (xa, sy + SW, 0.0), (1, 1, 1, 1), outward=UP,
                    uvs=((0, xa / 16.0), (0, xb / 16.0), (1, xb / 16.0), (1, xa / 16.0)))
                self.map_rects.append((xa, sy - SW, xb, sy + SW, (0.30, 0.31, 0.34)))
                # пешеходный переход на «руке» улицы
                xc = sx * (A + 3.5)
                for k in range(13):
                    yy = sy - 6.0 + k
                    mark.quad((xc - 2.0, yy, 0.012), (xc + 2.0, yy, 0.012),
                              (xc + 2.0, yy + 0.5, 0.012), (xc - 2.0, yy + 0.5, 0.012),
                              WHITE, outward=UP)
            # переходы через проспект и стоп-линии
            for off in (-9.0, 9.0):
                yc = sy + off
                for sx in (-1, 1):
                    for k in range(10):
                        xx = sx * (2.2 + k)
                        mark.quad((xx, yc - 2.0, 0.012), (xx + 0.5 * sx, yc - 2.0, 0.012),
                                  (xx + 0.5 * sx, yc + 2.0, 0.012), (xx, yc + 2.0, 0.012),
                                  WHITE, outward=UP)
            mark.quad((1.9, sy - 13.0, 0.012), (12.1, sy - 13.0, 0.012),
                      (12.1, sy - 12.5, 0.012), (1.9, sy - 12.5, 0.012), WHITE, outward=UP)
            mark.quad((-12.1, sy + 12.5, 0.012), (-1.9, sy + 12.5, 0.012),
                      (-1.9, sy + 13.0, 0.012), (-12.1, sy + 13.0, 0.012), WHITE, outward=UP)

        # --- кварталы: приподнятые «тротуарные» плиты + бордюры
        for (j, y0, y1) in self.blocks:
            for sx in (-1, 1):
                xa, xb = sorted((sx * A, sx * X))
                ch = ("blk", j, sx)
                g.get(ch, "sidewalk").quad(
                    (xa, y0, H), (xb, y0, H), (xb, y1, H), (xa, y1, H), (1, 1, 1, 1),
                    outward=UP, uvs=((xa / 2.0, y0 / 2.0), (xb / 2.0, y0 / 2.0),
                                     (xb / 2.0, y1 / 2.0), (xa / 2.0, y1 / 2.0)))
                c = g.get(ch, None)
                xe = sx * A
                c.box(min(xe, xe + sx * 0.25), y0, 0.0, max(xe, xe + sx * 0.25), y1, H + 0.003,
                      CURB_COLOR, skip=("-z",))
                if y0 > -Y + 1:
                    c.box(xa, y0, 0.0, xb, y0 + 0.25, H + 0.003, CURB_COLOR, skip=("-z",))
                if y1 < Y - 1:
                    c.box(xa, y1 - 0.25, 0.0, xb, y1, H + 0.003, CURB_COLOR, skip=("-z",))
                self.map_rects.append((xa, y0, xb, y1, (0.47, 0.50, 0.42)))

        # --- газон-разделитель между перекрёстками
        edges = [-Y] + [v for sy in config.STREET_Y
                        for v in (sy - config.MEDIAN_GAP, sy + config.MEDIAN_GAP)] + [Y]
        m = config.MEDIAN_HALF_W
        for i in range(0, len(edges), 2):
            y0, y1 = edges[i], edges[i + 1]
            self.median_segments.append((y0, y1))
            c = g.get("median", None)
            c.box(-m, y0, 0.0, -m + 0.25, y1, H + 0.003, CURB_COLOR, skip=("-z",))
            c.box(m - 0.25, y0, 0.0, m, y1, H + 0.003, CURB_COLOR, skip=("-z",))
            c.box(-m, y0, 0.0, m, y0 + 0.25, H + 0.003, CURB_COLOR, skip=("-z",))
            c.box(-m, y1 - 0.25, 0.0, m, y1, H + 0.003, CURB_COLOR, skip=("-z",))
            g.get("median", "grass").quad(
                (-m + 0.25, y0, H + 0.01), (m - 0.25, y0, H + 0.01),
                (m - 0.25, y1, H + 0.01), (-m + 0.25, y1, H + 0.01), (1, 1, 1, 1),
                outward=UP, uvs=((0, y0 / 3.0), (1, y0 / 3.0), (1, y1 / 3.0), (0, y1 / 3.0)))

        nodes = g.build(self.parent, self.textures, "road")
        mn = self.parent.attachNewNode(mark.to_geomnode("markings"))
        mn.setDepthOffset(1)
        nodes.append(mn)
        return nodes
