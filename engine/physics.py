"""Динамика автомобиля (без зависимостей от Panda3D).

Модель: плоская «велосипедная» с насыщающимися шинами, фрикционным кругом,
перераспределением нагрузки по осям, автоматической КПП, подвеской
(крен/клевки) и повреждениями. Заднеприводная схема.

Система координат: heading h (рад), «вперёд» = (-sin h, cos h),
«влево» = (-cos h, -sin h). Положительный h — поворот против часовой.
"""
import math

G = 9.81
RAD_S_TO_RPM = 60.0 / (2.0 * math.pi)


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class CarSpec:
    """Технические характеристики автомобиля."""

    def __init__(self, name, mass, a, b, half_len, half_wid, wheel_r, torque,
                 ratios, final, mu=1.05, hcg=0.55, k_drag=0.40, max_steer=0.55,
                 idle=900.0, redline=7000.0, brake_g=1.1, reverse=3.3):
        self.name = name
        self.mass = mass
        self.a = a                      # CG -> передняя ось
        self.b = b                      # CG -> задняя ось
        self.half_len = half_len
        self.half_wid = half_wid
        self.wheel_r = wheel_r
        self.torque = torque            # пиковый момент, Н*м
        self.ratios = ratios
        self.final = final
        self.reverse = reverse
        self.mu = mu
        self.hcg = hcg
        self.k_drag = k_drag            # 0.5*rho*Cd*A
        self.max_steer = max_steer
        self.idle = idle
        self.redline = redline
        self.inertia = mass * (a + b) ** 2 * 0.21
        self.brake_force = brake_g * mass * G
        self.crr = 0.014
        self.eff = 0.88
        self.engine_brake = 0.035 * mass * G
        self.track = 1.60 if name != "van" else 1.70

    @property
    def wheelbase(self):
        return self.a + self.b


SPECS = {
    "sport": CarSpec("sport", 1580, 1.30, 1.55, 2.40, 0.95, 0.34, 520,
                     [3.60, 2.25, 1.62, 1.25, 1.00, 0.80], 3.42, mu=1.18,
                     hcg=0.50, k_drag=0.34, max_steer=0.60, redline=7200),
    "sedan": CarSpec("sedan", 1450, 1.30, 1.35, 2.30, 0.91, 0.32, 300,
                     [3.50, 2.05, 1.40, 1.00, 0.78], 3.60, mu=1.00, hcg=0.55),
    "hatch": CarSpec("hatch", 1150, 1.15, 1.40, 1.98, 0.88, 0.31, 170,
                     [3.60, 2.00, 1.30, 0.97, 0.78], 3.90, mu=1.00, hcg=0.52,
                     k_drag=0.34, redline=6500),
    "suv": CarSpec("suv", 2100, 1.50, 1.45, 2.35, 0.98, 0.38, 420,
                   [3.50, 2.00, 1.40, 1.00, 0.80, 0.66], 3.70, mu=0.98,
                   hcg=0.75, k_drag=0.55, max_steer=0.52, redline=6200),
    "van": CarSpec("van", 2400, 1.55, 1.75, 2.50, 0.98, 0.36, 360,
                   [3.80, 2.20, 1.40, 1.00, 0.80], 3.90, mu=0.95, hcg=0.95,
                   k_drag=0.65, max_steer=0.50, redline=5800),
    "pickup": CarSpec("pickup", 2000, 1.45, 1.60, 2.60, 0.98, 0.37, 380,
                      [3.50, 2.00, 1.40, 1.00, 0.80, 0.66], 3.80, mu=0.98,
                      hcg=0.80, k_drag=0.50, max_steer=0.52, redline=5800),
    "truck": CarSpec("truck", 8200, 2.60, 2.30, 3.60, 1.20, 0.55, 900,
                     [4.60, 2.70, 1.80, 1.30, 1.00, 0.80], 7.00, mu=0.92,
                     hcg=1.15, k_drag=1.40, max_steer=0.42, idle=700.0, redline=5200,
                     brake_g=0.85),
}
SPECS["truck"].track = 2.25


class VehicleDynamics:
    """Физическое тело автомобиля с фиксированным шагом интегрирования."""

    def __init__(self, spec, x=0.0, y=0.0, h=0.0):
        self.spec = spec
        self.mass = spec.mass
        self.inertia = spec.inertia
        self.hl = spec.half_len
        self.hw = spec.half_wid
        self.reset(x, y, h)

    # ------------------------------------------------------------ состояние
    def reset(self, x, y, h, speed=0.0):
        self.x, self.y, self.h = x, y, h
        self.vx = -math.sin(h) * speed
        self.vy = math.cos(h) * speed
        self.r = 0.0
        self.throttle = 0.0
        self.brake = 0.0
        self.steer_in = 0.0
        self.handbrake = 0.0
        self.steer = 0.0
        self.steer_bias = 0.0
        self.gear = 0
        self.rpm = self.spec.idle
        self.shift_timer = 0.0
        self.ax = 0.0
        self.ay = 0.0
        self.pitch = 0.0
        self.roll = 0.0
        self._pitch_v = 0.0
        self._roll_v = 0.0
        self.heave = 0.0
        self._heave_v = 0.0
        self.wheel_front = 0.0          # накопленный угол вращения, градусы
        self.wheel_rear = 0.0
        self.skid = 0.0
        self.damage = {"front": 0.0, "rear": 0.0, "left": 0.0, "right": 0.0}
        self.last_impact = 0.0
        self.distance = 0.0
        self.slip_rear = 0.0

    def repair(self):
        for k in self.damage:
            self.damage[k] = 0.0
        self.steer_bias = 0.0

    def set_controls(self, throttle, brake, steer, handbrake):
        self.throttle = _clamp(throttle, -1.0, 1.0)
        self.brake = _clamp(brake, 0.0, 1.0)
        self.steer_in = _clamp(steer, -1.0, 1.0)
        self.handbrake = _clamp(handbrake, 0.0, 1.0)

    # ------------------------------------------------------------ свойства
    @property
    def forward(self):
        return (-math.sin(self.h), math.cos(self.h))

    @property
    def left(self):
        return (-math.cos(self.h), -math.sin(self.h))

    @property
    def forward_speed(self):
        return -self.vx * math.sin(self.h) + self.vy * math.cos(self.h)

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy)

    @property
    def speed_kmh(self):
        return abs(self.forward_speed) * 3.6

    @property
    def damage_total(self):
        return min(1.0, sum(self.damage.values()) / 2.0)

    def max_steer_now(self, u=None):
        if u is None:
            u = self.forward_speed
        # Сохраняем запас угла руля на скорости: он нужен не только
        # для поворота, но и для контрруления при пойманном заносе.
        speed = abs(u)
        return self.spec.max_steer / (1.0 + 0.65 * (speed / 12.0) ** 2)

    @property
    def gear_label(self):
        return "R" if self.gear < 0 else "N" if self.gear == 0 else str(self.gear)

    # ------------------------------------------------------------ удары
    def on_impact(self, px, py, severity, static):
        """Вызывается решателем столкновений."""
        self.last_impact = max(self.last_impact, severity)
        if severity < 2.0:
            return
        dmg = min(0.45, (severity / 20.0) ** 1.4)
        fx, fy = self.forward
        lx, ly = self.left
        dx, dy = px - self.x, py - self.y
        fwd, lat = dx * fx + dy * fy, dx * lx + dy * ly
        if abs(fwd) / self.hl > abs(lat) / self.hw:
            zone = "front" if fwd > 0 else "rear"
        else:
            zone = "left" if lat > 0 else "right"
        self.damage[zone] = min(1.0, self.damage[zone] + dmg)
        self.steer_bias = 0.0
        self._heave_v += min(1.2, severity * 0.05)

    # ------------------------------------------------------------ кинематика
    def set_kinematic(self, x, y, h, speed):
        """Для далёкого трафика: прямое задание состояния без физики."""
        self.x, self.y, self.h = x, y, h
        self.vx = -math.sin(h) * speed
        self.vy = math.cos(h) * speed
        self.r = 0.0

    def auto_gear(self):
        """Подбирает передачу под текущую скорость (при переходе кинематика -> физика)."""
        s = self.spec
        w = abs(self.forward_speed) / s.wheel_r
        self.gear = len(s.ratios)
        for g in range(1, len(s.ratios) + 1):
            if w * s.ratios[g - 1] * s.final * RAD_S_TO_RPM < 4200.0:
                self.gear = g
                break
        self.rpm = max(s.idle, w * s.ratios[self.gear - 1] * s.final * RAD_S_TO_RPM)
        self.steer = 0.0

    # ------------------------------------------------------------ шаг
    def step(self, dt):
        s = self.spec
        m = self.mass
        sh, ch = math.sin(self.h), math.cos(self.h)
        fx, fy = -sh, ch
        lx, ly = -ch, -sh
        u = self.vx * fx + self.vy * fy
        v = self.vx * lx + self.vy * ly
        r = self.r
        th, br, hb = self.throttle, self.brake, self.handbrake
        self.last_impact *= max(0.0, 1.0 - 4.0 * dt)

        # --- руль
        target = self.steer_in * self.max_steer_now(u) + self.steer_bias
        rate = 3.4 if abs(target) > abs(self.steer) else 5.0
        self.steer += _clamp(target - self.steer, -rate * dt, rate * dt)
        delta = self.steer
        cd, sd = math.cos(delta), math.sin(delta)

        # --- КПП
        wheel_w = abs(u) / s.wheel_r
        if th < -0.05 and u < 1.5:
            self.gear = -1
        elif th > 0.05 and self.gear <= 0:
            self.gear = 1
        elif abs(u) < 0.3 and abs(th) < 0.05:
            self.gear = 0
        self.shift_timer = max(0.0, self.shift_timer - dt)
        if self.gear >= 1 and self.shift_timer <= 0.0:
            g = self.gear
            rpm_w = wheel_w * s.ratios[g - 1] * s.final * RAD_S_TO_RPM
            up = 4400.0 + (s.redline - 4800.0) * abs(th)
            if g < len(s.ratios) and rpm_w > up:
                self.gear += 1
                self.shift_timer = 0.28
            elif g > 1:
                rpm_low = wheel_w * s.ratios[g - 2] * s.final * RAD_S_TO_RPM
                if rpm_low < up - 900.0 and rpm_w < 2300.0 + 1500.0 * abs(th):
                    self.gear -= 1
                    self.shift_timer = 0.2

        # --- тяга двигателя
        power = 1.0 - 0.5 * min(1.0, self.damage["front"])
        fx_drive = 0.0
        ratio = 0.0
        if self.gear != 0:
            ratio = s.ratios[self.gear - 1] if self.gear > 0 else s.reverse
            rpm_t = max(s.idle, self.rpm)
            if self.shift_timer <= 0.0 and rpm_t < s.redline:
                tq = s.torque * max(0.3, 1.0 - 1.5 * (rpm_t / s.redline - 0.62) ** 2)
                fx_drive = abs(th) * tq * ratio * s.final * s.eff / s.wheel_r * power
                if self.gear < 0:
                    fx_drive = -fx_drive
                if th == 0.0:
                    fx_drive = 0.0
        eb = 0.0
        if self.gear != 0 and abs(th) < 0.05 and abs(u) > 0.5:
            eb = -math.copysign(s.engine_brake * min(1.0, abs(u) / 4.0), u)

        # --- нагрузка на оси
        L = s.a + s.b
        fz_f = m * G * s.b / L - m * self.ax * s.hcg / L
        fz_r = m * G * s.a / L + m * self.ax * s.hcg / L
        floor = 0.2 * m * G
        fz_f, fz_r = max(fz_f, floor), max(fz_r, floor)

        sgn_u = u / (abs(u) + 0.4)

        # --- торможение
        fb = br * s.brake_force
        fb_f = fb * 0.62 + hb * m * G * 0.55      # пробел тормозит ВСЕ колёса
        fb_r = fb * 0.38 + hb * m * G * 0.9
        cap_f = s.mu * fz_f
        # В обычном режиме задняя ось имеет небольшой запас сцепления,
        # чтобы машина не срывалась от каждого резкого поворота.
        # Ручник заметно, но не полностью снимает сцепление задних шин.
        grip_mult_r = (1.12 - 0.35 * hb) if abs(u) > 1.0 else 1.0
        cap_r = s.mu * fz_r * grip_mult_r

        # перед
        fxf = _clamp(-sgn_u * fb_f, -0.95 * cap_f, 0.95 * cap_f)
        v_lat_f = (v + s.a * r) * cd - u * sd
        u_w_f = u * cd + (v + s.a * r) * sd
        alpha_f = math.atan2(v_lat_f, max(abs(u_w_f), 1.5))
        fyf = -math.sin(1.30 * math.atan(6.8 * alpha_f)) * math.sqrt(
            max(0.0, cap_f * cap_f - fxf * fxf))
        # зад
        req = fx_drive - sgn_u * fb_r + eb
        spin = max(0.0, abs(fx_drive) - 0.95 * cap_r) / max(cap_r, 1.0) if abs(fx_drive) > abs(sgn_u * fb_r) else 0.0
        fxr = _clamp(req, -0.95 * cap_r, 0.95 * cap_r)
        alpha_r = math.atan2(v - s.b * r, max(abs(u), 1.5))
        fyr = -math.sin(1.30 * math.atan(6.8 * alpha_r)) * math.sqrt(
            max(0.0, cap_r * cap_r - fxr * fxr))
        self.slip_rear = alpha_r

        # --- сопротивление
        speed = math.hypot(u, v)
        drag = s.k_drag * speed
        rr = min(s.crr * m * G, abs(u) * m / dt * 0.5) * (1 if u >= 0 else -1)

        fxb = fxr + fxf * cd - fyf * sd - drag * u - rr
        fxb -= hb * m * G * 0.55 * sgn_u            # аварийное торможение: гарантированная остановка
        fyf_b = fxf * sd + fyf * cd
        fyb = fyr + fyf_b - drag * v
        mz = s.a * fyf_b - s.b * fyr - 0.12 * self.inertia * r

        # --- мягкая стабилизация курса
        # На обычной езде помогает погасить случайный разворот.
        # При большом боковом скольжении помощь плавно отключается,
        # чтобы игрок мог удерживать дрифт контррулением.
        if abs(u) > 3.0:
            beta = math.atan2(v, max(abs(u), 1.0))
            drift_amount = _clamp((abs(beta) - 0.10) / 0.34, 0.0, 1.0)
            assist = 1.0 - drift_amount
            assist *= (1.0 - 0.70 * hb)

            desired_yaw = (u / max(s.wheelbase, 0.1)) * math.tan(delta)
            desired_yaw = _clamp(desired_yaw, -1.35, 1.35)
            yaw_correction = _clamp(
                (desired_yaw - r) * 1.35, -1.8, 1.8
            )
            mz += self.inertia * yaw_correction * assist

        # --- интегрирование
        u2 = u + (fxb / m + v * r) * dt
        v2 = v + (fyb / m - u * r) * dt
        r2 = r + (mz / self.inertia) * dt
        r2 = _clamp(r2, -4.0, 4.0)
        self.h += r2 * dt
        sh2, ch2 = math.sin(self.h), math.cos(self.h)
        self.vx = u2 * (-sh2) + v2 * (-ch2)
        self.vy = u2 * ch2 + v2 * (-sh2)
        self.r = r2
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.distance += abs(u2) * dt

        # --- обороты и колёса
        if self.gear == 0:
            rpm_target = s.idle + abs(th) * 3500.0
        else:
            spin_ms = min(25.0, spin * 18.0)
            w_rear = (abs(u2) + spin_ms) / s.wheel_r
            rpm_target = w_rear * abs(ratio) * s.final * RAD_S_TO_RPM
            if self.gear == 1 and abs(u2) < 6.0:
                rpm_target = max(rpm_target, s.idle + abs(th) * 3200.0)
        rpm_target = _clamp(max(rpm_target, s.idle), s.idle, s.redline * 1.02)
        self.rpm += (rpm_target - self.rpm) * min(1.0, dt * 14.0)
        self.wheel_front += math.degrees(u2 / s.wheel_r * dt)
        if hb > 0.5 and abs(u2) > 0.5:
            rear_w = 0.0
        else:
            rear_w = u2 / s.wheel_r + math.copysign(min(25.0, spin * 18.0) / s.wheel_r,
                                                     fx_drive if fx_drive else 1.0)
        self.wheel_rear += math.degrees(rear_w * dt)

        # --- след шин
        sk = 0.0
        if abs(u2) > 3.0:
            sk = max(sk, _clamp((abs(alpha_r) - 0.14) * 7.0, 0.0, 1.0))
            if hb > 0.5:
                sk = 1.0
            if br > 0.9 and abs(u2) > 14.0:
                sk = max(sk, 0.6)
        sk = max(sk, _clamp(spin * 2.0, 0.0, 1.0))
        self.skid = sk

        # --- подвеска (крен / клевки), пружина с демпфером
        k_alpha = 0.5 * s.mass / 1500.0
        self.ax += (fxb / m - self.ax) * min(1.0, dt * 8.0)
        self.ay += (fyb / m - self.ay) * min(1.0, dt * 8.0)
        w0, zeta = 9.0, 0.45
        pitch_t = _clamp(self.ax * 0.011, -0.07, 0.07)
        roll_t = _clamp(self.ay * 0.012 * (0.6 + s.hcg), -0.10, 0.10)
        self._pitch_v += (-w0 * w0 * (self.pitch - pitch_t) - 2 * zeta * w0 * self._pitch_v) * dt
        self.pitch += self._pitch_v * dt
        self._roll_v += (-w0 * w0 * (self.roll - roll_t) - 2 * zeta * w0 * self._roll_v) * dt
        self.roll += self._roll_v * dt
        self._heave_v += (-w0 * w0 * self.heave - 2 * 0.3 * w0 * self._heave_v) * dt
        self.heave += self._heave_v * dt

    def wheel_travel(self):
        """Ход подвески четырёх колёс (FL, FR, RL, RR), м: + сжатие."""
        s = self.spec
        pf = self.pitch * s.a
        pr = self.pitch * s.b
        rf = self.roll * s.track * 0.5
        return (-pf - rf, -pf + rf, pr - rf, pr + rf)
