"""Street Rush — 3D-автосимулятор на Panda3D. Запуск: python main.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from panda3d.core import loadPrcFileData  # noqa: E402

import config  # noqa: E402
from systems import save_system  # noqa: E402

SETTINGS = save_system.load_settings()
if SETTINGS.get("language") not in ("en", "pl"):
    SETTINGS["language"] = "en"
config.LANGUAGE = SETTINGS["language"]


def _configure_engine():
    w, h = SETTINGS["resolution"]
    lines = [
        "window-title DEADLINE: LAST DRIVE",
        "win-size %d %d" % (w, h),
        "fullscreen %d" % (1 if SETTINGS["fullscreen"] else 0),
        "sync-video %d" % (1 if SETTINGS.get("vsync", True) else 0),
        "framebuffer-multisample %d" % (1 if SETTINGS["antialias"] else 0),
        "multisamples 4",
        
        "text-encoding utf8",
        "show-frame-rate-meter 0",
        "texture-anisotropic-degree 8",
    ]
    if config.IS_ANDROID:
        lines = [l for l in lines if not l.startswith(("win-size", "fullscreen", "framebuffer", "multisamples"))]
        lines.append("load-display pandagles2")
    loadPrcFileData("", "\n".join(lines))


_configure_engine()

from direct.showbase.ShowBase import ShowBase  # noqa: E402
from panda3d.core import (ButtonHandle, ButtonRegistry, ClockObject,  # noqa: E402
                          Filename, WindowProperties)

import random  # noqa: E402

from engine.camera import CameraController  # noqa: E402
from engine.cinematic import Cinematic  # noqa: E402
from engine.garage import GarageScene  # noqa: E402
from engine.survival_world import SurvivalWorld as GameWorld  # noqa: E402
from systems import progression as P  # noqa: E402
from systems.audio import Audio  # noqa: E402
from ui.hud import HUD  # noqa: E402
from ui.menus import MenuSystem  # noqa: E402
from ui.screens import Screens  # noqa: E402
from ui.touch import TouchControls  # noqa: E402


class StreetRush(ShowBase):
    def __init__(self):
        ShowBase.__init__(self)
        self.settings = SETTINGS
        if self.settings.get("time_of_day") not in ("dusk", "night", "dawn"):
            self.settings["time_of_day"] = "night"
        self.disableMouse()
        self.setBackgroundColor(0.04, 0.05, 0.09)
        self.font = self._load_font()
        self.world = None
        self.hud = None
        self.camctl = None
        self.garage = None
        self.state = "splash"       # splash / menu / story / garage / loading / playing / paused / payout
        self._btn_cache = {}
        self._prev = {"camera": False, "reset": False}
        self._skip_mouse = 0
        self.menus = MenuSystem(self, self.settings, self.font, {
            "play": self.play_campaign, "resume": self.resume, "main_menu": self.to_main_menu,
            "quit": self.quit_game, "apply": self.apply_graphics,
            "save": lambda: save_system.save_settings(self.settings),
            "hints": self._refresh_hints, "garage": self.open_garage,
        })
        self.audio = Audio(self, self.settings)
        self.screens = Screens(self, self.settings, self.font, self.menus)
        self.cinematic = Cinematic(self, self.settings, self.font, self.audio)
        self.menus.hide_all()
        self.audio.set_scene("menu")
        self.screens.start_splash(self._splash_menu, self._splash_done)
        self.accept("escape", self.on_escape)
        self._fps = False
        self.touch = TouchControls(self)
        self._autosave = 0.0
        self.accept("window-event", self._on_window)
        self.taskMgr.add(self.update, "update")

    # ------------------------------------------------------------ служебное
    def _load_font(self):
        """Пробует шрифты по очереди (assets → встроенный → системные); пишет font_debug.log."""
        log = []
        font = None
        for path in config.find_font_paths():
            try:
                f = self.loader.loadFont(Filename.fromOsSpecific(path))
                if f is None or (hasattr(f, "isValid") and not f.isValid()):
                    raise RuntimeError("шрифт не загрузился")
                f.setPixelsPerUnit(64)
                f.setPageSize(512, 512)
                font = f
                log.append("OK: " + path)
                break
            except Exception as exc:               # noqa: BLE001
                log.append("FAIL: %s (%s)" % (path, exc))
        config.CYRILLIC_OK = font is not None
        if font is None:
            log.append("Шрифт не найден: будет транслит")
        try:
            (Path(__file__).resolve().parent / "font_debug.log").write_text("\n".join(log), encoding="utf-8")
        except OSError:
            pass
        print("\n".join(log))
        return font

    def _button(self, name):
        h = self._btn_cache.get(name)
        if h is None:
            h = ButtonRegistry.ptr().findButton(name)
            self._btn_cache[name] = h
        return h

    def _on_window(self, win):
        self.windowEvent(win)
        # Android may kill a minimised app without warning
        if win and win.getProperties().getMinimized():
            save_system.save_settings(self.settings)

    def key_down(self, action):
        if self.touch.down(action):
            return True
        name = self.settings["keys"][action]
        h = self._button(name)
        return h != ButtonHandle.none() and self.mouseWatcherNode.isButtonDown(h)

    def _set_mouse_capture(self, on):
        if config.IS_ANDROID:
            return
        props = WindowProperties()
        props.setCursorHidden(bool(on))
        props.setMouseMode(WindowProperties.M_confined if on else WindowProperties.M_absolute)
        self.win.requestProperties(props)
        self._skip_mouse = 3

    def _mouse_delta(self):
        cx, cy = self.win.getXSize() // 2, self.win.getYSize() // 2
        md = self.win.getPointer(0)
        dx, dy = md.getX() - cx, md.getY() - cy
        self.win.movePointer(0, cx, cy)
        if self._skip_mouse > 0:
            self._skip_mouse -= 1
            return 0.0, 0.0
        return float(dx), float(dy)

    def _zoom(self, d):
        if self.state == "playing" and self.camctl:
            self.camctl.zoom(d)
        elif self.state == "garage" and self.garage:
            self.garage.zoom(d * 2.0)

    def _garage_turn(self, deg):
        if self.state == "garage" and self.garage:
            self.garage.nudge(deg)

    def _splash_menu(self):
        self.menus.show("main", "main")

    def _splash_done(self):
        self.state = "menu"

    def _toggle_hints(self):
        if self.state in ("playing", "paused") and self.hud:
            self.hud.toggle_hints()
            self.settings["show_hints"] = self.hud.hints_visible

    def _toggle_fps(self):
        self._fps = not self._fps
        self.setFrameRateMeter(self._fps)

    def _refresh_hints(self):
        if self.hud:
            self.hud.refresh_hints()

    # ------------------------------------------------------------ состояния
    def _career(self):
        return self.settings.setdefault("career", dict(config.DEFAULT_SETTINGS["career"]))

    def play_campaign(self):
        """Кнопка «Играть»: вступление-анимация (если ещё не видели) → новая машина (если сменилась)
        → сюжетная карточка уровня → заезд."""
        if self.state in ("loading", "story", "cinematic"):
            return
        self.menus.hide_all()
        if not self.settings.get("intro_seen"):
            def after_intro():
                self.settings["intro_seen"] = True
                save_system.save_settings(self.settings)
                self.state = "menu"
                self._level_story()
            self._start_cinematic(lambda: self.cinematic.play_apocalypse(after_intro), "danger")
            return
        self._maybe_new_car(self._level_story)

    def _maybe_new_car(self, then):
        c = self._career()
        if c.get("new_car_pending"):
            c["new_car_pending"] = False
            save_system.save_settings(self.settings)
            L = P.level_index(c)
            old_idx = P.LEVELS[max(0, L - 1)]["car"]
            new_idx = P.LEVELS[L]["car"]

            def done():
                self.state = "menu"
                then()
            self._start_cinematic(lambda: self.cinematic.play_new_car(L, old_idx, new_idx, done), "menu")
        else:
            then()

    def _start_cinematic(self, starter, music):
        self._destroy_world()
        self.screens.hide_all()
        if self.garage:
            self.garage.hide()
        self.menus.hide_all()
        self.state = "cinematic"
        self.audio.set_scene(music)
        starter()

    def _level_story(self):
        c = self._career()
        L = P.level_index(c)
        if int(c.get("story_seen", 0)) > L:
            self.start_run()
            return
        page = "%s %d: %s\n\n%s" % (config.TR("УРОВЕНЬ", "LEVEL", None, "POZIOM"), L + 1, P.level_name(L),
                                    P.LEVELS[L]["start"]())

        def done():
            c["story_seen"] = max(int(c.get("story_seen", 0)), L + 1)
            save_system.save_settings(self.settings)
            self.state = "menu"
            self.start_run()
        self.state = "story"
        self.menus.hide_all()
        self.audio.set_scene("menu")
        self.screens.show_story([page], done)

    def start_run(self):
        if self.state == "loading":
            return
        self.state = "loading"
        try:
            self._destroy_world()
            if self.garage:
                self.garage.hide()
            self.screens.hide_all()
            self.menus.show("loading")
            self.menus.bg.show()
            self.graphicsEngine.renderFrame()
            self.graphicsEngine.renderFrame()

            def progress(text, frac):
                self.menus.set_loading(text, frac)
                self.graphicsEngine.renderFrame()

            c = self._career()
            L = P.level_index(c)
            self.world = GameWorld(self, self.settings, progress, L, P.LEVELS[L]["car"], self.audio)
            self.camLens.setNearFar(0.4, 700.0)
            self.camctl = CameraController(self, self.world.col, self.settings)
            self.camctl.attach(self.world.player)
            self.hud = HUD(self, self.world, self.settings, self.font)
            self.menus.hide_all()
            self.state = "playing"
            self._set_mouse_capture(True)
            self.audio.set_scene("drive")
        except Exception as exc:
            import traceback
            traceback.print_exc()
            self._destroy_world()
            self.state = "menu"
            self.menus.show("main", "main")
            self.menus.show_error(config.T("Не удалось запустить игру: %s\nПодробности в deadline_error.log") % exc)
            try:
                log = Path(__file__).resolve().parent / "deadline_error.log"
                log.write_text(traceback.format_exc(), encoding="utf-8")
            except OSError:
                pass

    def on_escape(self):
        if self.menus.capturing:
            return
        if self.state == "splash":
            self.screens._splash_skip()
        elif self.state == "story":
            self.screens.story_skip()
        elif self.state == "cinematic":
            self.cinematic.skip()
        elif self.state == "garage":
            self.garage_back()
        elif self.state == "playing":
            self.state = "paused"
            self._set_mouse_capture(False)
            self.audio.drive_sound(False)
            self.menus.show("pause", "pause")
        elif self.state == "paused":
            if self.menus.current == "pause":
                self.resume()
            else:
                self.menus._leave(False)
        elif self.state == "menu" and self.menus.current not in (None, "main"):
            self.menus._leave(False)

    def resume(self):
        if self.state != "paused":
            return
        self.menus.hide_all()
        self.state = "playing"
        self._set_mouse_capture(True)

    def to_main_menu(self):
        self._save_stats()
        self._destroy_world()
        self.screens.hide_all()
        if self.garage:
            self.garage.hide()
        self.state = "menu"
        self.audio.drive_sound(False)
        self.audio.set_scene("menu")
        self.setBackgroundColor(0.04, 0.05, 0.09)
        self.menus.show("main", "main")

    def quit_game(self):
        self._save_stats()
        save_system.save_settings(self.settings)
        self.userExit()

    def _save_stats(self):
        """Статистика незавершённого заезда (деньги не начисляются)."""
        if self.world is not None and self.world.result is None:
            st = self.world.stats_summary()
            save_system.update_stats(self.settings, st["top_speed"], st["distance"], st["time"], st["hits"])
        save_system.save_settings(self.settings)

    def _destroy_world(self):
        if self.camctl and self.camctl.mode == CameraController.COCKPIT:
            self.camera.reparentTo(self.render)
        if self.hud:
            self.hud.destroy()
            self.hud = None
        if self.world:
            self.world.destroy()
            self.world = None
        self.camctl = None
        self.camera.setPos(0, 0, 0)
        self.camera.setHpr(0, 0, 0)

    # ------------------------------------------------------------ итог заезда
    def _run_finished(self):
        res = self.world.result
        c = self._career()
        c["money"] = int(c.get("money", 0)) + int(res["total"])
        c["kills"] = int(c.get("kills", 0)) + int(res["kills"])
        c["destroyed"] = int(c.get("destroyed", 0)) + int(res["destroyed"])
        c["runs"] = int(c.get("runs", 0)) + 1
        L = res["level"]
        ending = False
        if res["victory"]:
            if L < len(P.LEVELS) - 1:
                c["level"] = L + 1
            else:
                c["finished"] = True
                ending = True
            c["best_level"] = max(int(c.get("best_level", 0)), L + 1)
            if not ending:
                c["new_car_pending"] = True
                # новая машина стоит денег: у нас забирают накопленное (остаётся стартовая сумма)
                spend = int(max(0, c["money"] - P.STARTER_MONEY) * P.NEW_CAR_TAKE)
                c["money"] -= spend
                res["car_cost"] = spend
        st = self.world.stats_summary()
        save_system.update_stats(self.settings, st["top_speed"], st["distance"], st["time"], st["hits"])
        save_system.save_settings(self.settings)
        self.state = "payout"
        self._set_mouse_capture(False)
        self.audio.drive_sound(False)
        self.audio.set_scene("menu")
        if self.hud:
            self.hud.destroy()
            self.hud = None
        nxt = P.car_name(P.LEVELS[min(L + 1, len(P.LEVELS) - 1)]["car"])
        self.screens.show_payout(res, c, nxt, ending, self._payout_garage, self._payout_again, self.to_main_menu)

    def _payout_garage(self):
        self.screens.hide_all()
        self.open_garage()

    def _payout_again(self):
        victory = self.world.result["victory"] if self.world else False
        self.screens.hide_all()
        if victory:
            self.state = "menu"
            self._destroy_world()
            self.play_campaign()
        else:
            self.start_run()

    # ------------------------------------------------------------ гараж
    def open_garage(self):
        self._destroy_world()
        self.screens.hide_all()
        self.menus.hide_all()
        c = self._career()
        L = P.level_index(c)
        idx = P.LEVELS[L]["car"]
        lv = P.car_levels(c, idx)
        if self.garage is None:
            self.garage = GarageScene(self)
        car = P.CARS[idx]
        self.garage.show(idx, car["color"], car["kind"], lv, car.get("kit"))
        self.screens.show_garage(c, idx, self.buy_upgrade, self.garage_run, self.garage_back)
        self.state = "garage"
        self.audio.set_scene("garage")

    def buy_upgrade(self, key):
        c = self._career()
        idx = P.LEVELS[P.level_index(c)]["car"]
        lv = P.car_levels(c, idx)
        if lv[key] >= P.MAX_LEVEL:
            return False
        cost = P.upgrade_cost(key, lv[key])
        if int(c.get("money", 0)) < cost:
            return False
        c["money"] = int(c["money"]) - cost
        lv[key] += 1
        save_system.save_settings(self.settings)
        self.garage.refresh(lv)
        return True

    def _leave_garage(self):
        if self.garage:
            self.garage.hide()
        self.screens.hide_all()
        self.setBackgroundColor(0.04, 0.05, 0.09)

    def garage_run(self):
        self._leave_garage()
        self.state = "menu"
        c = self._career()
        if c.get("new_car_pending"):
            self._maybe_new_car(self.start_run)
        else:
            self.start_run()

    def garage_back(self):
        self._leave_garage()
        self.state = "menu"
        self.audio.set_scene("menu")
        self.menus.show("main", "main")

    def apply_graphics(self):
        s = self.settings
        props = WindowProperties()
        w, h = s["resolution"]
        props.setSize(w, h)
        props.setFullscreen(bool(s["fullscreen"]))
        self.win.requestProperties(props)
        if self.world:
            self.world.apply_settings()

    # ------------------------------------------------------------ цикл
    def update(self, task):
        dt = min(ClockObject.getGlobalClock().getDt(), config.MAX_FRAME_DT)
        self.audio.update(dt)
        self._autosave += dt
        if self._autosave > 10.0:
            self._autosave = 0.0
            save_system.save_settings(self.settings)
        if self.state == "playing":
            self.touch.show()
            if self.touch.poll():
                self.touch.hide()
                self.on_escape()
        else:
            self.touch.hide()
        st = self.state
        if st in ("splash", "story", "payout"):
            self.screens.update(dt)
            if st == "splash" and self.screens.mode != "splash" and self.state == "splash":
                self.state = "menu"
        elif st == "cinematic":
            self.cinematic.update(dt)
        elif st == "garage" and self.garage:
            self.garage.update(dt)
        elif st == "playing" and self.world:
            pl = self.world.player
            cam_down = self.key_down("camera")
            reset_down = self.key_down("reset")
            if cam_down and not self._prev["camera"]:
                self.camctl.toggle()
            if reset_down and not self._prev["reset"]:
                self.world.respawn_player()
                self.camctl.reset()
            self._prev["camera"], self._prev["reset"] = cam_down, reset_down
            pl.read_input(self.key_down, dt)
            self.world.input_boost = self.key_down("boost")
            self.world.update(dt)
            self.camctl.update(dt)
            if self.world.mode == "finish":
                pos, look = self.world.finish_cam()
                self.camera.setPos(*pos)
                self.camera.lookAt(look[0], look[1], look[2])
            if self.settings.get("camera_shake", True) and self.world.shake > 0.01:
                k = self.world.shake * 0.10
                self.camera.setPos(self.camera, random.uniform(-k, k), random.uniform(-k, k), random.uniform(-k, k))
            self.hud.update(dt)
            self.audio.set_scene("danger" if (self.world.danger > 0.5 or self.world.mode == "dying") else "drive")
            if self.world.mode == "over":
                self._run_finished()
        return task.cont


def main():
    app = StreetRush()
    app.run()


if __name__ == "__main__":
    main()
