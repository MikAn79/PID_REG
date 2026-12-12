"""Подготовить диагностический импорт и список наблюдения для модели V2."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from export_codesys import HEADER, ROOT, native_write
from make_endstop_probe import RESOURCE

stage = ROOT / ".local"
stage.mkdir(exist_ok=True)
probe = Path(__file__).with_name("TuneProbe.st").read_text(encoding="utf-8")
for variant in ("ST", "FBD"):
    text = (ROOT / f"codesys/REG_UR_{variant}.exp").read_text(encoding="cp1251")
    blocks, program = text.rsplit("PROGRAM PLC_PRG", 1)
    program = program.replace("    (* Оператор", "END_VAR\nVAR_INPUT\n    (* Оператор", 1)
    program = program.replace("    ValvePosition : REAL;", "END_VAR\nVAR_OUTPUT\n    ValvePosition : REAL;", 1)
    native_write(stage / f"Tune{variant}.exp", blocks + "PROGRAM PLC_PRG" + program +
                 "\n" + HEADER + probe + "\n" + RESOURCE.replace("EndstopWireProbe", "TuneProbe"))

signals = "Done Errors Trial Kept Restored SawUp SawDown T"
native_write(stage / "Tune.wtc", "".join("TuneProbe." + name + "\n" for name in signals.split()))
