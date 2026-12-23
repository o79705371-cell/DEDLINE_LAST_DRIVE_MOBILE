"""Меню: главное, настройки графики и управления, пауза, экран загрузки."""
import numpy as np
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame, DirectSlider
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import CardMaker, TextNode

import config
from config import T, TR
from systems.progression import DIFFICULTY_ORDER, difficulty_label
from engine.textures import array_to_texture

BTN_COLORS = ((0.12, 0.14, 0.20, 0.95), (0.85, 0.30, 0.10, 1.0),
              (0.18, 0.40, 0.85, 1.0), (0.25, 0.25, 0.25, 0.5))
SHADOWS = [("off", "Выкл"), ("low", "Низкие"), ("medium", "Средние"), ("high", "Высокие")]
TIMES = [("dusk", "Сумерки"), ("night", "Ночь"), ("dawn", "Рассвет")]
ACTIONS = [("throttle", "Газ"), ("brake", "Тормоз / назад"), ("left", "Руль влево"),
           ("right", "Руль вправо"), ("handbrake", "Ручной тормоз"),
           ("reset", "Рестарт машины"), ("camera", "Смена камеры"), ("boost", "Ускоритель")]


def make_menu_background(w=1280, h=720):
    """Вечерний силуэт города с дорогой — фон меню."""
    rng = np.random.default_rng(5)
    img = np.ones((h, w, 4))
    hor = int(h * 0.60)
    top = np.array([0.04, 0.07, 0.20])
    low = np.array([0.95, 0.45, 0.20])
    for row in range(hor):
        t = (row / hor) ** 1.6
        img[row, :, :3] = top * (1 - t) + low * t
    ys, xs = np.mgrid[0:hor, 0:w]
    glow = np.exp(-(((xs - w * 0.62) / (w * 0.30)) ** 2 + ((ys - hor) / (h * 0.22)) ** 2))
    img[:hor, :, :3] += glow[..., None] * np.array([0.35, 0.18, 0.05])
    x = 0
    while x < w:
        bw = int(rng.integers(40, 120))
        bh = int(rng.integers(60, 300))
        col = np.array([0.03, 0.04, 0.07]) * (1 + rng.random() * 0.6)
        img[hor - bh:hor, x:x + bw, :3] = col
        for wy in range(hor - bh + 10, hor - 8, 16):
            for wx in range(x + 6, x + bw - 6, 12):
                if rng.random() < 0.35:
                    img[wy:wy + 6, wx:wx + 5, :3] = np.array([0.95, 0.75, 0.35]) * (0.6 + 0.4 * rng.random())
        x += bw + int(rng.integers(0, 6))
    for row in range(hor, h):
        t = (row - hor) / (h - hor)
        half = w * (0.03 + 0.55 * t)
        shade = 0.06 + 0.05 * t
        img[row, :, :3] = np.array([0.03, 0.04, 0.05])
        l, r = int(w * 0.5 - half), int(w * 0.5 + half)
        img[row, max(0, l):min(w, r), :3] = np.array([shade, shade, shade * 1.1])
        if int(t * 40) % 3 != 0:
            lw = max(1, int(w * 0.004 * (0.3 + 2.5 * t)))
            img[row, int(w * 0.5) - lw:int(w * 0.5) + lw, :3] = np.array([0.85, 0.82, 0.55])
    vig = np.hypot((np.arange(w)[None, :] - w / 2) / (w / 2), (np.arange(h)[:, None] - h / 2) / (h / 2))
    img[..., :3] *= np.clip(1.15 - 0.45 * vig, 0.3, 1.0)[..., None]
    return img


def _vname(settings_key, options, value):
    for k, label in options:
        if k == value:
            return T(label)
    return str(value)


class MenuSystem:
    def __init__(self, base, settings, font, callbacks):
        self.base = base
        self.settings = settings
        self.font = font
        self.cb = callbacks
        self.frames = {}
        self.capturing = None
        self.current = None
        self.back_to = "main"
        self.key_buttons = {}
        self.error_txt = OnscreenText(text="", parent=base.aspect2d, pos=(0, -0.88), scale=0.038,
                                       fg=(1, 0.35, 0.25, 1), shadow=(0, 0, 0, 0.9),
                                       align=TextNode.ACenter, font=self.font, mayChange=True)
        self.error_txt.hide()
        cm = CardMaker("menubg")
        cm.setFrame(-1, 1, -1, 1)
        self.bg = base.render2d.attachNewNode(cm.generate())
        self.bg.setTexture(array_to_texture("menu_bg", make_menu_background(), repeat=False,
                                            aniso=1))
        self.bg.setBin("background", 0)
        self.bg.setDepthWrite(False)
        self.bg.hide()
        self._build_main()
        self._build_pause()
        self._build_graphics()
        self._build_gameplay()
        self._build_controls()
        self._build_loading()
        self.hide_all()

    # ------------------------------------------------------------ виджеты
    def _frame(self, name, size=(-0.85, 0.85, -0.8, 0.8), color=(0.04, 0.05, 0.08, 0.86)):
        f = DirectFrame(parent=self.base.aspect2d, frameColor=color, frameSize=size,
                        relief=DGG.FLAT)
        f.hide()
        self.frames[name] = f
        return f

    def _title(self, parent, text, z, scale=0.12, color=(1, 0.62, 0.15, 1)):
        return OnscreenText(text=T(text), parent=parent, pos=(0, z), scale=scale, fg=color,
                            shadow=(0, 0, 0, 0.9), align=TextNode.ACenter, font=self.font,
                            mayChange=False)

    def _text(self, parent, text, x, z, scale=0.05, align=TextNode.ALeft, fg=(0.9, 0.93, 1, 1)):
        return OnscreenText(text=T(text), parent=parent, pos=(x, z), scale=scale, fg=fg,
                            align=align, font=self.font, mayChange=True)

    def _button(self, parent, text, x, z, cmd, w=0.62, size=0.055, args=()):
        return DirectButton(parent=parent, text=T(text), text_scale=size, text_pos=(0, -size * 0.32),
                            text_fg=(1, 1, 1, 1), text_font=self.font,
                            frameSize=(-w, w, -0.058, 0.068), frameColor=BTN_COLORS,
                            relief=DGG.FLAT, pos=(x, 0, z), command=cmd, extraArgs=list(args),
                            rolloverSound=None, clickSound=None, pressEffect=1)

    def _cycle(self, parent, label, z, options, key, on_change=None, w=0.74):
        """Кнопка, по клику переключающая значение настройки по кругу."""
        keys = [k for k, _ in options]
        btn = {}

        def text():
            return "%s: %s" % (T(label), _vname(key, options, self.settings[key]))

        def click():
            cur = self.settings[key]
            i = keys.index(cur) if cur in keys else -1
            self.settings[key] = keys[(i + 1) % len(keys)]
            btn["w"]["text"] = text()
            if on_change:
                on_change()
        btn["w"] = self._button(parent, text(), 0, z, click, w=w, size=0.05)
        return btn["w"]

    def _slider(self, parent, label, z, lo, hi, key, fmt, step=1.0):
        self._text(parent, label, -0.78, z - 0.012, 0.045)
        val = self._text(parent, fmt(self.settings[key]), 0.78, z - 0.012, 0.045, TextNode.ARight)
        s = DirectSlider(parent=parent, range=(lo, hi), value=self.settings[key], pageSize=step,
                         pos=(0.12, 0, z), scale=1.0, frameSize=(-0.36, 0.36, -0.012, 0.012),
                         frameColor=(0.2, 0.22, 0.3, 1), thumb_relief=DGG.FLAT,
                         thumb_frameSize=(-0.022, 0.022, -0.04, 0.04),
                         thumb_frameColor=(0.95, 0.55, 0.15, 1))

        def changed():
            v = s["value"]
            v = round(v / step) * step
            self.settings[key] = int(v) if step >= 1 else round(v, 3)
            val.setText(fmt(self.settings[key]))
        s["command"] = changed
        return s

    # ------------------------------------------------------------ экраны
    def _build_main(self):
        f = self._frame("main", (-0.62, 0.62, -0.68, 0.34))
        f.setPos(0, 0, -0.1)
        self.title_main = OnscreenText(text="DEADLINE: LAST DRIVE", parent=self.base.aspect2d, pos=(0, 0.62),
                                       scale=0.2, fg=(1, 0.62, 0.15, 1), shadow=(0, 0, 0, 0.9),
                                       align=TextNode.ACenter, font=self.font, mayChange=False)
        self.title_main.hide()
        self.sub_main = OnscreenText(text=T("ПОСЛЕДНЯЯ ДОРОГА. НИКАКИХ ПРАВИЛ."), parent=self.base.aspect2d,
                                     pos=(0, 0.5), scale=0.055, fg=(0.85, 0.9, 1, 1),
                                     align=TextNode.ACenter, font=self.font, mayChange=False)
        self.sub_main.hide()
        self.play_btn = self._button(f, "Играть", 0, 0.24, lambda: self.cb["play"]())
        self._button(f, "Гараж и улучшения", 0, 0.10, lambda: self.cb["garage"]())
        self._button(f, "Настройки графики", 0, -0.04, lambda: self.show("graphics", "main"))
        self._button(f, TR("Звук и геймплей", "Audio & gameplay", None, "Dźwięk i gra"), 0, -0.18,
                     lambda: self.show("gameplay", "main"))
        self._button(f, "Выход", 0, -0.46, lambda: self.cb["quit"]())
        self.stats_txt = self._text(f, "", 0, -0.58, 0.04, TextNode.ACenter, (0.75, 0.8, 0.9, 1))

    def _build_pause(self):
        f = self._frame("pause", (-0.62, 0.62, -0.72, 0.55))
        self._title(f, "ПАУЗА", 0.38, 0.13)
        self._button(f, "Продолжить", 0, 0.2, lambda: self.cb["resume"]())
        self._button(f, "Настройки графики", 0, 0.06, lambda: self.show("graphics", "pause"))
        self._button(f, TR("Звук и геймплей", "Audio & gameplay", None, "Dźwięk i gra"), 0, -0.08,
                     lambda: self.show("gameplay", "pause"))
        self._button(f, "В главное меню", 0, -0.36, lambda: self.cb["main_menu"]())
        self._button(f, "Выход из игры", 0, -0.50, lambda: self.cb["quit"]())

    def _build_gameplay(self):
        f = self._frame("gameplay", (-0.9, 0.9, -0.82, 0.82))
        self._title(f, TR("ЗВУК И ГЕЙМПЛЕЙ", "AUDIO & GAMEPLAY", None, "DŹWIĘK I GRA"), 0.64, 0.085)
        z = 0.44
        self._slider(f, TR("Громкость музыки", "Music volume", None, "Głośność muzyki"), z, 0, 1,
                     "music_volume", lambda v: "%d%%" % round(v * 100), 0.05)
        z -= 0.13
        self._slider(f, TR("Громкость эффектов", "Effects volume", None, "Głośność efektów"), z, 0, 1,
                     "sfx_volume", lambda v: "%d%%" % round(v * 100), 0.05)
        z -= 0.14
        diff_opts = [(k, difficulty_label(k)) for k in DIFFICULTY_ORDER]
        self._cycle(f, TR("Сложность", "Difficulty", None, "Poziom trudności"), z, diff_opts, "difficulty")
        z -= 0.12
        self._cycle(f, TR("Тряска камеры", "Camera shake", None, "Drżenie kamery"), z,
                    [(True, T("Вкл")), (False, T("Выкл"))], "camera_shake")
        z -= 0.12
        z -= 0.02
        self._text(f, TR("Сложность меняет число зомби, урон, расход топлива и награду.",
                          "Difficulty changes zombie count, damage, fuel use and rewards.",
                          None,
                          "Poziom trudności zmienia liczbę zombie, obrażenia, zużycie paliwa i nagrody."),
                   0, z, 0.034, TextNode.ACenter, (0.7, 0.75, 0.85, 1))
        self.reset_armed = False
        self.reset_btn = self._button(f, TR("Сбросить прогресс кампании", "Reset campaign progress",
                                             None, "Zresetuj postęp kampanii"),
                                      0, -0.48, self._reset_progress, w=0.74, size=0.045)
        self._button(f, "Назад", 0, -0.68, lambda: self._leave(False), w=0.5)

    def _reset_progress(self):
        if not self.reset_armed:
            self.reset_armed = True
            self.reset_btn["text"] = TR("НАЖМИТЕ ЕЩЁ РАЗ ДЛЯ СБРОСА!", "CLICK AGAIN TO CONFIRM!",
                                         None, "KLIKNIJ PONOWNIE!")
            return
        self.reset_armed = False
        self.settings["career"] = dict(config.DEFAULT_SETTINGS["career"])
        self.settings["career"]["cars"] = {}
        self.settings["intro_seen"] = False          # сюжет объясняем заново
        self.cb["save"]()
        self.reset_btn["text"] = TR("Прогресс сброшен", "Progress reset", None, "Postęp zresetowany")

    def _build_graphics(self):
        f = self._frame("graphics", (-0.9, 0.9, -0.86, 0.86))
        self._title(f, "НАСТРОЙКИ ГРАФИКИ", 0.68, 0.085)
        z = 0.52
        self.language_btn = self._button(f, "%s: %s" % (T("Язык"), dict(config.LANGUAGES).get(self.settings.get("language", "en"), "English")),
                                         0, z, self._cycle_language, w=0.74, size=0.05)
        z -= 0.115
        self._cycle(f, "Тени", z, SHADOWS, "shadows")
        z -= 0.115
        self._cycle(f, "Сглаживание (с перезапуском)", z, [(True, "Вкл"), (False, "Выкл")], "antialias")
        z -= 0.115
        self._cycle(f, "Время суток", z, TIMES, "time_of_day")
        z -= 0.13
        self._slider(f, T("Дальность прорисовки"), z, 300, 1500, "draw_distance",
                     lambda v: "%d %s" % (v, T("м")), 50)
        z -= 0.115
        self._slider(f, T("Угол обзора (FOV)"), z, 55, 100, "fov", lambda v: "%d°" % v, 1)
        self._button(f, "Применить и назад", 0, -0.76, lambda: self._leave(True), w=0.62)

    def _cycle_language(self):
        langs = [code for code, _ in config.LANGUAGES]
        current = self.settings.get("language", "en")
        idx = langs.index(current) if current in langs else 0
        self.settings["language"] = langs[(idx + 1) % len(langs)]
        config.LANGUAGE = self.settings["language"]
        self.cb["save"]()
        self.rebuild()
        self.show("graphics", self.back_to)

    def rebuild(self):
        """Recreate menu widgets so every visible label uses the new language."""
        for frame in self.frames.values():
            frame.destroy()
        self.frames = {}
        self.key_buttons = {}
        self.title_main.destroy()
        self.sub_main.destroy()
        self._build_main()
        self._build_pause()
        self._build_graphics()
        self._build_gameplay()
        self._build_controls()
        self._build_loading()
        self.hide_all()
        if "language" in self.cb:
            self.cb["language"]()

    def show_error(self, message):
        self.error_txt.setText(message)
        self.error_txt.show()

    def _build_controls(self):
        f = self._frame("controls", (-0.9, 0.9, -0.9, 0.86))
        self._title(f, "НАСТРОЙКИ УПРАВЛЕНИЯ", 0.7, 0.085)
        z = 0.55
        for action, label in ACTIONS:
            self._text(f, label, -0.78, z - 0.015, 0.05)
            b = self._button(f, config.key_label(self.settings["keys"][action]), 0.45, z,
                             self._begin_capture, w=0.32, size=0.045, args=[action])
            self.key_buttons[action] = b
            z -= 0.098
        self._text(f, "ESC — пауза (не меняется)", -0.78, z - 0.01, 0.04, fg=(0.7, 0.75, 0.85, 1))
        z -= 0.11
        self._slider(f, T("Чувствительность мыши"), z, 0.03, 0.4, "mouse_sensitivity",
                     lambda v: "%.2f" % v, 0.01)
        z -= 0.11
        self._cycle(f, "Инверсия мыши по Y", z, [(False, "Выкл"), (True, "Вкл")], "invert_y")
        z -= 0.115
        self._cycle(f, "Подсказки управления", z, [(True, "Показывать"), (False, "Скрыть")],
                    "show_hints")
        self._button(f, "По умолчанию", -0.42, -0.8, self._reset_keys, w=0.4, size=0.045)
        self._button(f, "Назад", 0.42, -0.8, lambda: self._leave(False), w=0.4, size=0.045)
        self.capture_txt = self._text(f, "", 0, -0.7, 0.05, TextNode.ACenter, (1, 0.8, 0.3, 1))

    def _build_loading(self):
        f = self._frame("loading", (-0.7, 0.7, -0.22, 0.22))
        self._title(f, "ЗАГРУЗКА", 0.08, 0.1)
        self.load_txt = self._text(f, "", 0, -0.04, 0.045, TextNode.ACenter)
        cm = CardMaker("pb_bg")
        cm.setFrame(-0.55, 0.55, -0.14, -0.1)
        bgc = f.attachNewNode(cm.generate())
        bgc.setColor(0.15, 0.17, 0.24, 1)
        cm = CardMaker("pb")
        cm.setFrame(0, 1, -0.14, -0.1)
        self.load_bar = f.attachNewNode(cm.generate())
        self.load_bar.setColor(0.95, 0.55, 0.15, 1)
        self.load_bar.setPos(-0.55, 0, 0)
        self.load_bar.setSx(0.001)

    # ------------------------------------------------------------ поведение
    def set_loading(self, text, frac):
        self.load_txt.setText(T(text))
        self.load_bar.setSx(max(0.001, 1.1 * frac))

    def _leave(self, apply_gfx):
        if self.capturing:
            self._end_capture()
        self.cb["apply"]()
        self.cb["save"]()
        self.show(self.back_to)

    def _reset_keys(self):
        self.settings["keys"] = dict(config.DEFAULT_SETTINGS["keys"])
        self.refresh_keys()

    def refresh_keys(self):
        for a, b in self.key_buttons.items():
            b["text"] = config.key_label(self.settings["keys"][a])
        self.cb["hints"]()

    def _begin_capture(self, action):
        if self.capturing:
            self._end_capture()
        self.capturing = action
        self.key_buttons[action]["text"] = "..."
        self.capture_txt.setText(T("Нажмите новую клавишу (ESC — отмена)"))
        self.base.buttonThrowers[0].node().setButtonDownEvent("menu-any-key")
        self.base.accept("menu-any-key", self._captured)

    def _captured(self, name):
        if name.startswith("mouse") or name.startswith("wheel") or name in ("", "f3"):
            return
        action = self.capturing
        if action is None:
            return
        if name != "escape":
            self.settings["keys"][action] = name
        self._end_capture()

    def _end_capture(self):
        self.capturing = None
        self.base.buttonThrowers[0].node().setButtonDownEvent("")
        self.base.ignore("menu-any-key")
        self.capture_txt.setText("")
        self.refresh_keys()

    def hide_all(self):
        for f in self.frames.values():
            f.hide()
        self.bg.hide()
        self.title_main.hide()
        self.sub_main.hide()
        self.current = None

    def show(self, name, back_to=None):
        self.hide_all()
        self.error_txt.hide()
        if back_to:
            self.back_to = back_to
        self.current = name
        self.frames[name].show()
        if name == "main":
            self.bg.show()
            self.title_main.show()
            self.sub_main.show()
            st = self.settings["stats"]
            car = self.settings.get("career", {})
            self.stats_txt.setText(T("Рекорд скорости: %d км/ч   Пройдено: %.1f км") %
                                   (st["best_speed"], st["distance_km"]) +
                                   "\n" + TR("Уровень %d   Деньги: %d $", "Level %d   Money: %d $", None, "Poziom %d   Pieniądze: %d $") %
                                   (int(car.get("level", 0)) + 1, int(car.get("money", 0))))
            self.play_btn["text"] = (TR("Продолжить кампанию", "Continue campaign", None,
                                        "Kontynuuj kampanię") if int(car.get("runs", 0)) > 0 else T("Играть"))
        elif name in ("graphics", "controls", "gameplay") and self.back_to == "main":
            self.bg.show()
        if name == "graphics":
            pass  # "%s: %dx%d" % (T("Разрешение"), *self.settings["resolution"])
            self.language_btn["text"] = "%s: %s" % (T("Язык"), dict(config.LANGUAGES).get(self.settings.get("language", "en"), "English"))

    @property
    def visible(self):
        return self.current is not None
