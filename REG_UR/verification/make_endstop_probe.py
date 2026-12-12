"""Создаёт отдельные диагностические импорты FBD уровня и давления."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from export_codesys import HEADER, ROOT, native_write

RESOURCE = """RESOURCE

TASK PID_100ms (PRIORITY := 1, INTERVAL := T#100ms);
EndstopWireProbe();
{Additional_info : 1,0,4294967295,0,1,4294967295}
END_TASK

END_RESOURCE
"""


def generate(stage):
    stage.mkdir(parents=True, exist_ok=True)
    probe = Path(__file__).with_name("EndstopWireProbe.st").read_text(encoding="utf-8")
    for name, path, first_input, position in (
        ("Level", ROOT / "codesys/REG_UR_FBD.exp", "(* Оператор и виртуальные разрешения *)", "ValvePosition"),
        ("Pressure", ROOT.parent / "pressure-2out/PID_REG_2OUT_FBD.exp", "Enable : BOOL := TRUE;", "Position"),
    ):
        # Открываем диагностике доступ к переменным PLC_PRG только в копии.
        blocks, program = path.read_text(encoding="cp1251").rsplit("PROGRAM PLC_PRG", 1)
        for marker, section in ((first_input, "VAR_INPUT"), (position + " : REAL;", "VAR_OUTPUT")):
            line = "    " + marker + "\n"
            if program.count(line) != 1:
                raise ValueError(f"Проверьте декларацию {marker} в {path}")
            program = program.replace(line, f"END_VAR\n{section}\n" + line)
        test = probe.replace("PLC_PRG.ValvePosition", "PLC_PRG." + position)
        native_write(stage / f"EndWire{name}.exp",
                     blocks + "PROGRAM PLC_PRG" + program + "\n" + HEADER + test + "\n" + RESOURCE)

    signals = """Done T Stage UnknownStops BothOutputs ClosedReference OpeningSeen BeforeOpen AtOpen
                 OpenReference ClosingSeen BeforeClose AtClose ReturnedClosed NoManualAnchor"""
    native_write(stage / "EndstopWireProbe.wtc",
                 "".join(f"EndstopWireProbe.{signal}\n" for signal in signals.split()))


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
