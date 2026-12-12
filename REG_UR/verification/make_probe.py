"""Добавляет тестовый вызов в отдельную копию проекта. Рабочие проекты не изменяет."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from export_codesys import END_DECL, HEADER, ROOT, native_write

stage = Path(sys.argv[1])
variant = sys.argv[2]
program = (ROOT / f"codesys/REG_UR_{variant}.exp").read_text(encoding="cp1251")
program = program.replace("    (* Оператор и виртуальные разрешения *)",
                          "END_VAR\nVAR_INPUT\n    (* Оператор и виртуальные разрешения *)", 1)
program = program.replace("    ValvePosition : REAL;", "END_VAR\nVAR_OUTPUT\n    ValvePosition : REAL;", 1)
source = (ROOT / "verification/RegProbe.st").read_text()
source = source.replace("END_VAR", "END_VAR\n" + END_DECL, 1)
blocks = []
for filename in ("FB_ProbeChecks.st", "FB_ProbeDeadBand.st", "FB_ProbeEndStops.st"):
    block = (ROOT / "verification" / filename).read_text()
    last_var = block.rindex("END_VAR") + len("END_VAR")
    blocks.append(HEADER + block[:last_var] + "\n" + END_DECL + block[last_var:])

resource = """RESOURCE

TASK PID_100ms (PRIORITY := 1, INTERVAL := T#100ms);
RegProbe();
{Additional_info : 1,0,4294967295,0,1,4294967295}
END_TASK

END_RESOURCE
"""
native_write(stage / f"Probe-{variant}.exp", program + "\n" + HEADER + source + "\n" + "\n".join(blocks) + "\n" + resource)
native_write(
    stage / "probe.wtc",
    "".join(
        f"RegProbe.{signal}\n"
        for signal in ("Done", "Failed", "Tracking", "WireChecked", "WireFailed", "WasInClosedStartup", "Unit.Done", "Unit.Checks", "Unit.Failed", "Unit.FailAt",
                       *(f"{name}[{i}]" for name in ("FirstReturn", "LastOutside", "Starts", "Cross",
                                                     "FinalPV", "MaxError") for i in range(11)),
                       *(f"Unit.{name}[{i}]" for name in ("RunTicks", "ActualAfter", "EstOnAfter",
                                                         "EstOffAfter", "FlowAfter")
                         for i in range(4 if name == "RunTicks" else 6)),
                       *(f"Unit.{name}" for name in ("HeldCV", "HeldI", "BandError", "BandErrorPID",
                                                      "BandCV", "BandI", "BandDChanged")))
    ),
)
native_write(
    stage / "DeadBandProbe.wtc",
    "".join(
        f"RegProbe.{probe}.{signal}\n"
        for probe in ("BandLevel", "BandPressure")
        for signal in ("Done", "Checks", "Failures", "FailAt", "BeforeUP", "CutUP", "ResumedUP",
                       "BeforeDown", "CutDown", "ResumedDown", "ManualDown", "ReturnedAuto",
                       "HeldCV", "InBandCV", "HeldI", "InBandI")
    ),
)
native_write(
    stage / "EndStopsProbe.wtc",
    "".join(
        f"RegProbe.EndStops.{name}\n"
        for name in ("Done", "Checks", "Failures", "FailAt", "AtClose", "AwayFromClose", "AtOpen",
                     "AwayFromOpen", "ConflictInvalid", "ResetRecovery", "FeedbackPreserved", "SwitchToEstimate")
    ),
)
wpath = "Z:" + str(stage).replace("/", "\\")
native_write(
    stage / f"make-probe-{variant}.cmd",
    "\n".join([
        f"file open {wpath}\\Template.pro", "state offline", "replace yesall",
        f"project import {wpath}\\Probe-{variant}.exp", "project rebuild",
        f"file saveas {wpath}\\Probe-{variant}.pro", "file close", "",
    ]),
)
