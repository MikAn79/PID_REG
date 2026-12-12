PROGRAM PLC_PRG
VAR
    valve : FB_ValveMotion;
    vessel : FB_LevelModel;
    inputs : FB_LevelInput;
    tuner : FB_AutoTune;
    regulator : FB_ValveReg;
    monitor : FB_TuneMonitor;

    (* Оператор и виртуальные разрешения *)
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

    ValvePosition : REAL;
    ModelPV : REAL;
    ValveFlow : REAL;
    NetFlow : REAL;
    SP : REAL;
    PV : REAL;
    Healthy : BOOL;
    EffectiveTi : REAL;
    UP : BOOL;
    Down : BOOL;
    ChannelMask : INT;
    PressureDrop : REAL;
END_VAR

(* Задвижка. Команды за предыдущие 100 мс *)
valve(
    More := UP,
    Less := Down,
    SetReference := InitModel,
    RefPosition := InitialOpening,
    RefOpeningFlank := TRUE,
    OpenTime := ModelOpenTime,
    CloseTime := ModelCloseTime,
    BacklashTicks := ModelBacklashTicks,
    CoastTicks := ModelCoastTicks
);
ValvePosition := valve.Position;

(* Положение, задержка расхода и уровень *)
vessel(
    Opening := ValvePosition,
    InitModel := InitModel,
    InitialLevel := InitialLevel,
    ValveAtDrain := ValveAtDrain,
    Disturb := Disturb,
    DelayTicks := ModelDelayTicks,
    FlowTau := ModelFlowTau
);
ModelPV := vessel.PV;
ValveFlow := vessel.ValveFlow;
NetFlow := vessel.NetFlow;

(* Уставка, датчик уровня и разрешения *)
inputs(
    SPRequest := SPRequest,
    ModelPV := ModelPV,
    TestPV := TestPV,
    UseTestPV := UseTestPV,
    ModelOpen := valve.LimitOpen,
    ModelClose := valve.LimitClose,
    Enable := Enable,
    Permit := Permit,
    LevelFault := LevelFault,
    DriveFault := DriveFault,
    Reset := Reset,
    InitModel := InitModel,
    LimitOpen := LimitOpen,
    LimitClose := LimitClose
);
SP := inputs.SP;
PV := inputs.PV;
Healthy := inputs.Healthy;

(* Автокоррекция Ti. Входы привода за предыдущий такт *)
tuner(
    TuneEnable := TuneEnable,
    TuneStart := TuneStart,
    TuneStop := TuneStop,
    TuneReset := TuneReset,
    Healthy := Healthy,
    Armed := regulator.Drive.Armed,
    AutoMode := AutoMode,
    SP := SP,
    PV := PV,
    Kp := Kp,
    Ti := Ti,
    Td := Td,
    DeadBand := DeadBand,
    Reverse := Reverse,
    Saturated := regulator.Control.Pid.Saturated
);
EffectiveTi := tuner.EffectiveTi;

(* Регулятор уровня. UP — открыть, Down — закрыть *)
regulator(
    Healthy := Healthy,
    Arm := Arm,
    AutoMode := AutoMode,
    SP := SP,
    PV := PV,
    Kp := Kp,
    Ti := EffectiveTi,
    Td := Td,
    Tf := Tf,
    DeadBand := DeadBand,
    Reverse := Reverse,
    ManualOut := ManualOut,
    SensorPosition := ValvePosition,
    UseSensor := UseSensor,
    SensorFault := SensorFault,
    ClearEstimate := InitModel,
    Anchor := Anchor,
    AnchorPosition := AnchorPosition,
    AnchorOpeningFlank := AnchorOpeningFlank,
    OpenTime := OpenTime,
    CloseTime := CloseTime,
    CompBacklash := CompBacklash,
    BacklashTicks := BacklashTicks,
    CoastTicks := CoastTicks,
    CompSettle := CompSettle,
    SettleTicks := SettleTicks,
    PositionTol := PositionTol,
    PulseSec := PulseSec,
    PauseTicks := PauseTicks,
    ReverseTicks := ReverseTicks,
    StartTicks := StartTicks,
    LimitOpen := inputs.EndOpen,
    LimitClose := inputs.EndClose
);
UP := regulator.UP;
Down := regulator.Down;

(* Диагностика измерений *)
monitor(
    FeedFlow := ValveFlow,
    UseFeedFlow := UseFeedFlow,
    FeedFlowValid := FeedFlowValid,
    FeedPressIn := SimFeedPressIn,
    UseFeedPressIn := UseFeedPressIn,
    FeedPressInValid := FeedPressInValid,
    FeedPressOut := SimFeedPressOut,
    UseFeedPressOut := UseFeedPressOut,
    FeedPressOutValid := FeedPressOutValid,
    SteamFlow := SimSteamFlow,
    UseSteamFlow := UseSteamFlow,
    SteamFlowValid := SteamFlowValid,
    SteamPress := SimSteamPress,
    UseSteamPress := UseSteamPress,
    SteamPressValid := SteamPressValid,
    StemPos := ValvePosition,
    UseStemPos := UseStemPos,
    StemPosValid := StemPosValid
);
ChannelMask := monitor.ChannelMask;
PressureDrop := monitor.PressureDrop;


END_PROGRAM
