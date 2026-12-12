FUNCTION_BLOCK FB_ValveReg
VAR_INPUT
    Healthy : BOOL;
    Arm : BOOL;
    AutoMode : BOOL := TRUE;
    SP : REAL;
    PV : REAL;
    Kp : REAL;
    Ti : REAL;
    Td : REAL;
    Tf : REAL;
    DeadBand : REAL;
    Reverse : BOOL;
    ManualOut : REAL;

    SensorPosition : REAL;
    UseSensor : BOOL := TRUE;
    SensorFault : BOOL;
    ClearEstimate : BOOL;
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

    PositionTol : REAL := 0.5;
    PulseSec : REAL := 0.3;
    PauseTicks : INT := 3;
    ReverseTicks : INT := 8;
    StartTicks : INT := 10;
    LimitOpen : BOOL;
    LimitClose : BOOL;
END_VAR
VAR_OUTPUT
    UP : BOOL;    (* Открыть *)
    Down : BOOL;  (* Закрыть *)
END_VAR
VAR
    Adjust : FB_ValveAdjust;
    Control : FB_PositionPID;
    Drive : FB_ValvePulse;
END_VAR

(* UP и Down на входе расчёта описывают истекшие 100 мс. *)
Adjust(More := UP, Less := Down, SensorPosition := SensorPosition,
       UseSensor := UseSensor, SensorFault := SensorFault, Armed := Drive.Armed,
       LimitOpen := LimitOpen, LimitClose := LimitClose,
       ClearEstimate := ClearEstimate, Anchor := Anchor, AnchorPosition := AnchorPosition,
       AnchorOpeningFlank := AnchorOpeningFlank, OpenTime := OpenTime, CloseTime := CloseTime,
       CompBacklash := CompBacklash, BacklashTicks := BacklashTicks, CoastTicks := CoastTicks,
       CompSettle := CompSettle, SettleTicks := SettleTicks);

Control(Healthy := Healthy, Armed := Drive.Armed, AutoMode := AutoMode, SP := SP, PV := PV,
        Position := Adjust.Position, ManualOut := ManualOut, Reverse := Reverse,
        Kp := Kp, Ti := Ti, Td := Td, Tf := Tf, DeadBand := DeadBand);

Drive(Healthy := Healthy, Arm := Arm, PidFault := Control.Fault,
      PositionValid := Adjust.PositionValid, TuneFault := Adjust.TuneFault,
      CV := Control.CV, Position := Adjust.Position, PositionTol := PositionTol,
      LimitOpen := LimitOpen, LimitClose := LimitClose, PulseSec := PulseSec,
      PauseTicks := PauseTicks, ReverseTicks := ReverseTicks, StartTicks := StartTicks,
      CoastTicks := CoastTicks, Settling := Adjust.Settling,
      InhibitMotion := AutoMode AND Control.InDeadBand);

UP := Drive.More;
Down := Drive.Less;

END_FUNCTION_BLOCK
