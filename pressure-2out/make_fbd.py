"""Готовит импорт POU для CoDeSys 2.3."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HEADER = """(* @NESTEDCOMMENTS := 'Yes' *)
(* @PATH := '' *)
(* @OBJECTFLAGS := '0, 8' *)
(* @SYMFILEFLAGS := '2048' *)
"""
END_DECL = "(* @END_DECLARATION := '0' *)"

NETWORKS = (
    ("Выбор начального состояния и разрешение стенда", "Bench", "FB_PressureBench",
     "Enable Permit Reset PressureFault InitModel StartBelowSetpoint",
     "Healthy ModelEnable InitialOpening InitialPressure ActiveStartBelowSetpoint"),
    ("Модель задвижки. Команды за предыдущие 100 мс", "Valve", "FB_ValveMotion", """
        UP Down InitModel InitialOpening TRUE ModelOpenTime ModelCloseTime
        ModelBacklashTicks ModelCoastTicks
    """, "Position _EMPTY _EMPTY _EMPTY _EMPTY"),
    ("Модель давления по фактической позиции", "Plant", "FB_ProcessModel",
     "ModelEnable Position Disturb 0.05 5.0 0.1 InitialPressure", "PV"),
    ("Регулятор давления. UP — открыть, Down — закрыть", "Regulator", "FB_ValveReg", """
        Healthy Arm AutoMode SP PV Kp Ti Td Tf DeadBand Reverse ManualOut
        Position UseSensor SensorFault InitModel Anchor AnchorPosition AnchorOpeningFlank OpenTime CloseTime
        CompBacklash BacklashTicks CoastTicks CompSettle SettleTicks
        PositionTol PulseSec PauseTicks ReverseTicks StartTicks Valve.LimitOpen Valve.LimitClose
    """, "UP Down"),
)

DECLARATIONS = """PROGRAM PLC_PRG
VAR
    Bench : FB_PressureBench;
    Valve : FB_ValveMotion;
    Plant : FB_ProcessModel;
    Regulator : FB_ValveReg;

    Enable : BOOL := TRUE;
    Permit : BOOL := TRUE;
    Arm : BOOL;
    Reset : BOOL;
    PressureFault : BOOL;
    AutoMode : BOOL := TRUE;
    SP : REAL := 1.5;
    Kp : REAL := 20.0;
    Ti : REAL := 10.0;
    Td : REAL := 1.0;
    Tf : REAL := 0.2;
    DeadBand : REAL := 0.02;
    Reverse : BOOL;
    ManualOut : REAL := 30.0;
    UseSensor : BOOL := TRUE;
    SensorFault : BOOL;
    Anchor : BOOL;
    AnchorPosition : REAL := 30.0;
    AnchorOpeningFlank : BOOL := TRUE;
    OpenTime : REAL := 20.0;
    CloseTime : REAL := 20.0;
    CompBacklash : BOOL;
    BacklashTicks : INT;
    CoastTicks : INT;
    CompSettle : BOOL;
    SettleTicks : INT;
    PositionTol : REAL := 0.5;
    PulseSec : REAL := 0.3;
    PauseTicks : INT := 2;
    ReverseTicks : INT := 2;
    StartTicks : INT := 10;

    StartBelowSetpoint : BOOL;
    InitModel : BOOL;
    ActiveStartBelowSetpoint : BOOL;
    ModelEnable : BOOL;
    InitialOpening : REAL;
    InitialPressure : REAL;
    ModelOpenTime : REAL := 20.0;
    ModelCloseTime : REAL := 20.0;
    ModelBacklashTicks : INT;
    ModelCoastTicks : INT;
    Disturb : REAL;

    Position : REAL;
    PV : REAL;
    Healthy : BOOL;
    UP : BOOL;
    Down : BOOL;
END_VAR
"""

WATCH = """StartBelowSetpoint InitModel ActiveStartBelowSetpoint InitialOpening InitialPressure
Arm Regulator.Drive.Armed AutoMode SP PV Position Disturb UP Down Regulator.Control.Error
Regulator.Control.Pid.ErrorPID Regulator.Control.Pid.I Regulator.Control.Pid.D
Regulator.Control.InDeadBand Regulator.Control.CV ManualOut UseSensor
Valve.LimitOpen Valve.LimitClose Regulator.Adjust.Position Regulator.Adjust.PositionValid
Regulator.Adjust.PositionEstimated AnchorPosition AnchorOpeningFlank Anchor
PulseSec BacklashTicks CoastTicks CompBacklash CompSettle SettleTicks
Regulator.Adjust.PulsesToMotion Regulator.Drive.ConfigFault"""


def pack_st(path):
    src = path.read_text(encoding="utf-8")
    src = src[src.index("FUNCTION_BLOCK "):]
    at = src.rindex("END_VAR") + len("END_VAR")
    return HEADER + src[:at] + "\n" + END_DECL + src[at:]


def pin_count(st, direction):
    part = re.search(rf"\bVAR_{direction}\b(.*?)\bEND_VAR\b", st, re.S)[1]
    declarations = re.sub(r"\(\*.*?\*\)", "", part, flags=re.S)
    return len(re.findall(r"^\s*\w+\s*:", declarations, re.M))


def wire_output(name):
    return f"_OUTPUT\n_POSITIV\n_NO_SET\n{name}\n"


def build_network(note, instance, fb, args, outs):
    inputs, outputs = args.split(), outs.split()
    block = BLOCKS[fb]
    if (len(inputs), len(outputs)) != (pin_count(block, "INPUT"), pin_count(block, "OUTPUT")):
        raise ValueError(f"Неверное число соединений {fb}")
    return (
        f"\n_NETWORK\n\n_COMMENT\n'{note}'\n_END_COMMENT\n_ASSIGN\n_FUNCTIONBLOCK\n{instance}\n"
        f"_BOX_EXPR : {len(inputs)}\n"
        + "".join(f"_OPERAND\n_EXPRESSION\n_POSITIV\n{x}\n" for x in inputs)
        + f"_EXPRESSION\n_POSITIV\n{fb}\n_OUTPUTS : {len(outputs) - 1}\n"
        + "".join(wire_output(y) for y in outputs[1:])
        + "_EXPRESSION\n_POSITIV\n_OUTPUTS : 1\n"
        + wire_output(outputs[0])
    )


def native_write(path, content):
    path.write_bytes(content.replace("\n", "\r\n").encode("cp1251"))


paths = [ROOT.parent / name for name in ("FB_PID.st", "FB_ProcessModel.st")]
paths.extend(sorted((ROOT / "src").glob("*.st")))
BLOCKS = {path.stem: pack_st(path) for path in paths}

if __name__ == "__main__":
    fbd = f"_FBD_BODY\n_NETWORKS : {len(NETWORKS)}" + "".join(build_network(*net) for net in NETWORKS)
    native_write(ROOT / "PID_REG_2OUT_FBD.exp", "\n\n".join(BLOCKS.values())
                 + "\n\n" + HEADER + DECLARATIONS + END_DECL + "\n" + fbd + "\nEND_PROGRAM\n")
    native_write(ROOT / "PID_REG_2OUT.wtc", "".join(f"PLC_PRG.{name}\n" for name in WATCH.split()))
