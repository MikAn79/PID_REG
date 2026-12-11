# -*- coding: utf-8 -*-
"""
Независимая модель алгоритма FB_PID на Python.
Реализация точно зеркалит функциональный блок FB_PID.st (CoDeSys V2.3, ST):
каждая ветка ST-кода имеет соответствие в этом модуле. Предназначена
для численного тестирования алгоритма до загрузки в контроллер.

Модель объекта FB_ProcessModel реализует объект первого порядка:
    Y(k) = Y(k-1) + (Ts/(Ttau+Ts)) * (Gain*CV + Disturb - Y(k-1))
"""


class Status:
    """Коды состояния регулятора (соответствуют таблице в README.md)."""
    STOPPED = 0     # Блок остановлен (Enable=FALSE) или сброшен (Reset=TRUE)
    MANUAL = 1      # Ручной режим
    AUTO = 2        # Автоматический режим, нормальная работа
    DEAD_BAND = 3   # Автоматический режим, работа в зоне нечувствительности
    SATURATED = 4   # Автоматический режим, насыщение выхода
    FAULT = 16      # Ошибка входных параметров


class FB_PID:
    """ПИД-регулятор, дискретный, с зоной нечувствительности,
    Anti-Windup (условная интеграция), фильтрованным дифференциалом
    по измерению и безударным переключением ручное->авто."""

    def __init__(self):
        self.first_cycle = True
        self.pvprev = 0.0
        self.dstate = 0.0
        self.istate = 0.0
        self.i_round = 0.0
        self.prev_auto = False
        self.prev_valid = False
        self._clear_outputs()
        self.Fault = False
        self.Status = Status.STOPPED

    def _clear_outputs(self):
        self.CV = self.Error = self.ErrorPID = 0.0
        self.P = self.I = self.D = 0.0
        self.InDeadBand = self.Saturated = False

    def _update_d_filter(self, pv, kp, td, tf, ts):
        """Хранит дифференциал в прямом направлении, в том числе в ручном."""
        if td > 0.0:
            time = tf + ts
            self.dstate = (tf / time) * self.dstate + (kp * td / time) * (self.pvprev - pv)
        else:
            self.dstate = 0.0
        self.pvprev = pv

    def _integrate(self, pd, step, lo, hi):
        """Возвращает CV до общего ограничения и обновляет накопитель."""
        base_cv = pd + self.istate
        step -= self.i_round
        if (step > 0.0 and base_cv >= hi) or (step < 0.0 and base_cv <= lo):
            self.i_round = 0.0
            return base_cv
        if step > 0.0 and step >= hi - base_cv:
            self.istate = hi - pd
            self.i_round = 0.0
            return hi
        if step < 0.0 and step <= lo - base_cv:
            self.istate = lo - pd
            self.i_round = 0.0
            return lo
        next_i = self.istate + step
        self.i_round = (next_i - self.istate) - step
        self.istate = next_i
        return pd + self.istate

    def update(self, enable=True, auto_mode=True, reset=False,
               sp=0.0, pv=0.0, kp=1.0, ti=0.0, td=0.0, tf=0.0,
               cycle_time=0.1, dead_band=0.0, out_min=0.0, out_max=100.0,
               manual_out=0.0, reverse=False):
        """Один цикл работы блока. Аргументы соответствуют VAR_INPUT из FB_PID.st."""
        self.Fault = (kp < 0.0 or ti < 0.0 or td < 0.0 or tf < 0.0
                      or dead_band < 0.0 or cycle_time <= 0.0 or out_min > out_max)
        if self.first_cycle:
            self.first_cycle = False
            self.pvprev = pv

        if not enable or self.Fault or reset:
            self._clear_outputs()
            self.Status = Status.FAULT if enable and self.Fault else Status.STOPPED
            self.istate = self.i_round = self.dstate = 0.0
            self.pvprev = pv
            self.prev_valid = self.prev_auto = False
            return

        error = sp - pv
        d_prev = self.dstate
        self._update_d_filter(pv, kp, td, tf, cycle_time)
        self.Error = -error if reverse else error
        self.D = -self.dstate if reverse else self.dstate
        if reverse:
            d_prev = -d_prev

        if not auto_mode:
            self.P = self.D = self.ErrorPID = 0.0
            self.InDeadBand = False
            self.istate = self.i_round = 0.0
            self.CV = manual_out
        else:
            was_in_band = self.InDeadBand
            self.InDeadBand = dead_band > 0.0 and abs(self.Error) <= dead_band
            if self.InDeadBand:
                self.ErrorPID = 0.0
            else:
                offset = -dead_band if self.Error > 0.0 else dead_band
                self.ErrorPID = self.Error + offset
            self.P = kp * self.ErrorPID
            pd = self.P + self.D

            track = self.prev_valid and not self.prev_auto and ti > 0.0
            hold = self.InDeadBand and self.prev_valid and self.prev_auto
            if ti == 0.0:
                self.istate = self.i_round = 0.0
            if track:
                self.CV = max(out_min, min(out_max, self.CV))
                self.istate = self.CV - pd
                self.i_round = 0.0
            elif not hold:
                if ti > 0.0:
                    if was_in_band:
                        self.istate = self.CV - d_prev
                        self.i_round = 0.0
                    step = kp * (cycle_time / ti) * self.ErrorPID
                    self.CV = self._integrate(pd, step, out_min, out_max)
                else:
                    self.CV = pd

        self.CV = max(out_min, min(out_max, self.CV))
        self.I = self.istate
        self.Saturated = self.CV == out_min or self.CV == out_max
        if not auto_mode:
            self.Status = Status.MANUAL
        elif self.Saturated:
            self.Status = Status.SATURATED
        elif self.InDeadBand:
            self.Status = Status.DEAD_BAND
        else:
            self.Status = Status.AUTO
        self.prev_auto = auto_mode
        self.prev_valid = True


class FB_ProcessModel:
    """Модель объекта первого порядка (зеркало FB_ProcessModel.st).
    Ttau*dY/dt + Y = Gain*CV + Disturb."""

    def __init__(self, gain, tau, ts, y0):
        self.gain = gain
        self.tau = tau
        self.ts = ts
        self.y0 = y0
        self.first_cycle = True
        self.yint = 0.0
        self.y_round = 0.0
        self.Y = 0.0

    def update(self, enable=True, cv=0.0, disturb=0.0):
        if (not enable) or self.tau <= 0.0 or self.ts <= 0.0:
            self.Y = 0.0
            self.yint = self.y_round = 0.0
            self.first_cycle = True
            return self.Y
        if self.first_cycle:
            self.first_cycle = False
            self.yint = self.y0
        step = (self.ts / (self.tau + self.ts)) * (self.gain * cv + disturb - self.yint)
        step -= self.y_round
        self.Y = self.yint + step
        self.y_round = (self.Y - self.yint) - step
        self.yint = self.Y
        return self.Y
