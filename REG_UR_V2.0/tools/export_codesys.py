"""Собирает оба варианта PLC_PRG из одних и тех же соединений."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADER = """(* @NESTEDCOMMENTS := 'Yes' *)
(* @PATH := '' *)
(* @OBJECTFLAGS := '0, 8' *)
(* @SYMFILEFLAGS := '2048' *)
"""
END_DECL = "(* @END_DECLARATION := '0' *)"

# Порядок входов и выходов проверяется по декларациям каждого блока.
NETWORKS = [
    ("Задвижка. Команды за предыдущие 100 мс", "FB_ValveMotion", "valve", """
        More=UP Less=Down SetReference=InitModel RefPosition=InitialOpening
        RefOpeningFlank=TRUE OpenTime=ModelOpenTime CloseTime=ModelCloseTime
        BacklashTicks=ModelBacklashTicks CoastTicks=ModelCoastTicks
        """, "Position=ValvePosition"),
    ("Положение, задержка расхода и уровень", "FB_LevelModel", "vessel", """
        Opening=ValvePosition InitModel=InitModel InitialLevel=InitialLevel
        ValveAtDrain=ValveAtDrain Disturb=Disturb DelayTicks=ModelDelayTicks FlowTau=ModelFlowTau
        """, "PV=ModelPV ValveFlow=ValveFlow NetFlow=NetFlow"),
    ("Уставка, датчик уровня и разрешения", "FB_LevelInput", "inputs", """
        SPRequest=SPRequest ModelPV=ModelPV TestPV=TestPV UseTestPV=UseTestPV
        ModelOpen=valve.LimitOpen ModelClose=valve.LimitClose Enable=Enable
        Permit=Permit LevelFault=LevelFault DriveFault=DriveFault Reset=Reset
        InitModel=InitModel LimitOpen=LimitOpen LimitClose=LimitClose
        """, "SP=SP PV=PV Healthy=Healthy"),
    ("Автокоррекция Ti. Входы привода за предыдущий такт", "FB_AutoTune", "tuner", """
        TuneEnable=TuneEnable TuneStart=TuneStart TuneStop=TuneStop TuneReset=TuneReset
        Healthy=Healthy Armed=regulator.Drive.Armed AutoMode=AutoMode SP=SP PV=PV
        Kp=Kp Ti=Ti Td=Td DeadBand=DeadBand Reverse=Reverse Saturated=regulator.Control.Pid.Saturated
        """, "EffectiveTi=EffectiveTi"),
    ("Регулятор уровня. UP — открыть, Down — закрыть", "FB_ValveReg", "regulator", """
        Healthy=Healthy Arm=Arm AutoMode=AutoMode SP=SP PV=PV Kp=Kp Ti=EffectiveTi Td=Td Tf=Tf
        DeadBand=DeadBand Reverse=Reverse ManualOut=ManualOut SensorPosition=ValvePosition
        UseSensor=UseSensor SensorFault=SensorFault ClearEstimate=InitModel
        Anchor=Anchor AnchorPosition=AnchorPosition AnchorOpeningFlank=AnchorOpeningFlank
        OpenTime=OpenTime CloseTime=CloseTime CompBacklash=CompBacklash
        BacklashTicks=BacklashTicks CoastTicks=CoastTicks CompSettle=CompSettle SettleTicks=SettleTicks
        PositionTol=PositionTol PulseSec=PulseSec PauseTicks=PauseTicks ReverseTicks=ReverseTicks
        StartTicks=StartTicks LimitOpen=inputs.EndOpen LimitClose=inputs.EndClose
        """, "UP=UP Down=Down"),
    ("Диагностика измерений", "FB_TuneMonitor", "monitor", """
        FeedFlow=ValveFlow UseFeedFlow=UseFeedFlow FeedFlowValid=FeedFlowValid
        FeedPressIn=SimFeedPressIn UseFeedPressIn=UseFeedPressIn FeedPressInValid=FeedPressInValid
        FeedPressOut=SimFeedPressOut UseFeedPressOut=UseFeedPressOut FeedPressOutValid=FeedPressOutValid
        SteamFlow=SimSteamFlow UseSteamFlow=UseSteamFlow SteamFlowValid=SteamFlowValid
        SteamPress=SimSteamPress UseSteamPress=UseSteamPress SteamPressValid=SteamPressValid
        StemPos=ValvePosition UseStemPos=UseStemPos StemPosValid=StemPosValid
        """, "ChannelMask=ChannelMask PressureDrop=PressureDrop"),
]

SETTINGS = """    (* Оператор и виртуальные разрешения *)
    SPRequest : REAL := 0.0;  (* мм *)
    Enable : BOOL := TRUE;
    Permit : BOOL := TRUE;
    Arm : BOOL;
    Reset : BOOL;
    AutoMode : BOOL := TRUE;
    ManualOut : REAL := 40.0;
    Reverse : BOOL;
    LevelFault : BOOL;
    DriveFault : BOOL;
    SensorFault : BOOL;
    LimitOpen : BOOL;
    LimitClose : BOOL;

    (* Настройка ПИД *)
    Kp : REAL := 0.8;   (* п.п. открытия на мм *)
    Ti : REAL := 30.0;  (* с *)
    Td : REAL := 0.0;
    Tf : REAL := 0.2;
    DeadBand : REAL := 5.0;  (* мм *)

    (* Команды и оценка движения привода *)
    PulseSec : REAL := 0.3;
    PauseTicks : INT := 3;
    ReverseTicks : INT := 8;
    StartTicks : INT := 10;
    PositionTol : REAL := 0.5;
    UseSensor : BOOL := TRUE;
    Anchor : BOOL;
    AnchorPosition : REAL := 40.0;
    AnchorOpeningFlank : BOOL := TRUE;
    OpenTime : REAL := 40.0;
    CloseTime : REAL := 45.0;
    CompBacklash : BOOL := TRUE;
    BacklashTicks : INT := 6;
    CoastTicks : INT := 2;
    CompSettle : BOOL := TRUE;
    SettleTicks : INT := 4;

    (* Модель объекта и проверка точек измерения *)
    InitModel : BOOL;
    InitialOpening : REAL := 40.0;
    InitialLevel : REAL := 0.0;
    ValveAtDrain : BOOL;
    Disturb : REAL;
    ModelOpenTime : REAL := 40.0;
    ModelCloseTime : REAL := 45.0;
    ModelBacklashTicks : INT := 6;
    ModelCoastTicks : INT := 2;
    ModelDelayTicks : INT := 20;
    ModelFlowTau : REAL := 3.0;
    UseTestPV : BOOL;
    TestPV : REAL;

    (* Отдельное разрешение и команды наладки *)
    TuneEnable : BOOL;
    TuneStart : BOOL;
    TuneStop : BOOL;
    TuneReset : BOOL;

    (* Дополнительные измерения только для наблюдения *)
    UseFeedFlow : BOOL;
    FeedFlowValid : BOOL;
    SimFeedPressIn : REAL;
    UseFeedPressIn : BOOL;
    FeedPressInValid : BOOL;
    SimFeedPressOut : REAL;
    UseFeedPressOut : BOOL;
    FeedPressOutValid : BOOL;
    SimSteamFlow : REAL;
    UseSteamFlow : BOOL;
    SteamFlowValid : BOOL;
    SimSteamPress : REAL;
    UseSteamPress : BOOL;
    SteamPressValid : BOOL;
    UseStemPos : BOOL;
    StemPosValid : BOOL;

"""


def pins(declaration, direction):
    match = re.search(rf"\bVAR_{direction}\b(.*?)\bEND_VAR\b", declaration, re.S)
    body = re.sub(r"\(\*.*?\*\)", "", match.group(1), flags=re.S)
    return dict(re.findall(r"(\w+)\s*:\s*(\w+)", body))


def connections(spec):
    return dict(pin.split("=") for pin in spec.split())


def output(target):
    return f"_OUTPUT\n_POSITIV\n_NO_SET\n{target}\n"


def fbd_network(note, block, instance, inputs, outputs):
    return (
        f"\n_NETWORK\n\n_COMMENT\n'{note}'\n_END_COMMENT\n_ASSIGN\n"
        f"_FUNCTIONBLOCK\n{instance}\n_BOX_EXPR : {len(inputs)}\n"
        + "".join(f"_OPERAND\n_EXPRESSION\n_POSITIV\n{value}\n" for value in inputs.values())
        + f"_EXPRESSION\n_POSITIV\n{block}\n_OUTPUTS : {len(outputs)-1}\n"
        + "".join(output(value or "_EMPTY") for value in outputs[1:])
        + "_EXPRESSION\n_POSITIV\n_OUTPUTS : 1\n"
        + output(outputs[0])
    )


def native_write(path, text):
    path.write_bytes(text.replace("\n", "\r\n").encode("cp1251"))


def generate():
    blocks = {}
    for path in sorted((ROOT / "src").glob("FB_*.st")):
        body = path.read_text()
        body = body[body.index("FUNCTION_BLOCK "):]
        end = body.rindex("END_VAR") + len("END_VAR")
        blocks[path.stem] = (body[:end], body[end:])
    declarations = "PROGRAM PLC_PRG\nVAR\n"
    for _, block, instance, _, _ in NETWORKS:
        declarations += f"    {instance} : {block};\n"
    declarations += "\n" + SETTINGS
    st = ""
    fbd = f"_FBD_BODY\n_NETWORKS : {len(NETWORKS)}"
    for note, block, instance, input_spec, output_spec in NETWORKS:
        block_decl, _ = blocks[block]
        inputs = connections(input_spec)
        outputs = connections(output_spec)
        input_names = list(pins(block_decl, "INPUT"))
        if list(inputs) != input_names:
            raise ValueError(f"{block}: {list(inputs)} != {input_names}")
        output_types = pins(block_decl, "OUTPUT")
        for pin, target in outputs.items():
            declarations += f"    {target} : {output_types[pin]};\n"
        st += f"(* {note} *)\n{instance}(\n"
        st += ",\n".join(f"    {pin} := {value}" for pin, value in inputs.items()) + "\n);\n"
        st += "".join(f"{target} := {instance}.{pin};\n" for pin, target in outputs.items()) + "\n"
        fbd += fbd_network(note, block, instance, inputs, [outputs.get(pin) for pin in output_types])
    declarations += "END_VAR\n"
    terminator = "\nEND_PROGRAM\n"
    (ROOT / "src/PLC_PRG.st").write_text(declarations + "\n" + st + terminator)
    objects = "\n\n".join(
        f"{HEADER}{decl}\n{END_DECL}{body}" for decl, body in blocks.values()
    )
    for variant, program in (("ST", st), ("FBD", fbd)):
        native_write(ROOT / f"codesys/REG_UR_{variant}.exp",
                     f"{objects}\n\n{HEADER}{declarations}{END_DECL}\n{program}{terminator}")

    for name, signals in {
        "REG_UR_Tune": """TuneEnable TuneStart TuneStop TuneReset Arm regulator.Drive.Armed
            Ti EffectiveTi tuner.Stage tuner.BaseCost tuner.WindowCost tuner.TrialTi
            SP PV UP Down ChannelMask PressureDrop
            UseFeedFlow FeedFlowValid monitor.FeedFlow UseFeedPressIn FeedPressInValid monitor.FeedPressIn UseFeedPressOut FeedPressOutValid monitor.FeedPressOut UseSteamFlow SteamFlowValid monitor.SteamFlow UseSteamPress SteamPressValid monitor.SteamPress UseStemPos StemPosValid monitor.StemPos""",
        "REG_UR_Level": """Arm regulator.Drive.Armed AutoMode SPRequest SP inputs.SPRejected PV
            regulator.Control.Error regulator.Control.InDeadBand regulator.Control.Pid.ErrorPID
            regulator.Control.Pid.I regulator.Control.CV ManualOut regulator.Adjust.Position ValvePosition
            ValveFlow NetFlow Disturb UP Down""",
        "REG_UR_Drive": """Arm regulator.Drive.Armed Enable Permit Reset LevelFault DriveFault SensorFault
            Healthy inputs.EndOpen inputs.EndClose UP Down regulator.Adjust.Position ValvePosition
            regulator.Adjust.PositionEstimated PulseSec regulator.Drive.PulseTicks regulator.Drive.PulseActualSec
            regulator.Drive.PulseRejected regulator.Drive.PulseLeft regulator.Drive.ConfigFault
            PauseTicks ReverseTicks StartTicks PositionTol regulator.Drive.PulsesInDirection CompBacklash
            BacklashTicks CoastTicks CompSettle SettleTicks regulator.Adjust.SettleLeft regulator.Adjust.TakeupLeft
            regulator.Adjust.PulsesToMotion UseSensor AnchorPosition AnchorOpeningFlank Anchor
            regulator.Adjust.PositionValid regulator.Adjust.TuneFault""",
    }.items():
        native_write(ROOT / f"codesys/{name}.wtc", "".join(f"PLC_PRG.{v}\n" for v in signals.split()))


if __name__ == "__main__":
    generate()
