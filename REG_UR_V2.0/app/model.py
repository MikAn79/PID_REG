"""Стенд уровня. Все времена в секундах, шаг 100 мс, обратная связь по позиции."""

DEFAULTS = dict(sp=0., kp=.8, ti=30., opening=40., level=0., openTime=40.,
                closeTime=45., backlash=.6, coast=.2, delay=2., tau=3.,
                disturb=0., dead=5., pulse=.3, drain=0)


def ticks(seconds):
    return max(0, int(seconds * 10 + .5))


def percent(value):
    return min(100., max(0., value))


class Valve:
    def __init__(self, config):
        self.pos = percent(config["opening"])
        self.slack = ticks(config["backlash"])
        self.coast = self.direction = 0

    def move(self, command, config):
        """Положение к концу прошедшего такта по FB_ValveMotion."""
        play = ticks(config["backlash"])
        self.slack = min(play, self.slack)
        if command:
            self.direction = command
            self.coast = 0
            if command > 0 and self.slack < play:
                self.slack += 1
                return
            if command < 0 and self.slack > 0:
                self.slack -= 1
                return
            self.coast = ticks(config["coast"])
            speed = 1.
        elif self.coast:
            self.coast -= 1
            speed = .5
        else:
            return
        stroke = config["openTime"] if self.direction > 0 else config["closeTime"]
        self.pos = percent(self.pos + self.direction * speed * 10 / max(.1, stroke))


class Plant:
    def __init__(self, config):
        self.valve = Valve(config)
        self.pv = config["level"]
        self.sp = 0.
        self.flow = self.valve.pos * .1
        self.history = [self.flow] * 301
        self.count = self.command = self.settle = 0
        self.enabled = self.auto = self.in_band = False
        self.cv = self.integral = 0.
        self.last = self.off = self.left = self.start = 0

    def _control(self, config):
        manual = config.get("manual")
        if not self.enabled or manual is not None:
            self.auto = self.in_band = False
            self.integral = 0.
            self.cv = self.valve.pos if manual is None else percent(manual)
            return
        error = (self.pv - self.sp) if config["drain"] else (self.sp - self.pv)
        dead = config["dead"]
        hold = dead > 0 and abs(error) <= dead
        effective = 0. if hold else error - (dead if error > 0 else -dead)
        prop = config["kp"] * effective
        ti = config["ti"]
        if not ti:
            self.integral = 0.
        if ti and not self.auto:
            self.integral = self.cv - prop
        elif not (self.auto and hold):
            if ti:
                if self.in_band:
                    self.integral = self.cv
                base = prop + self.integral
                delta = prop * .1 / ti
                if delta > 0:
                    self.integral += min(delta, max(0., 100 - base))
                else:
                    self.integral += max(delta, min(0., -base))
            self.cv = percent(prop + self.integral)
        self.auto = True
        self.in_band = hold

    def _pulse(self, config, duration):
        if self.start:
            self.start -= 1
            return 0
        gap = self.cv - self.valve.pos
        request = 0
        if not self.in_band and abs(gap) > config.get("positionTol", .5):
            request = 1 if gap > 0 else -1
        if self.command:
            if self.left and self.command == request:
                self.left -= 1
                return request
            self.off = 0
        pause = max(3 if request == self.last else 8, ticks(config["coast"]))
        if request and not self.settle and (not self.last or self.off >= pause):
            self.left = duration - 1
            self.last = request
            return request
        self.off += 1
        return 0

    def step(self, config):
        previous = self.valve.pos
        self.valve.move(self.command, config)
        pos = self.valve.pos
        if abs(previous - pos) > .0001:
            self.settle = 4
        elif self.settle:
            self.settle -= 1
        if self.count:
            self.history[self.count % 301] = pos * .1
            delayed = self.history[(self.count - min(300, ticks(config["delay"]))) % 301]
            self.flow += (delayed - self.flow) * .1 / (.1 + max(0., config["tau"]))
            net = (4 - self.flow if config["drain"] else self.flow - 4) + config["disturb"]
            self.pv = min(315., max(-315., self.pv + .1 * net))
        if -315 <= config["sp"] <= 315:
            self.sp = config["sp"]
        duration = ticks(config["pulse"])
        if config.get("enabled", True) and 0 < duration <= 100:
            if not self.enabled:
                self.start = max(10, ticks(config["coast"]))
            self._control(config)
            self.enabled = True
            self.command = self._pulse(config, duration)
        else:
            self.enabled = self.auto = self.in_band = False
            self.cv = self.integral = 0.
            self.command = self.last = self.left = self.off = 0
        self.count += 1
        return dict(t=self.count / 10, pv=self.pv, sp=self.sp, cv=self.cv,
                    pos=pos, flow=self.flow, up=int(self.command > 0), down=int(self.command < 0))


def calibrate(config):
    """Измерения на отдельной механической модели с известным закрытым краем."""
    valve = Valve(dict(config, opening=0.))
    valve.slack = 0
    measurements = {}
    gaps = []
    for direction, name, end in ((1, "openTime", 100.), (-1, "closeTime", 0.)):
        moving = 0
        idle = 0
        for _ in range(10200):
            old = valve.pos
            valve.move(direction, config)
            if abs(valve.pos - old) < 1e-9:
                idle += 1
            else:
                moving += 1
            if abs(valve.pos - end) < 1e-9:
                break
        else:
            raise ValueError("За время пробы виртуальный привод не достиг концевика")
        gaps.append(idle)
        measurements[name] = moving / 10
    measurements["backlash"] = sum(gaps) / 20
    # Выбег измеряем в середине хода, где его не скрывает концевик.
    for _ in range(10200):
        valve.move(1, config)
        if valve.pos >= 50:
            break
    for count in range(51):
        old = valve.pos
        valve.move(0, config)
        if valve.pos >= 100:
            raise ValueError("Выбег ограничен концевиком. Измерение недоступно")
        if valve.pos == old:
            measurements["coast"] = count / 10
            return measurements
    raise ValueError("Выбег больше окна измерения")


def _trial(config):
    plant = Plant(config)
    iae = peak = 0.
    starts = 0
    for _ in range(6000):
        previous = plant.command
        plant.step(config)
        error = abs(plant.sp - plant.pv)
        peak = max(peak, error)
        iae += error * .1
        if plant.command and not previous:
            starts += 1
    return dict(kp=config["kp"], ti=config["ti"], iae=round(iae, 2),
                peak=round(peak, 2), starts=starts, final=round(plant.pv, 2))


def tune(config):
    """Сравнить профили на одинаковой ступени нагрузки за 600 с."""
    test = dict(config, enabled=True, manual=None, disturb=config["disturb"] or -1.2)
    if not 1 <= ticks(test["pulse"]) <= 100 or not -315 <= test["sp"] <= 315:
        raise ValueError("Для подбора проверьте длительность импульса и уставку")
    before = best = _trial(test)

    def cost(result):
        return result["iae"] + 10 * result["peak"] + 2 * result["starts"]

    tolerance = max(test["dead"], abs(before["final"] - test["sp"]))
    for kp in (.6, .9, 1.2, 1.6):
        for ti in (20., 40., 80., 120.):
            candidate = _trial(dict(test, kp=kp, ti=ti))
            if (candidate["iae"] < before["iae"] and candidate["peak"] <= before["peak"]
                    and abs(candidate["final"] - test["sp"]) <= tolerance
                    and cost(candidate) < cost(best)):
                best = candidate
    return dict(before=before, after=best)
