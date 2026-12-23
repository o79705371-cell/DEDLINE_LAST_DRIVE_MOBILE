"""Touch controls. Auto-throttle, so one finger is enough to drive."""
from direct.gui.DirectGui import DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import MouseButton, Point3


class TouchControls:
    # action: (anchor, x, z, label)
    LAYOUT = {
        "left": ("a2dBottomLeft", 0.22, 0.62, "<"),
        "right": ("a2dBottomLeft", 0.56, 0.62, ">"),
        "brake": ("a2dBottomRight", -0.22, 0.62, "STOP"),
        "boost": ("a2dBottomRight", -0.56, 0.62, "NOS"),
        "reset": ("a2dTopLeft", 0.18, -0.18, "R"),
        "camera": ("a2dTopLeft", 0.48, -0.18, "CAM"),
        "pause": ("a2dTopLeft", 0.78, -0.18, "II"),
    }

    def __init__(self, base):
        self.base = base
        self.held = set()
        self.buttons = {}
        for name, (anchor, x, z, label) in self.LAYOUT.items():
            r = 0.10 if anchor.startswith("a2dTop") else 0.15
            f = DirectFrame(parent=getattr(base, anchor), pos=(x, 0, z),
                            frameSize=(-r, r, -r, r), frameColor=(0, 0, 0, 0.35))
            OnscreenText(text=label, parent=f, pos=(0, -0.02), scale=r * 0.5, fg=(1, 1, 1, 0.9))
            self.buttons[name] = (f, r)
        self.hide()

    def show(self):
        for f, _ in self.buttons.values():
            f.show()

    def hide(self):
        self.held = set()
        for f, _ in self.buttons.values():
            f.hide()

    def poll(self):
        """Returns True once when the pause button is touched."""
        was_paused = "pause" in self.held
        self.held = set()
        mw = self.base.mouseWatcherNode
        if mw.hasMouse() and mw.isButtonDown(MouseButton.one()):
            m = mw.getMouse()
            p = Point3(m.x, 0, m.y)
            for name, (f, r) in self.buttons.items():
                q = f.getRelativePoint(self.base.render2d, p)
                if abs(q.x) <= r and abs(q.z) <= r:
                    self.held.add(name)
        return "pause" in self.held and not was_paused

    def down(self, action):
        if action == "throttle":
            return "brake" not in self.held
        return action in self.held
