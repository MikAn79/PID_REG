# -*- coding: utf-8 -*-
"""
Численные тесты алгоритма FB_PID.
Тесты проверяют Python-модель. Независимый исполнитель ST запускает те же
сценарии для FB_PID.st и FB_ProcessModel.st.
Время установления измеряется в полосе ±(DeadBand + 0.000001 МПа); точный флаг InDeadBand выводится отдельно.
"""
import argparse
import json
import math
from pathlib import Path
from pid_model import FB_PID, FB_ProcessModel, Status

TS = 0.1
BASE = dict(kp=20.0, ti=10.0, td=1.0, tf=0.2, dead_band=0.02,
            out_min=0.0, out_max=100.0)
PLANT = dict(gain=0.05, tau=5.0, ts=TS, y0=1.2)   # объект из примера (МПа, %)
TOL = 1e-6   # Полоса установления в МПа сверх DeadBand, без изменения алгоритма
VERSION = "1.1.0"

results = []

def record(num, name, conditions, observed, criteria, passed):
    results.append(dict(num=num, name=name, conditions=conditions,
                        observed=observed, criteria=criteria, passed=passed))
    print(f"[{'PASS' if passed else 'FAIL'}] Тест {num}. {name}")
    for o in observed:
        print("        " + o)

def mkpid():
    return FB_PID()

def last_tight(vals, tol=TOL):
    """Индекс последнего viol-элемента; -1 если нарушений нет."""
    last = -1
    for i, v in enumerate(vals):
        if v > tol:
            last = i
    return last

def sim(pid, model, n, sp_fn, dist_fn=lambda t: 0.0, pv_fn=None, **kw):
    """Общий цикл: sp_fn(t)->уставка, dist_fn(t)->возмущение,
    pv_fn(t)->искусственное PV (если задано, модель не используется).
    Возвращает список кортежей (t, PV, CV, I, D, Error, ErrorPID, P,
    Status, InDeadBand, Saturated)."""
    hist = []
    for k in range(n):
        t = k * TS
        sp = sp_fn(t)
        params = dict(BASE)
        params.update(kw)
        if pv_fn is not None:
            pv = pv_fn(t)
        else:
            pv = model.update(cv=pid.CV, disturb=dist_fn(t))
        pid.update(sp=sp, pv=pv, enable=True, auto_mode=True, reset=False, **params)
        hist.append((t, pv, pid.CV, pid.I, pid.D, pid.Error, pid.ErrorPID,
                     pid.P, pid.Status, pid.InDeadBand, pid.Saturated))
    return hist

def err_tight(h):
    """Величина выхода за зону: max(0, |Error| - DeadBand)."""
    return max(0.0, abs(h[5]) - BASE["dead_band"])


def test01():
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    hist = sim(pid, model, 5000, lambda t: 1.2 if t < 20.0 else 1.5)
    final_err = abs(hist[-1][5])
    pv_max = max(h[1] for h in hist if h[0] >= 20.0)
    overshoot = max(0.0, (pv_max - 1.5) / 0.3 * 100.0)
    li = last_tight([err_tight(h) for h in hist])
    t_settle = hist[li + 1][0] if li + 1 < len(hist) else None
    passed = (final_err <= BASE["dead_band"] + TOL and overshoot < 5.0
              and t_settle is not None)
    record(1, "Ступенчатое изменение уставки",
           "SP: 1.2 -> 1.5 МПа при t = 20 с; объект: K = 0.05 МПа/%, T = 5 с; "
           "ПИД с зоной 0.02 МПа.",
           [f"Конечная ошибка = {final_err:.12f} МПа, InDeadBand={hist[-1][9]}",
            f"Перерегулирование = {overshoot:.2f} % от ступени",
            f"Вход в полосу DeadBand + {TOL} МПа до конца прогона: t = {t_settle} с"],
           ["Конечная ошибка <= DeadBand + 0.000001 МПа",
            "Перерегулирование < 5 %",
            "PV остаётся в полосе установления до конца прогона"],
           passed)
    return hist

def test02():
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    hist = sim(pid, model, 5000, lambda t: 1.5,
               dist_fn=lambda t: 0.3 if 100.0 <= t < 150.0 else 0.0)
    dev = max(abs(1.5 - h[1]) for h in hist if 100.0 <= h[0] < 150.0)
    after = [h for h in hist if h[0] >= 150.0]
    li = last_tight([err_tight(h) for h in after])
    t_rec = after[li + 1][0] if li + 1 < len(after) else None
    elapsed = t_rec - after[0][0] if t_rec is not None else None
    final_err = abs(hist[-1][5])
    passed = (dev < 0.2 and final_err <= BASE["dead_band"] + TOL
              and t_rec is not None)
    record(2, "Воздействие внешнего возмущения",
           "Уставка 1.5 МПа; в t = 100...150 с к выходу объекта прибавляется "
           "возмущение +0.3 МПа.",
           [f"Макс. отклонение PV под возмущением = {dev:.4f} МПа",
            f"Возврат в полосу установления: t = {t_rec} с, после снятия прошло {elapsed} с",
            f"Конечная ошибка = {final_err:.12f} МПа, InDeadBand={hist[-1][9]}"],
           ["Отклонение PV под возмущением < 0.2 МПа",
            "Возврат в полосу DeadBand + 0.000001 МПа после снятия возмущения"],
           passed)
    return hist

def test03():
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    hist = sim(pid, model, 800, lambda t: 10.0)
    cv_end = hist[-1][2]
    i_max = max(h[3] for h in hist)
    # При PV около 5 МПа остаётся 0.2 п.п. запаса без D.
    # Проверяем каждый шаг по фактическим P и D этого такта.
    i_prev = 0.0
    max_excess = 0.0
    for h in hist:
        headroom = max(0.0, BASE["out_max"] - (h[7] + h[4]) - i_prev)
        max_excess = max(max_excess, h[3] - i_prev - headroom)
        i_prev = h[3]
    # Две единицы последнего разряда REAL32 в масштабе выхода 100%.
    roundoff = 2 * 2**-17
    passed = (cv_end == 100.0 and max_excess <= roundoff
              and hist[-1][10] and hist[-1][8] == Status.SATURATED)
    record(3, "Насыщение выходного сигнала",
           "Уставка 10.0 МПа (требуемое CV = 200 % > OutMax = 100 %).",
           [f"Конечное CV = {cv_end:.6f} %, PV = {hist[-1][1]:.8f} МПа",
            f"Максимум I = {i_max:.6f} п.п., превышение доступного шага = {max_excess:.8g} п.п."],
           ["CV доходит до OutMax = 100 %, Saturated=TRUE и Status=4",
            "Рост I за каждый такт не превышает запас по CV до верхнего предела"],
           passed)
    return hist

def test04():
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    hist = []
    for k in range(6000):
        t = k * TS
        sp = 10.0 if t < 60.0 else 1.5
        pv = model.update(cv=pid.CV, disturb=0.0)
        pid.update(sp=sp, pv=pv, enable=True, auto_mode=True, **BASE)
        hist.append((t, pv, pid.CV, pid.I, pid.Error, pid.Saturated))
    idx60 = next(i for i, h in enumerate(hist) if h[0] >= 60.0)
    t_exit = next((hist[i][0] for i in range(idx60, len(hist))
                   if hist[i][2] < 100.0 - 0.5), None)
    dip = min(h[1] for h in hist[idx60:])
    i_min = min(h[3] for h in hist[idx60:])
    errs = [max(0.0, abs(h[4]) - BASE["dead_band"]) for h in hist[idx60:]]
    li = last_tight(errs)
    t_reband = hist[idx60 + li + 1][0] if li + 1 < len(errs) else None
    final_err = abs(hist[-1][4])
    passed = (t_exit is not None and t_exit <= 61.0 and dip > -1.0
              and i_min > -1.0 and final_err <= BASE["dead_band"] + TOL
              and t_reband is not None and t_reband <= 400.0)
    record(4, "Выход из насыщения",
           "Продолжение теста 3: в t = 60 с уставка меняется 10.0 -> 1.5 МПа.",
           [f"Выход из насыщения (CV < 99.5 %) в t = {t_exit} с "
            f"({(t_exit - 60.0) if t_exit else float('nan'):.1f} с после смены уставки)",
            f"Минимум PV в переходном процессе = {dip:.4f} МПа",
            f"Минимум I = {i_min:.4f} (отрицательного разворачивания нет)",
            f"Возврат в полосу установления: t = "
            f"{t_reband if t_reband else 'не достигнут'} с",
            f"Конечная ошибка = {final_err:.5f} МПа"],
           ["Выход из насыщения в течение 1 с после смены уставки (быстрый, "
            "без ожидания размотра интегратора)",
            "PV не уходит в отрицательную область, интегратор не разворачивается",
            "PV возвращается в полосу установления не позднее t = 400 с",
            "Конечная ошибка <= DeadBand + 0.000001 МПа"],
           passed)
    return hist

def test05():
    """Тест 5. Переключение ручной/автоматический режим (безударное)."""
    DB = BASE["dead_band"]
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    hist = []
    for k in range(6000):
        t = k * TS
        auto = not (100.0 <= t < 130.0)
        mo = pid.CV                      # ManualOut = текущее CV
        pv = model.update(cv=pid.CV)
        pid.update(sp=1.5, pv=pv, enable=True, auto_mode=auto, reset=False,
                   manual_out=mo, **BASE)
        hist.append((t, pv, pid.CV, pid.Status, auto, pid.ErrorPID))
    i130 = next(i for i, h in enumerate(hist) if h[0] >= 130.0)
    jump = abs(hist[i130][2] - hist[i130 - 1][2])   # скачок при возврате в авто
    switch_ok = jump == 0.0
    i100 = next(i for i, h in enumerate(hist) if h[0] >= 100.0)
    jump_in = abs(hist[i100][2] - hist[i100 - 1][2])  # скачок при уходе в ручн.
    cv_manual = [h[2] for h in hist[i100:i130]]
    man_ok = (all(h[3] == Status.MANUAL for h in hist[i100:i130])
              and max(cv_manual) - min(cv_manual) < 1e-9)
    final_err = abs(hist[-1][1] - 1.5)
    passed = switch_ok and jump_in < 1e-9 and man_ok and final_err <= DB + TOL
    record(5, "Переключение ручного/автоматического режима",
           ["Автоматический режим до t=100 с; ManualOut=CV (трекинг) "
            "в t=100..130 с; возврат в автоматический режим с t=130 с; "
            "прогноз до 600 с"],
           [f"Скачок CV при уходе в ручной режим = {jump_in:.2e} %",
            f"Скачок CV при возврате в автоматический режим = {jump:.2e} %",
            "CV постоянно в ручном режиме и Status=1 (ручной): "
            f"{man_ok}",
            f"Конечная ошибка |SP-PV| = {final_err:.5f} МПа"],
           ["Изменение CV при каждом переключении равно 0",
            "В ручном режиме CV=ManualOut, Status=1",
            "Конечная ошибка <= DeadBand + 0.000001 МПа"],
           passed)
    return hist

def test06():
    """Тест 6. Сброс регулятора (Reset)."""
    DB = BASE["dead_band"]
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    reset_ok, i_after, hist = True, None, []
    for k in range(5000):
        t = k * TS
        reset = 30.0 <= t < 31.0
        pv = model.update(cv=pid.CV)
        pid.update(sp=1.5, pv=pv, enable=True, auto_mode=True, reset=reset,
                   **BASE)
        if reset:
            if not (pid.CV == 0.0 and pid.I == 0.0
                    and pid.Status == Status.STOPPED):
                reset_ok = False
        elif i_after is None and t >= 31.0:
            i_after = pid.I              # первый такт после снятия сброса
        hist.append((t, pv, pid.CV, pid.I, pid.Status))
    final_err = abs(hist[-1][1] - 1.5)
    passed = reset_ok and i_after is not None and i_after < 0.5 \
        and final_err <= DB + TOL
    record(6, "Сброс регулятора",
           ["Регулирование до t=30 с; Reset=TRUE в t=30..31 с; "
            "далее автоматический режим до 500 с"],
           [f"Во время Reset: CV=0, I=0, Status=0 (остановлен): {reset_ok}",
            f"I в первом такте после сброса = {i_after:.4f} "
            "(накопление начинается с нуля)",
            f"Конечная ошибка |SP-PV| = {final_err:.5f} МПа"],
           ["CV=0, I=0, Status=0 во время Reset",
            "Интегратор после сброса разгоняется с нуля (I первого такта < 0.5)",
            "Конечная ошибка <= DeadBand + 0.000001 МПа"],
           passed)

def test07():
    """Тест 7. Отключение и повторное включение (Enable)."""
    DB = BASE["dead_band"]
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    off_ok, i_on, hist = True, None, []
    for k in range(5000):
        t = k * TS
        enable = not (50.0 <= t < 60.0)
        pv = model.update(cv=pid.CV)
        pid.update(sp=1.5, pv=pv, enable=enable, auto_mode=True, reset=False,
                   **BASE)
        if not enable:
            if not (pid.CV == 0.0 and pid.Status == Status.STOPPED
                    and pid.I == 0.0):
                off_ok = False
        elif i_on is None and t >= 60.0:
            i_on = pid.I                 # первый такт после включения
        hist.append((t, pv, pid.CV, pid.I, pid.Status))
    final_err = abs(hist[-1][1] - 1.5)
    passed = off_ok and i_on is not None and i_on < 0.5 \
        and final_err <= DB + TOL
    record(7, "Отключение и повторное включение",
           ["Регулирование до t=50 с; Enable=FALSE в t=50..60 с; "
            "повторное включение с t=60 с; прогноз до 500 с"],
           [f"При Enable=FALSE: CV=0, I=0, Status=0: {off_ok}",
            f"I в первом такте после включения = {i_on:.4f} "
            "(состояние инициализировано с нуля)",
            f"Конечная ошибка |SP-PV| = {final_err:.5f} МПа"],
           ["При Enable=FALSE CV=0, Status=0, состояние очищено",
            "После включения регулятор стартует с чистого состояния",
            "Конечная ошибка <= DeadBand + 0.000001 МПа"],
           passed)

def test08():
    """Тест 8. Некорректные входные параметры."""
    bad_cases = [
        ("Kp = -1", dict(kp=-1.0)),
        ("Ti = -5", dict(ti=-5.0)),
        ("Td = -1", dict(td=-1.0)),
        ("Tf = -0.1", dict(tf=-0.1)),
        ("DeadBand = -0.5", dict(dead_band=-0.5)),
        ("CycleTime = 0", dict(cycle_time=0.0)),
        ("OutMin > OutMax", dict(out_min=100.0, out_max=0.0)),
    ]
    lines, ok = [], True
    for name, b in bad_cases:
        p = mkpid()
        p.update(sp=1.5, pv=1.4, enable=True, auto_mode=True,
                 **{**BASE, **b})
        lines.append(f"{name}: Fault={p.Fault}, CV={p.CV:.1f}, "
                     f"Status={p.Status}")
        ok = ok and p.Fault and p.CV == 0.0 and p.Status == Status.FAULT
        p.update(sp=1.5, pv=1.4, enable=True, auto_mode=True, **BASE)
        ok = ok and not p.Fault and p.CV > 0.0 and p.Status == Status.AUTO
        lines.append(f"  Исправление на том же блоке: Fault={p.Fault}, Status={p.Status}")
    record(8, "Некорректные входные параметры",
           ["Последовательная подача заведомо недопустимых параметров "
            "(отрицательные Kp/Ti/Td/Tf/DeadBand, CycleTime=0, OutMin>OutMax), "
            "затем возврат к корректным"],
           lines,
           ["При любом недопустимом параметре: Fault=TRUE, CV=0, Status=16",
            "После исправления параметров Fault=FALSE, работа восстановлена"],
           ok)

def test09():
    """Тест 9. Изменение направления регулирования (Reverse).

    Охлаждаемый объект: gain < 0 (рост CV снижает PV), постоянное
    тепловозмущение Disturb = +2.0 МПа, естественное равновесие 2.0 МПа.
    Reverse=TRUE  - обратное действие (охлаждение): PV -> SP.
    Reverse=FALSE - прямое действие: положительная обратная связь,
                    регулятор "убегает" (CV -> 0, PV -> 2.0 МПа).
    """
    DB = BASE["dead_band"]
    cool = dict(gain=-0.05, tau=5.0, ts=TS, y0=2.5)
    p1, m1 = mkpid(), FB_ProcessModel(**cool)
    h1 = sim(p1, m1, 4500, lambda t: 1.5, lambda t: 2.0, reverse=True)
    p2, m2 = mkpid(), FB_ProcessModel(**cool)
    h2 = sim(p2, m2, 4500, lambda t: 1.5, lambda t: 2.0, reverse=False)
    err_r = abs(h1[-1][1] - 1.5)
    err_n = abs(h2[-1][1] - 1.5)
    passed = err_r <= DB + TOL and err_n > 0.1
    record(9, "Изменение направления регулирования",
           ["Объект с gain = -0.05 (охлаждение), Disturb=+2.0 МПа, "
            "y0=2.5 МПа, SP=1.5 МПа, 450 с; два прогона: Reverse=TRUE и FALSE"],
           [f"Reverse=TRUE:  конечная ошибка = {err_r:.5f} МПа "
            f"(CV = {h1[-1][2]:.4f} %)",
            f"Reverse=FALSE: конечная ошибка = {err_n:.5f} МПа "
            "(положительная обратная связь, CV уходит в 0 %)"],
           ["При Reverse=TRUE система сходится: ошибка <= DeadBand + 0.000001 МПа",
            "При Reverse=FALSE уставка недостижима: ошибка > 0.1 МПа"],
           passed)

def test10():
    """Тест 10. Работа при Ti = 0 (интегральная составляющая отключена)."""
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    h = sim(pid, model, 2000, lambda t: 1.5, ti=0.0, td=0.0)
    i_max = max(abs(x[3]) for x in h)
    pv_fin = h[-1][1]
    # Теория P-закона: PV = Gain*Kp*(SP-DeadBand)/(1+Gain*Kp) = 0.74 МПа
    pv_theory = PLANT["gain"] * BASE["kp"] * (1.5 - BASE["dead_band"]) \
        / (1.0 + PLANT["gain"] * BASE["kp"])
    passed = i_max == 0.0 and abs(pv_fin - pv_theory) < 1e-3
    record(10, "Работа при Ti = 0 (П-закон)",
           ["Ti = Td = 0, остальные параметры из стендового примера, 200 с"],
           [f"max |I| за весь прогон = {i_max} (интеграл отключён)",
            f"Конечное PV = {pv_fin:.4f} МПа, теория P-закона = "
            f"{pv_theory:.4f} МПа",
            f"Остаточная ошибка = {abs(1.5-pv_fin):.4f} МПа "
            "(для П-закона нормальна)"],
           ["I = 0 на всём интервале",
            "PV совпадает с аналитическим решением П-закона (±0.001 МПа)"],
           passed)

def test11():
    """Тест 11. Работа при Td = 0 (дифференциальная составляющая отключена)."""
    DB = BASE["dead_band"]
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    h = sim(pid, model, 4500, lambda t: 1.5, td=0.0)
    d_max = max(abs(x[4]) for x in h)
    final_err = abs(h[-1][1] - 1.5)
    passed = d_max == 0.0 and final_err <= DB + TOL
    record(11, "Работа при Td = 0 (ПИ-закон)",
           ["Td = 0, остальное как в BASE; объект из примера; 450 с"],
           [f"max |D| за весь прогон = {d_max} (дифференциал отключён)",
            f"Конечная ошибка |SP-PV| = {final_err:.5f} МПа"],
           ["D = 0 на всём интервале",
            "Конечная ошибка <= DeadBand + 0.000001 МПа"],
           passed)

def test12():
    """Проверяет первый такт удержания и полный ход через зону при Td=0."""
    pid = mkpid()
    pid.update(sp=1.5, pv=1.56, auto_mode=False, manual_out=30.0, **BASE)
    h = sim(pid, None, 800, lambda t: 1.5,
            pv_fn=lambda t: 1.56 - 0.06 * max(0.0, min(1.0, (t - 20.0) / 5.0)),
            td=0.0)
    entry = next(i for i, row in enumerate(h) if row[9])
    i_at_entry, cv_at_entry = h[entry - 1][3], h[entry - 1][2]
    held = all(row[9] and row[2] == cv_at_entry and row[3] == i_at_entry
               and row[6] == 0.0 and row[8] == Status.DEAD_BAND for row in h[entry:])
    record(12, "Вход в зону нечувствительности",
           "Из ручного CV=30 % в авто, PV=1.56 → 1.50 МПа на рампе, Td=0.",
           [f"CV при входе {cv_at_entry:.6f} → {h[entry][2]:.6f} %",
            f"I при входе {i_at_entry:.6f} → {h[entry][3]:.6f} п.п., удержание={held}"],
           ["Регулятор входит в зону с ненулевыми CV и I",
            "CV и I равны значениям предыдущего такта весь период удержания"],
           entry > 200 and 0.0 < cv_at_entry < 100.0 and i_at_entry != 0.0 and held)


def test13():
    """Проверяет возобновление интегрирования на обоих краях зоны."""
    observed, ok = [], True
    # Двоично представимые сигналы дают точный граничный тест в REAL32 и float64.
    kw = BASE | dict(sp=1.5, kp=16.0, td=0.0, dead_band=0.03125,
                     ti=2.0, cycle_time=0.125)
    for sign in (1, -1):
        p = mkpid()
        p.update(pv=1.5, auto_mode=False, manual_out=30.0, **kw)
        p.update(pv=1.5 - sign * 0.03125, **kw)
        on_edge = p.InDeadBand and p.ErrorPID == 0.0 and p.CV == 30.0
        p.update(pv=1.5 - sign * 0.0625, **kw)
        previous_i, first_cv = p.I, p.CV
        ok &= (on_edge and not p.InDeadBand and p.ErrorPID == sign * 0.03125
               and p.I == 30.0 + sign * 0.03125 and p.CV == 30.0 + sign * 0.53125)
        p.update(pv=1.5 - sign * 0.0625, **kw)
        ok &= p.I == previous_i + sign * 0.03125
        observed.append(f"Знак ошибки {sign:+d}, CV 30.000000 → {first_cv:.6f} %, "
                        f"I {previous_i:.6f} → {p.I:.6f} п.п.")
    record(13, "Выход из зоны нечувствительности",
           "Проверка обеих точных границ и первого такта снаружи при Td=0.",
           observed,
           ["Равенство |Error| и DeadBand включает удержание",
            "Вне зоны действуют P и шаг I с правильным знаком"], ok)


def test14():
    """Проверяет удержание при колебаниях PV с активным D-фильтром."""
    pid = mkpid()
    pid.update(sp=1.5, pv=1.5, auto_mode=False, manual_out=30.0, **BASE)
    pvf = lambda t: 1.50 + 0.01 * math.sin(2.0 * math.pi * 0.7 * t)
    h = sim(pid, None, 2000, lambda t: 1.5, pv_fn=pvf)
    idb_all = all(x[9] for x in h)
    i_const = all(x[3] == 30.0 for x in h)
    d_max = max(abs(x[4]) for x in h)
    cv_min, cv_max = min(x[2] for x in h), max(x[2] for x in h)
    passed = idb_all and i_const and cv_min == cv_max == 30.0 and 0.5 < d_max < 0.7
    record(14, "Колебания измеренного значения внутри зоны нечувствительности",
           "PV = 1.50 + 0.01*sin(2*pi*0.7*t) МПа, 200 с. Начальный CV=30 %.",
           [f"InDeadBand=TRUE весь период: {idb_all}",
            f"Интегратор не изменялся: {i_const}, max |D| = {d_max:.6f} п.п.",
            f"Диапазон CV: {cv_min:.6f} … {cv_max:.6f} %"],
           ["Всё время InDeadBand=TRUE, I и CV точно постоянны",
            "Действующий D-фильтр даёт амплитуду около 0.606 п.п."],
           passed)
    return h


def test15():
    """Тест 15. Работа с отключенной зоной нечувствительности (DeadBand=0)."""
    p = mkpid()
    zero = {**BASE, "dead_band": 0.0}
    p.update(sp=1.5, pv=1.5, enable=True, auto_mode=True, **zero)
    a = (p.Error, p.ErrorPID, p.InDeadBand)
    delta = 2**-13
    p.update(sp=1.5, pv=1.5 - delta, enable=True, auto_mode=True, **zero)
    b = (p.Error, p.ErrorPID, p.InDeadBand, p.P)
    p.update(sp=1.5, pv=1.5 + delta, enable=True, auto_mode=True, **zero)
    c = (p.Error, p.ErrorPID, p.InDeadBand)
    ok = (a == (0.0, 0.0, False)
          and b == (delta, delta, False, BASE["kp"] * delta)
          and c == (-delta, -delta, False))
    record(15, "Работа с отключенной зоной нечувствительности",
           ["DeadBand = 0; прямая подача ошибок: PV=1.5 и 1.5 ± 2**−13 МПа"],
           [f"При Error = 0:        ErrorPID = {a[1]:.6f}, InDeadBand = {a[2]}",
            f"При Error > 0:  ErrorPID = {b[1]:+.6f}, InDeadBand = {b[2]}, "
            f"P = {b[3]:.4f}",
            f"При Error < 0:  ErrorPID = {c[1]:+.6f}, InDeadBand = {c[2]}"],
           ["При DeadBand = 0 зона нечувствительности отключена: "
            "InDeadBand всегда FALSE",
            "ErrorPID = Error (коррекция нулевая) при любом знаке ошибки"],
           ok)

def test16():
    """Тест 16. Изменение пределов выхода во время работы."""
    DB = BASE["dead_band"]
    pid, model = mkpid(), FB_ProcessModel(**PLANT)
    i_before, lim_ok, sat_during, hist = None, True, False, []
    for k in range(4000):
        t = k * TS
        lim = 100.0 <= t < 200.0
        out_max = 28.0 if lim else 100.0
        pv = model.update(cv=pid.CV)
        params = dict(BASE)
        params["out_max"] = out_max
        pid.update(sp=1.5, pv=pv, enable=True, auto_mode=True, **params)
        if 99.9 <= t < 100.0:
            i_before = pid.I
        if lim:
            if pid.CV > out_max + 1e-9 or pid.I > i_before + 1e-9:
                lim_ok = False
            if pid.Saturated:
                sat_during = True
        hist.append((t, pv, pid.CV, pid.I, pid.Saturated))
    final_err = abs(hist[-1][1] - 1.5)
    sat_end = hist[-1][4]
    passed = lim_ok and sat_during and final_err <= DB + TOL and not sat_end
    record(16, "Изменение пределов выхода во время работы",
           ["Штатная работа (OutMax=100 %) до t=100 с; временное ограничение "
            "OutMax=28 % в t=100..200 с; восстановление пределов; 400 с"],
           [f"CV не превышал новый предел 28 % и I не рос при насыщении: {lim_ok}",
            f"Признак насыщения при ограничении: {sat_during}",
            f"Saturated в конце = {sat_end}",
            f"Конечная ошибка после восстановления пределов = "
            f"{final_err:.5f} МПа"],
           ["CV <= OutMax во время ограничения; Anti-Windup замораживает I",
            "После восстановления пределов насыщение снято, система вернулась "
            "к уставке: ошибка <= DeadBand + 0.000001 МПа"],
           passed)

def test_formulas():
    """Аналитические значения, точно представимые в обоих форматах."""
    p = mkpid()
    kw = dict(sp=1.5, kp=16.0, ti=2.0, td=0.25, tf=0.125, cycle_time=0.125,
              dead_band=0.03125, out_min=0.0, out_max=100.0)
    scans = []
    for pv in (1.4375, 1.421875, 1.484375):
        p.update(pv=pv, **kw)
        scans.append((p.ErrorPID, p.P, p.I, p.D, p.CV, p.InDeadBand))
    # D = Dprev/2 + 16*(PVprev-PV); шаг I = ErrorPID. Последний CV удерживается.
    expected = [
        (0.03125, 0.5, 0.03125, 0.0, 0.53125, False),
        (0.046875, 0.75, 0.078125, 0.25, 1.078125, False),
        (0.0, 0.0, 0.078125, -0.875, 1.078125, True),
    ]
    record("F", "Сверка с аналитическими формулами (3 цикла)",
           "PV: 1.4375 → 1.421875 → 1.484375 при SP=1.5, DeadBand=0.03125.",
           [f"Цикл {i}: ErrorPID={e}, P={prop}, I={integ}, D={der}, CV={cv}, InDeadBand={band}"
            for i, (e, prop, integ, der, cv, band) in enumerate(scans, 1)],
           ["Все составляющие и CV точно совпадают с ручным расчётом",
            "На третьем такте I и CV удерживаются одновременно с изменением D"],
           scans == expected)


def test_regression():
    """Целевые переходы, границы и тесты точности накопления."""
    kw = BASE | dict(sp=1.5, kp=16.0, ti=2.0, td=0.25, tf=0.125,
                     cycle_time=0.125, dead_band=0.03125, out_min=-100.0)

    def step(p, pv=1.5, **changes):
        p.update(**(kw | dict(pv=pv) | changes))
        return p.CV

    def manual(p, cv=30.0, **changes):
        return step(p, auto_mode=False, manual_out=cv, **changes)

    exit_ok, trace = True, []
    for sign in (1, -1):
        p = mkpid()
        manual(p)
        step(p)
        inside_pv = 1.5 - sign * 0.015625
        outside_pv = 1.5 - sign * 0.046875
        step(p, inside_pv)
        cv_prev, d_prev = p.CV, p.D
        cv_now = step(p, outside_pv)
        # Dprev=±0.25, D=±0.625, P=±0.25, ΔI=±0.015625.
        exit_ok &= (cv_prev == 30.0 and d_prev == sign * 0.25 and not p.InDeadBand
                    and p.D == sign * 0.625 and p.I == 30.0 - d_prev + sign * 0.015625
                    and cv_now == cv_prev + sign * 0.640625)
        trace.append(f"Знак {sign:+d}, D {d_prev} → {p.D}, CV {cv_prev} → {cv_now} %")
    record("DB-3", "Выход из зоны с активным D", "Переход через каждый край зоны.",
           trace, ["Изменение CV состоит из нового P, изменения D за такт и шага I"], exit_ok)

    p = mkpid()
    manual(p)
    held = step(p)
    upper = step(p, out_max=20.0)
    lower = step(p, out_min=35.0)
    reopened = step(p)
    record("DB-5", "Пределы при удержании", "Последовательно сжимаем диапазон с разных сторон.",
           [f"CV: {held} → {upper} → {lower} → {reopened} %, I={p.I} п.п."],
           ["CV сразу ограничен обоими пределами и сохраняет последнее ограниченное значение",
            "I заморожен"], (held, upper, lower, reopened, p.I) == (30, 20, 35, 35, 30))

    flags_ok, traces = True, []
    for changes, status, fault in [
        (dict(reset=True), Status.STOPPED, False),
        (dict(enable=False), Status.STOPPED, False),
        (dict(kp=-1.0, reset=True), Status.FAULT, True),
        (dict(kp=-1.0, enable=False), Status.STOPPED, True),
    ]:
        p = mkpid()
        manual(p)
        step(p)
        step(p, out_min=20.0, **changes)
        flags_ok &= (
            (p.CV, p.I, p.D, p.Error, p.ErrorPID, p.P) == (0.0,) * 6
            and not p.Saturated and not p.InDeadBand and p.Status == status and p.Fault == fault
        )
        traces.append(f"{changes} → CV={p.CV}, Status={p.Status}, Fault={p.Fault}")
        flags_ok &= step(p, out_min=20.0) == 20.0 and p.InDeadBand and p.I == 0.0
    manual_cv = manual(p, 45.0)
    flags_ok &= manual_cv == 45.0 and not p.InDeadBand and p.Status == Status.MANUAL
    traces.append(f"Ручной при PV=SP: CV={manual_cv} %, Status={p.Status}")
    record("DB-6", "Приоритеты в зоне и восстановление", "CV=30 %, затем команды при OutMin=20 %.",
           traces, ["Disable, Fault и Reset имеют приоритет. Manual задаёт CV прямо",
                    "После остановки предыдущий CV не используется"], flags_ok)

    traces, signs_ok = [], True
    for reverse in (False, True):
        p = mkpid()
        step(p, 1.0, reverse=reverse)
        step(p, 1.125, reverse=reverse)
        before = p.D
        step(p, 1.125, reverse=not reverse)
        after = p.D
        expect = 2.0 if reverse else -2.0
        signs_ok &= before == expect and after == -expect / 2.0
        traces.append(f"Reverse={reverse}: D {before} → {after} при смене направления")
    p = mkpid()
    step(p, 1.0)
    step(p, 1.0, sp=2.0)
    signs_ok &= p.D == 0.0
    traces.append(f"D после ступени SP при постоянном PV: {p.D}")
    record("D-1/2", "Направление фильтра и независимость от SP",
           "Рост PV с 1 до 1.125, затем инверсия Reverse при постоянном PV.",
           traces, ["Знак D верен, при смене направления накопленный D затухает с новым знаком",
                    "Ступень SP сама по себе D не создаёт"], signs_ok)

    p = mkpid()
    step(p, 1.0, auto_mode=False, manual_out=30.0)
    step(p, 1.125, auto_mode=False, manual_out=110.0, reverse=True)
    history_hidden = p.D == 0.0 and p.CV == 100.0 and p.Saturated
    first = step(p, 1.25, reverse=True, out_max=80.0)
    d_at_switch = p.D
    i_at_switch = p.I
    second = step(p, 1.25, reverse=True, out_max=80.0)
    ok = (history_hidden and first == 80.0 and d_at_switch == 3.0 and i_at_switch == 80.5
          and second == 78.28125 and p.I == 80.28125 and not p.Saturated)
    p = mkpid()
    changes = dict(kp=20.0, td=0.0, ti=1.0, cycle_time=0.1, dead_band=0.0)
    step(p, 1.0, auto_mode=False, manual_out=30.0, **changes)
    regular_track = step(p, 1.0, **changes)
    regular_next = step(p, 1.0, **changes)
    record("M-1", "Трекинг с D и сужением предела", "Рост PV в ручном, Reverse включён до авто.",
           [f"Ручной CV=100 %, первый авто={first} %, второй={second} %",
            f"D первого такта={d_at_switch}, I первого такта={i_at_switch} п.п.",
            f"Ручной → авто без D и смены пределов: CV 30 → {regular_track} → {regular_next} %"],
           ["Первый авто равен предыдущему ручному CV с новым пределом",
            "Фильтр учитывает PV в ручном. I интегрируется со второго такта"],
           ok and regular_track == 30.0 and regular_next == 31.0)

    p = mkpid()
    fresh = step(p, 1.40625, ti=0.0, td=0.0)
    fresh_zero = p.I == 0.0
    manual(p, td=0.0)
    step(p, td=0.0)
    i_before = p.I
    still_held = step(p, ti=0.0, td=0.0)
    cleared_inside = p.I == 0.0
    proportional = step(p, 1.40625, ti=0.0, td=0.0)
    cleared_outside = p.I == 0.0
    resumed = step(p, 1.40625, td=0.0)
    resumed_i = p.I
    direct_disable = step(p, 1.40625, ti=0.0, td=0.0) == 1.0 and p.I == 0.0
    manual(p, td=0.0)
    no_tracking = step(p, 1.40625, ti=0.0, td=0.0)
    cleared_manual = p.I == 0.0
    p = mkpid()
    step(p, 1.0, auto_mode=False, manual_out=30.0, ti=0.0)
    pd_inside = step(p, 1.5, ti=0.0)
    record("I-1/2", "Ti=0 в П и ПД", "Старт, отключение I внутри зоны, выход, возврат Ti, ручной → авто.",
           [f"I до отключения={i_before}; CV в зоне={still_held} %, вне зоны={proportional} %",
            f"После возврата Ti: CV={resumed} %, I={resumed_i} п.п.",
            f"Ручной → П: CV={no_tracking} %, ручной → ПД внутри зоны: CV={pd_inside} %"],
           ["При Ti=0 всегда I=0, в авто внутри зоны CV удерживается",
            "При ручном → авто с Ti=0 первый CV соответствует П/ПД"],
           fresh_zero and fresh == 1.0 and i_before == 30.0 and still_held == 30.0
           and cleared_inside and proportional == 1.0 and cleared_outside
           and resumed == 1.0625 and resumed_i == 0.0625
           and direct_disable and no_tracking == 1.0 and cleared_manual
           and pd_inside == -8.0 and p.I == 0.0 and p.InDeadBand)

    aw_ok, traces = True, []
    for sign in (1, -1):
        p = mkpid()
        window = dict(out_min=-100.0, out_max=100.0)
        options = dict(pv=0.0, kp=1.0, ti=0.5625, cycle_time=0.125)
        for _ in range(10):
            p.update(sp=sign * 90.0, **options, **window)
            aw_ok &= p.CV == sign * 100.0 and p.I == sign * 10.0 and p.Saturated
        start_cv, start_i = p.CV, p.I
        p.update(sp=sign * 90.0, **options, out_min=-80.0, out_max=80.0)
        aw_ok &= p.CV == sign * 80.0 and p.I == start_i and p.Saturated
        narrow = p.CV
        p.update(sp=-sign * 10.0, **options, **window)
        aw_ok &= -3.0 < sign * p.CV < -2.0 and not p.Saturated
        traces.append(f"CV {start_cv} → {narrow} → {p.CV:.6f} %, I при ограничении {start_i} п.п.")
    record("AW-1/2/3", "Anti-Windup на обоих пределах",
           "P=±90, шаг I около ±20. Десять тактов, сужение и обратная ступень.",
           traces, ["CV доходит до обеих границ и остаётся там при прежней ошибке",
                    "При сужении I не накапливается наружу, обратная ошибка сразу выводит из насыщения"],
           aw_ok)

    p = mkpid()
    flags = []
    for value in (-100.0, 0.0, 100.0):
        manual(p, value)
        flags.append((float(p.CV), bool(p.Saturated), p.Status))
    step(p, out_min=40.0, out_max=40.0)
    record("S-1", "Точное достижение границы",
           "Ручные задания на обеих границах и внутри, затем диапазон из одной точки.",
           [f"(CV, Saturated, Status): {flags}, совпадающие границы: CV={p.CV}, Status={p.Status}"],
           ["Ручной статус остаётся 1 и Saturated отражает фактическую границу",
            "При совпадающих границах в авто Status=4"],
           flags == [(-100, True, 1), (0, False, 1), (100, True, 1)]
           and p.CV == 40.0 and p.Saturated and p.Status == Status.SATURATED)

    p = mkpid()
    tiny = dict(cycle_time=0.125, ti=1.0, pv=0.0)
    p.update(auto_mode=False, manual_out=30.0, **tiny)
    p.update(**tiny)
    for _ in range(1024):
        p.update(sp=2**-20, **tiny)
    expected_i = 30.0 + 2**-13
    plant = FB_ProcessModel(gain=1.0, tau=127.0, ts=1.0, y0=1.5)
    for _ in range(128):
        y = plant.update(cv=1.5 + 2**-17)
    expected_y = 1.5 + 2**-17 * (1.0 - (127 / 128)**128)
    plant.update(enable=False)
    restarted_y = plant.update(cv=1.5)
    record("T-1", "Накопление шагов меньше шага REAL32",
           "1024 шага I от 30 % и 128 малых шагов модели объекта от Y0=1.5.",
           [f"I={p.I:.12f}, ожидается {expected_i:.12f}",
            f"Y={y:.12f}, ожидается {expected_y:.12f}, после перезапуска {restarted_y}"],
           ["I накапливает 1024 точных малых шага",
            "Y отличается от аналитического решения не более чем на один ULP REAL32 при Y=1.5"],
           p.I == expected_i and abs(y - expected_y) <= 2**-23 and restarted_y == 1.5)


def make_plots(directory, h1, h2, h3, h5, h14):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def trace(ax, hist, index, label, color=None):
        ax.plot([x[0] for x in hist], [x[index] for x in hist], label=label, color=color)
        ax.set_ylabel(label)
        ax.grid(alpha=0.3)

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(directory / name, dpi=120)
        plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for ax, hist, title in zip(axes, (h1, h2), ("Ступень SP", "Возмущение +0.3 МПа")):
        trace(ax, hist, 1, "PV, МПа")
        t = [x[0] for x in hist]
        sp = [1.2 if hist is h1 and x < 20.0 else 1.5 for x in t]
        db = BASE["dead_band"]
        ax.step(t, sp, where="post", color="tab:green", linestyle="--", label="SP")
        ax.fill_between(t, [x - db for x in sp], [x + db for x in sp], step="post",
                        alpha=0.13, color="tab:green", label="Зона нечувствительности")
        if hist is h2:
            ax.axvspan(100, 150, color="tab:orange", alpha=0.15)
        ax.set_title(title)
        ax.legend(loc="lower right")
    axes[-1].set_xlabel("Время, с")
    save(fig, "test01_test02.png")

    fig, axes = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    trace(axes[0], h3, 2, "CV, %", "tab:red")
    axes[0].axhline(100.0, color="black", linestyle="--", label="OutMax")
    axes[0].set_title("Достижение верхнего предела при SP = 10 МПа")
    axes[0].legend()
    trace(axes[1], h3, 3, "I, п.п.")
    axes[-1].set_xlabel("Время, с")
    save(fig, "test03_saturation.png")

    fig, axes = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    trace(axes[0], h5, 1, "PV, МПа")
    trace(axes[1], h5, 2, "CV, %", "tab:red")
    for ax in axes:
        ax.axvspan(100, 130, color="tab:orange", alpha=0.15)
        ax.set_xlim(75, 165)
    axes[0].set_title("Ручной режим с 100 до 130 с")
    axes[-1].set_xlabel("Время, с")
    save(fig, "test05_modes.png")

    fig, axes = plt.subplots(3, 1, figsize=(9, 6), sharex=True)
    trace(axes[0], h14, 1, "PV, МПа")
    axes[0].axhspan(1.48, 1.52, alpha=0.13, color="tab:green")
    axes[0].set_ylim(1.475, 1.525)
    axes[0].set_title("Удержание CV при колебаниях PV внутри зоны")
    trace(axes[1], h14, 4, "D, п.п.", "tab:purple")
    trace(axes[2], h14, 2, "CV, %", "tab:red")
    axes[2].set_xlim(0, 10)
    axes[2].set_ylim(29, 31)
    axes[-1].set_xlabel("Время, с")
    save(fig, "test14_deadband.png")
    return sorted(directory.glob("*.png"))


def run_suite():
    results.clear()
    print(f"ПИД-регулятор {VERSION}")
    h1, h2, h3 = test01(), test02(), test03()
    test04(); h5 = test05(); test06(); test07(); test08(); test09()
    test10(); test11(); test12(); test13(); h14 = test14(); test15(); test16()
    test_formulas()
    test_regression()
    return h1, h2, h3, h5, h14


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Стендовый прогон Python-модели")
    parser.add_argument("--no-plots", action="store_true", help="Проверить без matplotlib")
    args = parser.parse_args()
    histories = run_suite()
    output = Path(__file__).resolve().parent / "reports" / VERSION
    output.mkdir(parents=True, exist_ok=True)
    n_pass = sum(1 for r in results if r["passed"])
    print(f"\nИТОГ: {n_pass}/{len(results)} тестов пройдено")
    for r in results:
        if not r["passed"]:
            print("  ПРОВАЛ:", r["num"], r["name"])
    with (output / "results.json").open("w", encoding="utf-8") as f:
        json.dump({"version": VERSION, "tests": results}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if not args.no_plots:
        plot_directory = output / "plots"
        plot_directory.mkdir(exist_ok=True)
        plots = make_plots(plot_directory, *histories)
        print("Графики:", ", ".join(str(p.relative_to(output)) for p in plots))
    raise SystemExit(n_pass != len(results))
