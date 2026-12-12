PROGRAM PLC_PRG
VAR
    valve : FB_ValveMotion;
    vessel : FB_LevelModel;
    inputs : FB_LevelInput;
    adjust : FB_ValveAdjust;
    control : FB_LevelControl;
    drive : FB_ValvePulse;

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

    ValvePosition : REAL;
    ModelPV : REAL;
    ValveFlow : REAL;
    NetFlow : REAL;
    SP : REAL;
    PV : REAL;
    Healthy : BOOL;
    Position : REAL;
    PositionEstimated : BOOL;
    Settling : BOOL;
    CVout : REAL;
    Error : REAL;
    InDeadBand : BOOL;
    More : BOOL;
    Less : BOOL;
END_VAR

(* Задвижка. Команды за предыдущие 100 мс *)
valve(
    More := More,
    Less := Less,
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

(* Настройка привода. Люфт, выбег и выдержка отклика *)
adjust(
    More := More,
    Less := Less,
    SensorPosition := ValvePosition,
    UseSensor := UseSensor,
    SensorFault := SensorFault,
    Armed := drive.Armed,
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
    SettleTicks := SettleTicks
);
Position := adjust.Position;
PositionEstimated := adjust.PositionEstimated;
Settling := adjust.Settling;

(* ПИД. Уровень в мм, команда открытия в процентах *)
control(
    Healthy := Healthy,
    Armed := drive.Armed,
    AutoMode := AutoMode,
    SP := SP,
    PV := PV,
    Position := Position,
    ManualOut := ManualOut,
    Reverse := Reverse,
    Kp := Kp,
    Ti := Ti,
    Td := Td,
    Tf := Tf
);
CVout := control.CV;
Error := control.Error;
InDeadBand := control.InDeadBand;

(* Пускатели. Импульс и отдельные паузы *)
drive(
    Healthy := Healthy,
    Arm := Arm,
    PidFault := control.Fault,
    PositionValid := adjust.PositionValid,
    TuneFault := adjust.TuneFault,
    CV := CVout,
    Position := Position,
    PositionTol := PositionTol,
    LimitOpen := inputs.EndOpen,
    LimitClose := inputs.EndClose,
    PulseSec := PulseSec,
    PauseTicks := PauseTicks,
    ReverseTicks := ReverseTicks,
    StartTicks := StartTicks,
    CoastTicks := CoastTicks,
    Settling := Settling
);
More := drive.More;
Less := drive.Less;


END_PROGRAM
