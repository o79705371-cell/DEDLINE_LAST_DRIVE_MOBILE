"""Экраны: заставки, сюжетные карточки, интерфейс гаража и экран выплат после заезда."""
import math
import random

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import CardMaker, TextNode, TransparencyAttrib

import config
from config import TR
from systems import progression as P

GOLD = (1.0, 0.78, 0.22, 1)
ORANGE = (1.0, 0.55, 0.15, 1)


def _clamp01(x):
    return max(0.0, min(1.0, x))


class Screens:
    def __init__(self, base, settings, font, menus):
        self.base, self.settings, self.font, self.menus = base, settings, font, menus
        self.mode = None            # splash / story / payout / None
        self.t = 0.0
        self.nodes = []             # всё, что надо удалить при hide_all
        self.garage_frames = []
        self.desc_txt = None

    # ------------------------------------------------------------ общее
    def _txt(self, text, parent=None, pos=(0, 0), scale=0.06, fg=(1, 1, 1, 1), align=TextNode.ACenter, wrap=None,
             shadow=(0, 0, 0, 0.9)):
        kw = {}
        if wrap:
            kw["wordwrap"] = wrap
        t = OnscreenText(text=text, parent=parent or self.base.aspect2d, pos=pos, scale=scale, fg=fg,
                         shadow=shadow, align=align, font=self.font, mayChange=True, **kw)
        self.nodes.append(t)
        return t

    def _frame(self, parent, size, color):
        f = DirectFrame(parent=parent, frameColor=color, frameSize=size, relief=DGG.FLAT)
        self.nodes.append(f)
        return f

    def _card(self, parent, l, r, b, t, color):
        cm = CardMaker("c")
        cm.setFrame(l, r, b, t)
        n = parent.attachNewNode(cm.generate())
        n.setColor(*color)
        n.setTransparency(TransparencyAttrib.MAlpha)
        self.nodes.append(n)
        return n

    def hide_all(self):
        self.base.ignore("space")
        self.base.ignore("enter")
        self.base.ignore("mouse1")
        for n in self.nodes:
            try:
                n.destroy()
            except Exception:
                try:
                    n.removeNode()
                except Exception:
                    pass
        self.nodes = []
        self.garage_frames = []
        self.desc_txt = None
        self.mode = None
        self.menus.bg.setScale(1.0)

    # ------------------------------------------------------------ заставка
    def start_splash(self, on_menu, on_done):
        self.hide_all()
        self.mode = "splash"
        self.t = 0.0
        self.on_menu, self.on_done = on_menu, on_done
        self.menu_shown = False
        a2 = self.base.aspect2d
        self.sp_bg = self._frame(a2, (-4, 4, -2, 2), (0, 0, 0, 1))
        # логотип студии
        self.sp_diamond = self._frame(a2, (-0.07, 0.07, -0.07, 0.07), (0.55, 0.57, 0.62, 0))
        self.sp_diamond.setPos(0, 0, 0.2)
        self.sp_diamond.setR(45)
        self.sp_inner = self._frame(a2, (-0.035, 0.035, -0.035, 0.035), (0.9, 0.9, 0.95, 0))
        self.sp_inner.setPos(0, 0, 0.2)
        self.sp_inner.setR(45)
        self.sp_studio = self._txt("", pos=(0, 0.0), scale=0.105, fg=(0.8, 0.82, 0.88, 0))
        self.sp_line = self._card(a2, -0.5, 0.5, -0.045, -0.04, (0.6, 0.62, 0.68, 0))
        self.sp_pres = self._txt(TR("представляет", "presents", None, "przedstawia"), pos=(0, -0.14),
                                 scale=0.045, fg=(0.6, 0.62, 0.68, 0))
        # название игры
        self.sp_d = self._txt("DEADLINE", pos=(0, 0.1), scale=0.30, fg=(0.95, 0.15, 0.1, 0))
        self.sp_l = self._txt("", pos=(0, -0.13), scale=0.10, fg=(1, 0.78, 0.45, 0))
        self.sp_bar = self._card(a2, -1.2, 1.2, -0.012, 0.012, (1, 0.2, 0.1, 0))
        self.sp_bar.setZ(-0.2)
        self.sp_skip = self._txt(TR("коснитесь экрана", "tap the screen", None,
                                    "dotknij ekranu"), pos=(0, -0.92), scale=0.035,
                                 fg=(0.6, 0.62, 0.68, 0.0))
        for ev in ("space", "enter", "mouse1"):
            self.base.accept(ev, self._splash_skip)

    def _splash_skip(self):
        if self.mode == "splash":
            if self.t < 3.6:
                self.t = 3.6
            else:
                self.t = max(self.t, 7.4)

    def _update_splash(self, dt):
        t = self.t
        # --- часть 1: студия (0 .. 3.6)
        name = "GREY DISTRICT GAMES"
        a = _clamp01(t / 0.9) * (1 - _clamp01((t - 2.8) / 0.7))
        n = int(len(name) * _clamp01((t - 0.3) / 1.3))
        self.sp_studio.setText(name[:n])
        self.sp_studio.setFg((0.82, 0.84, 0.9, a))
        self.sp_line.setColor(0.6, 0.62, 0.68, a * 0.9)
        self.sp_line.setSx(_clamp01((t - 0.4) / 1.3))
        self.sp_pres.setFg((0.6, 0.62, 0.68, a * _clamp01((t - 1.4) / 0.6)))
        self.sp_diamond["frameColor"] = (0.55, 0.57, 0.62, a)
        self.sp_inner["frameColor"] = (0.9, 0.9, 0.95, a)
        self.sp_diamond.setR(45 + t * 40)
        self.sp_inner.setR(45 - t * 60)
        # --- часть 2: игра (3.6 .. 7.6)
        u = t - 3.6
        fa = _clamp01(u / 0.8) * (1 - _clamp01((u - 3.2) / 0.8))
        flick = 1.0 if (u > 1.2 or int(u * 24) % 3) else 0.55
        self.sp_d.setFg((0.95, 0.15, 0.1, fa * flick))
        self.sp_d.setPos(-0.4 * (1 - _clamp01(u / 1.2)) ** 2, 0.1)
        word = "L A S T   D R I V E"
        self.sp_l.setText(word[:int(len(word) * _clamp01((u - 0.6) / 1.2))])
        self.sp_l.setFg((1, 0.78, 0.45, fa))
        self.sp_bar.setColor(1, 0.2, 0.1, fa * 0.8)
        self.sp_bar.setSx(max(0.01, _clamp01((u - 0.3) / 0.9)))
        self.sp_skip.setFg((0.6, 0.62, 0.68, 0.7 * _clamp01((t - 1.0) / 1.0) * (1 - fa * 0 )))
        # --- затухание чёрного фона и появление меню
        if t > 7.0 and not self.menu_shown:
            self.menu_shown = True
            self.base.ignore("mouse1")
            self.on_menu()
        bg_a = 1.0 if t < 7.0 else 1.0 - _clamp01((t - 7.0) / 0.9)
        self.sp_bg["frameColor"] = (0, 0, 0, bg_a)
        if t > 8.0:
            self.mode = None
            self.hide_all()
            self.on_done()

    # ------------------------------------------------------------ сюжет
    def show_story(self, pages, on_done, heading=None):
        """pages — список строк. Печатает текст по буквам, пробел/ЛКМ — дальше, ESC — пропуск."""
        self.hide_all()
        self.mode = "story"
        self.pages, self.page, self.on_done = list(pages), 0, on_done
        self.shown = 0.0
        self.t = 0.0
        a2 = self.base.aspect2d
        self.menus.bg.show()
        self.dim = self._card(self.base.render2d, -1, 1, -1, 1, (0, 0, 0, 0.55))
        self.dim.setBin("fixed", 5)
        self.dim.setDepthTest(False)
        self.bar_t = self._card(a2, -4, 4, 0.72, 2, (0, 0, 0, 1))
        self.bar_b = self._card(a2, -4, 4, -2, -0.62, (0, 0, 0, 1))
        self.st_head = self._txt(heading or "", pos=(0, 0.52), scale=0.07, fg=GOLD)
        self.st_txt = self._txt("", pos=(0, 0.1), scale=0.065, wrap=22, fg=(0.95, 0.95, 1, 1))
        self.st_hint = self._txt(TR("ПРОБЕЛ — далее     ESC — пропустить", "SPACE — next     ESC — skip",
                                    None, "SPACJA — dalej     ESC — pomiń"),
                                 pos=(0, -0.78), scale=0.036, fg=(0.7, 0.72, 0.8, 0.9))
        self.st_cnt = self._txt("", pos=(0, -0.70), scale=0.034, fg=(0.6, 0.62, 0.7, 0.9))
        for ev in ("space", "enter", "mouse1"):
            self.base.accept(ev, self._story_next)

    def story_skip(self):
        if self.mode == "story":
            self._story_finish()

    def _story_next(self):
        if self.mode != "story":
            return
        text = self.pages[self.page]
        if self.shown < len(text):
            self.shown = float(len(text))
            return
        self.page += 1
        self.shown = 0.0
        self.t = 0.0
        if self.page >= len(self.pages):
            self._story_finish()

    def _story_finish(self):
        cb = self.on_done
        self.hide_all()
        cb()

    def _update_story(self, dt):
        self.shown += dt * 34.0
        text = self.pages[min(self.page, len(self.pages) - 1)]
        n = min(len(text), int(self.shown))
        self.st_txt.setText(text[:n])
        self.st_cnt.setText("%d / %d" % (min(self.page + 1, len(self.pages)), len(self.pages)))
        # медленное «наезжание» фона
        k = 1.0 + 0.03 * (self.page + min(1.0, self.shown / max(1, len(text))))
        self.menus.bg.setScale(k)

    # ------------------------------------------------------------ интерфейс гаража
    def show_garage(self, career, car_idx, on_buy, on_run, on_back):
        self.hide_all()
        self.mode = "garage"
        self.g_career, self.g_car, self.g_buy = career, car_idx, on_buy
        base = self.base
        mu = self.menus
        # правая панель с улучшениями
        rp = self._frame(base.a2dRightCenter, (-0.99, 0, -0.97, 0.97), (0.03, 0.04, 0.07, 0.86))
        self._txt(TR("УЛУЧШЕНИЯ", "UPGRADES", None, "ULEPSZENIA"), rp, (-0.5, 0.86), 0.07, GOLD)
        self.up_rows = {}
        for i, key in enumerate(P.UPGRADE_KEYS):
            z = 0.74 - i * 0.138
            name = self._txt("", rp, (-0.95, z), 0.043, (0.92, 0.94, 1, 1), TextNode.ALeft)
            pips = []
            for k in range(P.MAX_LEVEL):             # индикатор уровня рисуем карточками (без спецсимволов шрифта)
                x0 = -0.95 + k * 0.046
                pips.append(self._card(rp, x0, x0 + 0.037, z - 0.062, z - 0.035, (0.2, 0.22, 0.28, 1)))
            btn = mu._button(rp, "", -0.19, z - 0.012, self._buy, w=0.17, size=0.04, args=[key])
            btn.bind(DGG.WITHIN, self._desc, [key])
            self.nodes.append(btn)
            self.up_rows[key] = (name, pips, btn)
        self.desc_txt = self._txt("", rp, (-0.95, -0.80), 0.036, (0.75, 0.8, 0.9, 1), TextNode.ALeft, wrap=26)
        # левая панель — машина
        lp = self._frame(base.a2dLeftCenter, (0, 0.92, -0.97, 0.97), (0.03, 0.04, 0.07, 0.86))
        self._txt(TR("ГАРАЖ", "GARAGE", None, "GARAŻ"), lp, (0.46, 0.86), 0.09, GOLD)
        self.g_money = self._txt("", lp, (0.46, 0.74), 0.07, GOLD)
        self.g_car_name = self._txt("", lp, (0.46, 0.62), 0.05, (1, 1, 1, 1))
        self.g_car_desc = self._txt("", lp, (0.46, 0.55), 0.034, (0.75, 0.8, 0.9, 1), wrap=24)
        self.g_stats = self._txt("", lp, (0.06, 0.28), 0.038, (0.85, 0.92, 1, 1), TextNode.ALeft)
        self.g_level = self._txt("", lp, (0.46, -0.52), 0.036, (0.8, 0.82, 0.9, 1), wrap=24)
        run = mu._button(lp, TR("В ЗАЕЗД", "START RUN", None, "WYJAZD"), 0.46, -0.72, on_run, w=0.38, size=0.06)
        back = mu._button(lp, TR("НАЗАД", "BACK", None, "WRÓĆ"), 0.46, -0.88, on_back, w=0.38, size=0.05)
        self.nodes += [run, back]
        self.refresh_garage()

    def _desc(self, key, event=None):
        if self.desc_txt is not None:
            self.desc_txt.setText(P.upgrade_desc(key))

    def _buy(self, key):
        if self.g_buy(key):
            self.refresh_garage()

    def refresh_garage(self):
        c, i = self.g_career, self.g_car
        lv = P.car_levels(c, i)
        money = int(c.get("money", 0))
        self.g_money.setText("%d $" % money)
        self.g_car_name.setText(P.car_name(i))
        self.g_car_desc.setText(P.car_desc(i))
        L = c.get("level", 0)
        fm = P.DIFFICULTY.get(self.settings.get("difficulty", "normal"), P.DIFFICULTY["normal"])["fuel"]
        st = P.compute_stats(i, lv, L, fm)
        L_ = TR("л", "L", None, "l")
        m_ = TR("м", "m", None, "m")
        lines = [
            TR("Прочность", "Durability", None, "Wytrzymałość") + ": %d" % st["hp"],
            TR("Бак", "Tank", None, "Bak") + ": %d %s" % (st["tank"], L_),
            TR("Мощность", "Power", None, "Moc") + ": x%.2f" % st["torque_mul"],
            TR("Сцепление", "Grip", None, "Przyczepność") + ": x%.2f" % st["grip"],
            TR("Броня", "Armor", None, "Pancerz") + ": %d%%" % int(st["armor"] * 100),
            TR("Ускоритель", "Booster", None, "Dopalacz") + ": " + (("%d" % st["boost_cap"]) if st["boost_cap"] else "—"),
            TR("Турель", "Turret", None, "Wieżyczka") + ": " +
            (("%s %d, %s %d%s, %s %d" % (TR("урон", "dmg", None, "obr."), st["turret_dmg"],
                                         TR("дальн.", "range", None, "zasięg"), st["turret_range"], m_,
                                         TR("патр.", "ammo", None, "amunicja"), st["ammo"]))
             if st["turret"] else "—"),
        ]
        self.g_stats.setText("\n".join(lines))
        self.g_level.setText("%s %d/%d: %s\n%.1f %s" % (TR("Уровень", "Level", None, "Poziom"), L + 1,
                                                          len(P.LEVELS), P.level_name(L),
                                                          P.level_length_m(L) / 1000.0, TR("км", "km", None, "km")))
        for key, (name, pips, btn) in self.up_rows.items():
            n = lv[key]
            name.setText("%s  %d/%d" % (P.upgrade_name(key), n, P.MAX_LEVEL))
            for k, card in enumerate(pips):
                card.setColor(1.0, 0.62, 0.15, 1) if k < n else card.setColor(0.2, 0.22, 0.28, 1)
            if n >= P.MAX_LEVEL:
                btn["text"] = "MAX"
                btn["state"] = DGG.DISABLED
            else:
                cost = P.upgrade_cost(key, n)
                btn["text"] = "%d $" % cost
                btn["state"] = DGG.NORMAL if money >= cost else DGG.DISABLED

    # ------------------------------------------------------------ выплаты
    def show_payout(self, res, career, next_car_name, ending, on_garage, on_again, on_menu):
        self.hide_all()
        self.mode = "payout"
        self.t = 0.0
        a2 = self.base.aspect2d
        mu = self.menus
        dim = self._card(self.base.render2d, -1, 1, -1, 1, (0, 0, 0, 0.62))
        dim.setBin("fixed", 5)
        dim.setDepthTest(False)
        f = self._frame(a2, (-0.95, 0.95, -0.9, 0.9), (0.03, 0.04, 0.07, 0.9))
        victory = res["victory"]
        head = TR("УРОВЕНЬ ПРОЙДЕН", "LEVEL COMPLETE", None, "POZIOM UKOŃCZONY") if victory else \
            TR("ВАС СЪЕЛИ", "YOU WERE EATEN", None, "ZJEDLI CIĘ")
        self._txt(head, f, (0, 0.74), 0.11, (0.4, 1, 0.5, 1) if victory else (1, 0.25, 0.2, 1))
        sub = P.LEVELS[res["level"]]["end"]() if victory else TR(
            "Заезд окончен. Зомби не оставляют шансов.", "Run over. The horde leaves no chances.",
            None, "Przejazd zakończony. Horda nie zostawia szans.")
        self._txt(sub, f, (0, 0.62), 0.04, (0.85, 0.88, 0.95, 1), wrap=40)
        inc = res["income"]
        rows = [
            (TR("Расстояние", "Distance", None, "Dystans") + " %d %s" % (res["distance"], TR("м", "m", None, "m")), inc["distance"]),
            (TR("Заражённые", "Infected", None, "Zarażeni") + " x%d" % res["kills"], inc["kills"]),
            (TR("Разбито препятствий", "Obstacles smashed", None, "Rozbite przeszkody") + " x%d" % res["destroyed"], inc["obstacles"]),
            (TR("Прыжки", "Air time", None, "Skoki"), inc["airtime"]),
            (TR("Припасы", "Supplies", None, "Zapasy"), inc["pickups"]),
        ]
        if inc["bonus"]:
            rows.append((TR("Бонус за уровень", "Level bonus", None, "Premia za poziom"), inc["bonus"]))
        self.po_rows = []
        z = 0.42
        for label, val in rows:
            l = self._txt(label, f, (-0.8, z), 0.047, (0.9, 0.92, 1, 1), TextNode.ALeft)
            v = self._txt("+%d $" % val, f, (0.8, z), 0.047, GOLD, TextNode.ARight)
            l.hide()
            v.hide()
            self.po_rows.append((l, v))
            z -= 0.085
        self._card(f, -0.8, 0.8, z + 0.05, z + 0.055, (0.6, 0.62, 0.7, 0.8))
        mult = self._txt(TR("Сложность", "Difficulty", None, "Trudność") + " x%.2f" % res["mult"], f, (-0.8, z - 0.03), 0.04,
                         (0.7, 0.75, 0.85, 1), TextNode.ALeft)
        total = self._txt(TR("ИТОГО", "TOTAL", None, "RAZEM") + "  +%d $" % res["total"], f, (0.0, z - 0.14), 0.085, GOLD)
        cost = int(res.get("car_cost", 0))
        money_txt = TR("Деньги", "Money", None, "Pieniądze") + ": %d $" % int(career.get("money", 0))
        if cost > 0:
            money_txt = (TR("Оплата новой машины", "New car payment", None, "Zapłata za nowy samochód") +
                         ": -%d $\n" % cost + money_txt)
        bal = self._txt(money_txt, f, (0, z - 0.23), 0.045, (0.85, 0.88, 0.95, 1))
        self.po_tail = [(mult, 0), (total, 0), (bal, 0)]
        for t, _ in self.po_tail:
            t.hide()
        if victory and not ending:
            self.po_car = self._txt(TR("НОВАЯ МАШИНА: ", "NEW CAR: ", None, "NOWY SAMOCHÓD: ") + next_car_name, f, (0, -0.52), 0.05,
                                    (0.5, 0.9, 1, 1))
        elif victory and ending:
            self.po_car = self._txt(P.ending(), f, (0, -0.52), 0.042, (0.5, 0.9, 1, 1), wrap=40)
        else:
            self.po_car = self._txt("", f, (0, -0.52), 0.05)
        self.po_car.hide()
        if ending and victory:
            b1 = mu._button(f, TR("ГЛАВНОЕ МЕНЮ", "MAIN MENU", None, "MENU GŁÓWNE"), 0, -0.80, on_menu, w=0.5, size=0.05)
            self.po_btns = [b1]
        else:
            b1 = mu._button(f, TR("В ГАРАЖ", "GARAGE", None, "GARAŻ"), -0.62, -0.80, on_garage, w=0.28, size=0.045)
            b2 = mu._button(f, TR("ДАЛЬШЕ", "NEXT", None, "DALEJ") if victory else
                            TR("ЕЩЁ РАЗ", "RETRY", None, "JESZCZE RAZ"), 0.0, -0.80, on_again, w=0.28, size=0.045)
            b3 = mu._button(f, TR("МЕНЮ", "MENU", None, "MENU"), 0.62, -0.80, on_menu, w=0.28, size=0.045)
            self.po_btns = [b1, b2, b3]
        for b in self.po_btns:
            b.hide()
            self.nodes.append(b)

    def _update_payout(self, dt):
        self.t += dt
        n = int(self.t / 0.45)
        for i, (l, v) in enumerate(self.po_rows):
            if i < n:
                l.show()
                v.show()
        k = len(self.po_rows)
        if n >= k:
            for t, _ in self.po_tail:
                t.show()
        if n >= k + 2:
            self.po_car.show()
            for b in self.po_btns:
                b.show()

    # ------------------------------------------------------------ цикл
    def update(self, dt):
        if self.mode == "splash":
            self.t += dt
            self._update_splash(dt)
        elif self.mode == "story":
            self._update_story(dt)
        elif self.mode == "payout":
            self._update_payout(dt)
