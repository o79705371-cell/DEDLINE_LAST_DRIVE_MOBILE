"""Автомобиль игрока: спортивный седан и преобразование ввода в управление."""
from vehicles.car import Car

PLAYER_COLOR = (0.70, 0.07, 0.08)


class PlayerCar(Car):
    STEER_RATE = 5.0        # скорость нарастания руля с клавиатуры, 1/с
    STEER_RETURN = 7.0      # скорость возврата руля

    def __init__(self, parent, kind="sport", color=PLAYER_COLOR):
        super().__init__(parent, kind, color, player=True, name="player")
        self._steer = 0.0

    def read_input(self, is_down, dt):
        """is_down(action) -> bool. Преобразует клавиши в газ/тормоз/руль."""
        u = self.dyn.forward_speed
        w, s = is_down("throttle"), is_down("brake")
        throttle = brake = 0.0
        if w and s:
            brake = 1.0
        elif w:
            if u < -1.0:
                brake = 1.0          # движемся назад — сначала тормозим
            else:
                throttle = 1.0
        elif s:
            if u > 1.0:
                brake = 1.0          # S тормозит, а после остановки включает задний ход
            else:
                throttle = -1.0
        target = (1.0 if is_down("left") else 0.0) - (1.0 if is_down("right") else 0.0)
        rate = self.STEER_RATE if target != 0.0 else self.STEER_RETURN
        diff = target - self._steer
        step = rate * dt
        self._steer += max(-step, min(step, diff))
        hb = 1.0 if is_down("handbrake") else 0.0
        self.dyn.set_controls(throttle, brake, self._steer, hb)

    def respawn(self, x, y, h):
        self.dyn.reset(x, y, h)
        self.dyn.repair()
        self._steer = 0.0
