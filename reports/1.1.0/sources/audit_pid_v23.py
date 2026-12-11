#!/usr/bin/env python3
"""Независимый прогон подмножества ST на доверенных локальных исходниках.

Запуск из корня проекта: python3 audit/audit_pid_v23.py .
Исполнитель проверяет логику двух FB. Проверка структуры PLC_PRG статическая.
NumPy нужен для отдельного прогона с округлением REAL32.
"""
import argparse
import math
import random
import re
import sys
from functools import partial
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("project", type=Path)
args = parser.parse_args()
src = args.project.resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(src))
from pid_model import FB_PID, FB_ProcessModel
import run_tests

outputs = ["CV", "Error", "ErrorPID", "P", "I", "D", "InDeadBand", "Saturated", "Fault", "Status"]
input_map = {
    "enable":"enable", "auto_mode":"automode", "reset":"reset", "sp":"sp", "pv":"pv",
    "kp":"kp", "ti":"ti", "td":"td", "tf":"tf", "cycle_time":"cycletime",
    "dead_band":"deadband", "out_min":"outmin", "out_max":"outmax",
    "manual_out":"manualout", "reverse":"reverse"
}
defaults = dict(enable=True, auto_mode=True, reset=False, sp=0., pv=0.,
                kp=1., ti=0., td=0., tf=0., cycle_time=.1, dead_band=0.,
                out_min=0., out_max=100., manual_out=0., reverse=False)

def translate(path):
    source = re.sub(r"\(\*.*?\*\)", "", path.read_text(encoding="utf-8"), flags=re.S)
    declarations = list(re.finditer(r"\bVAR(?:_INPUT|_OUTPUT)?\b(.*?)\bEND_VAR\b", source, re.S | re.I))
    types, initial = {}, {}
    for block in declarations:
        for name, ty, value in re.findall(r"(\w+)\s*:\s*(REAL|BOOL|UINT)\s*(?::=\s*([^;]+))?\s*;", block[1], re.I):
            key = name.lower()
            types[key] = ty.upper()
            initial[key] = value.strip().upper() == "TRUE" if ty.upper() == "BOOL" else float(value or 0)
    body = source[declarations[-1].end():].strip()
    def expr(s):
        def token(m):
            t = m.group()
            if t.lower() in types:
                return f"v[{t.lower()!r}]"
            if t.upper() in {"AND", "OR", "NOT"}:
                return t.lower()
            if t.upper() in {"TRUE", "FALSE"}:
                return t.capitalize()
            if t.upper() == "ABS":
                return "abs"
            raise ValueError(f"Unsupported expression token: {t}")
        s = re.sub(r"\b[A-Za-z_]\w*\b", token, " ".join(s.split()))
        return re.sub(r"(?<![<>!=])=(?!=)", "==", s.replace("<>", "!="))
    # Поддерживаются инструкции, используемые в двух проверяемых блоках.
    stmts = re.findall(r"\b(?:IF|ELSIF)\b.*?\bTHEN\b|\bELSE\b|\bEND_IF\b\s*;|\bRETURN\s*;|\b\w+\s*:=\s*[^;]+;|\bEND_FUNCTION_BLOCK\b", body, re.S | re.I)
    if re.sub(r"\s+", "", "".join(stmts)) != re.sub(r"\s+", "", body):
        raise ValueError("Unparsed ST statement")
    code = ["def step(v, put):"]
    depth = 1
    for stmt in stmts:
        stmt = stmt.strip()
        m = re.match(r"(IF|ELSIF)\s+(.*?)\s+THEN$", stmt, re.I | re.S)
        if m:
            if m[1].upper() == "ELSIF":
                depth -= 1
            code.append("    "*depth + ("if " if m[1].upper()=="IF" else "elif ") + expr(m[2]) + ":")
            depth += 1
        elif stmt.upper() == "ELSE":
            depth -= 1
            code.append("    "*depth+"else:")
            depth += 1
        elif stmt.upper().startswith("END_IF"):
            depth -= 1
        elif stmt.upper().startswith("RETURN"):
            code.append("    "*depth+"return")
        elif stmt.upper() == "END_FUNCTION_BLOCK":
            pass
        else:
            m = re.fullmatch(r"(\w+)\s*:=\s*(.*);", stmt, re.S)
            if not m:
                raise ValueError(stmt)
            code.append("    "*depth + f"put({m[1].lower()!r}, {expr(m[2])})")
    if depth != 1:
        raise ValueError("Unbalanced IF")
    ns = {}
    exec(compile("\n".join(code), str(path), "exec"), ns)
    return ns["step"], types, initial

class STBlock:
    def __init__(self, spec, real=float):
        self.step, self.types, initial = spec
        self.real = real
        self.v = {}
        for k, val in initial.items(): self.put(k, val)
    def put(self, k, val):
        self.v[k] = self.real(val) if self.types[k] == "REAL" else int(val) if self.types[k] == "UINT" else bool(val)
    def __getattr__(self, k):
        if k.lower() in self.v: return self.v[k.lower()]
        raise AttributeError(k)

spec = translate(src/"FB_PID.st")
plant_spec = translate(src/"FB_ProcessModel.st")
class STPID(STBlock):
    def __init__(self, real=float): super().__init__(spec, real)
    def update(self, **kw):
        for k, val in (defaults | kw).items(): self.put(input_map[k], val)
        self.step(self.v, self.put)
class STPlant(STBlock):
    def __init__(self, gain, tau, ts, y0, real=float):
        super().__init__(plant_spec, real)
        for k, v in dict(gain=gain, ttau=tau, ts=ts, y0=y0).items(): self.put(k,v)
    def update(self, enable=True, cv=0., disturb=0.):
        for k, v in dict(enable=enable, cv=cv, disturb=disturb).items(): self.put(k,v)
        self.step(self.v, self.put)
        return self.Y

def validate_structure():
    """Проверка границ POU, управляющих конструкций и вызовов стенда."""
    source = {}
    for name, kind in (("FB_PID", "FUNCTION_BLOCK"), ("FB_ProcessModel", "FUNCTION_BLOCK"),
                       ("PLC_PRG", "PROGRAM")):
        body = (src / f"{name}.st").read_text(encoding="utf-8")
        body = re.sub(r"\(\*.*?\*\)", "", body, flags=re.S).strip()
        assert body.startswith(f"{kind} {name}\n") and body.endswith(f"END_{kind}"), name
        assert not re.search(r"\bEND_IF\b(?!\s*;)", body), name
        assert not re.search(r"\b(?:VAR_INST|METHOD|NAMESPACE|CLASS)\b|%[IQ]", body), name
        source[name] = body

    program = source["PLC_PRG"]
    calls = []
    for instance, pou in (("obj", "FB_ProcessModel"), ("pid", "FB_PID")):
        call = re.search(rf"\b{instance}\s*\((.*?)\)\s*;", program, re.S)
        assert call, instance
        declared_inputs = re.search(r"\bVAR_INPUT\b(.*?)\bEND_VAR\b", source[pou], re.S)[1]
        names = re.findall(r"(\w+)\s*:", declared_inputs)
        actual = re.findall(r"(\w+)\s*:=", call[1])
        assert sorted(actual) == sorted(names), (pou, names, actual)
        calls.append(call)
    assert calls[0].end() < calls[1].start()
    assert re.search(r"\bCV\s*:=\s*pid\.CV", calls[0][1])
    assert re.search(r"\bPV\s*:=\s*obj\.Y\s*;", program[calls[0].end():calls[1].start()])
    assert re.search(r"\bCVout\s*:=\s*pid\.CV\s*;", program[calls[1].end():])
    print("Структура трёх POU, завершения END_IF; и цепочка вызовов PLC_PRG: пройдены")


def random_inputs():
    rng = random.Random(20261211)
    for _ in range(20_000):
        lo = rng.choice([-100., -20., 0., 10.])
        hi = rng.choice([lo, 5., 30., 100.])
        pv = rng.uniform(-1., 3.)
        sp = rng.choice([0., pv, pv + 0.01, rng.uniform(-1., 3.)])
        yield dict(sp=sp, pv=pv,
                   kp=rng.choice([0., .5, 20., 50., -1.]),
                   ti=rng.choice([0., .1, 10.]), td=rng.choice([0., 1.]),
                   tf=rng.choice([0., .2]), cycle_time=rng.choice([.01, .1, .2]),
                   dead_band=rng.choice([0., .02, .5]), out_min=lo, out_max=hi,
                   manual_out=rng.choice([lo, hi, rng.uniform(-120., 120.)]),
                   reverse=rng.choice([False, True]), enable=rng.random() > .07,
                   reset=rng.random() < .05, auto_mode=rng.random() > .2)


def clamp(value, lo, hi):
    return max(lo, min(value, hi))


def check_invariants(p, previous, kw, real):
    lo, hi = real(kw["out_min"]), real(kw["out_max"])
    active, auto = kw["enable"] and not kw["reset"] and not p.Fault, kw["auto_mode"]
    if not active:
        expect = 16 if kw["enable"] and p.Fault else 0
        assert p.Status == expect and not p.Saturated and not p.InDeadBand, kw
        assert (p.CV, p.Error, p.ErrorPID, p.P, p.I, p.D) == (0.0,) * 6, kw
        return
    assert lo <= p.CV <= hi and p.Saturated == (p.CV in (lo, hi)), kw
    if not auto:
        assert p.Status == 1 and not p.InDeadBand, kw
        assert p.CV == clamp(real(kw["manual_out"]), lo, hi), kw
        assert (p.P, p.I, p.D, p.ErrorPID) == (0.0,) * 4, kw
        return
    db = real(kw["dead_band"])
    inside = db > 0 and abs(p.Error) <= db
    assert p.InDeadBand == inside and p.Status == (4 if p.Saturated else 3 if inside else 2), kw
    if inside:
        assert p.P == p.ErrorPID == 0.0, kw
    if kw["ti"] == 0:
        assert p.I == 0.0, kw
    if kw["td"] == 0:
        assert p.D == 0.0, kw

    cv_prev, i_prev, status_prev = previous
    if inside and status_prev in (2, 3, 4):
        assert p.CV == clamp(cv_prev, lo, hi), kw
        if kw["ti"] > 0:
            assert p.I == i_prev, kw
    if kw["ti"] > 0 and status_prev == 1:
        assert p.CV == clamp(cv_prev, lo, hi), kw


def compare(real, label):
    mirror, st = FB_PID(), STPID(real)
    max_error = 0.0
    for kw in random_inputs():
        previous = st.CV, st.I, st.Status
        st.update(**kw)
        check_invariants(st, previous, kw, real)
        if real is float:
            mirror.update(**kw)
            for output in outputs:
                expected, actual = getattr(mirror, output), getattr(st, output)
                assert expected == actual, (output, expected, actual, kw)
                max_error = max(max_error, abs(expected - actual))
    detail = f", совпадение {len(outputs)} выходов ST и Python, макс. разница {max_error}" if real is float else ""
    print(f"{label}: 20 000 случайных тактов ПИД, инварианты соблюдены{detail}")

    rng = random.Random(20261212)
    st_plant = STPlant(.05, 5., .1, 1.2, real=real)
    mirror_plant = FB_ProcessModel(.05, 5., .1, 1.2)
    for _ in range(2000):
        kw = dict(enable=rng.random() > .05, cv=rng.uniform(0, 100), disturb=rng.uniform(-1, 1))
        y = st_plant.update(**kw)
        # Квантование REAL32 заметно по сравнению с float64, даже при устойчивой модели.
        assert math.isclose(y, mirror_plant.update(**kw), abs_tol=0.0 if real is float else 4 * 2**-21,
                            rel_tol=0.0), (y, mirror_plant.Y, kw)
    print(f"{label}: 2 000 случайных тактов модели объекта, сравнение с Python пройдено")


def suite(real, label):
    print(f"\n{label}. Сценарии на исходниках ST")
    run_tests.FB_PID = partial(STPID, real)
    run_tests.FB_ProcessModel = partial(STPlant, real=real)
    h1, *_ = run_tests.run_suite()
    failures = [r["num"] for r in run_tests.results if not r["passed"]]
    print(f"{label}: {len(run_tests.results) - len(failures)}/{len(run_tests.results)}, отказы: {failures}")
    print(f"Тест 1: PV={h1[-1][1]:.12f}, |Error|={abs(h1[-1][5]):.12f}, InDeadBand={h1[-1][9]}")
    return bool(failures)


if __name__ == "__main__":
    validate_structure()
    compare(float, "float64")
    failed = suite(float, "float64")
    try:
        import numpy as np
    except ImportError:
        print("NumPy отсутствует. Прогон REAL32 пропущен.")
        raise SystemExit(2)
    print("\nREAL32 моделируется арифметикой NumPy с округлением; среда и процессор ПЛК могут отличаться.")
    compare(np.float32, "REAL32")
    failed |= suite(np.float32, "REAL32")
    raise SystemExit(failed)
