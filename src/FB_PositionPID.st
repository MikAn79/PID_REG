FUNCTION_BLOCK FB_PositionPID
VAR_INPUT
    Healthy : BOOL;
    Armed : BOOL;
    AutoMode : BOOL;
    SP : REAL;
    PV : REAL;
    Position : REAL;
    ManualOut : REAL;
    Reverse : BOOL;
    Kp : REAL;
    Ti : REAL;
    Td : REAL;
    Tf : REAL;
    DeadBand : REAL := 5.0;
END_VAR
VAR_OUTPUT
    CV : REAL;
    Error : REAL;           (* SP - PV, в единицах измерения PV *)
    InDeadBand : BOOL;
    Fault : BOOL;
END_VAR
VAR
    Pid : FB_PID;
    Ready : BOOL;
    WasReady : BOOL;
    RequestedAuto : BOOL;
    HandCV : REAL;
END_VAR

Ready := Healthy AND Armed;
RequestedAuto := AutoMode;
HandCV := ManualOut;
IF Ready AND NOT WasReady AND AutoMode THEN
    (* После разрешения автоматики сначала привязываем CV к позиции. *)
    RequestedAuto := FALSE;
    HandCV := Position;
END_IF;
Pid(Enable := Ready, AutoMode := RequestedAuto, Reset := FALSE, SP := SP, PV := PV,
    Kp := Kp, Ti := Ti, Td := Td, Tf := Tf, CycleTime := 0.1, DeadBand := DeadBand,
    OutMin := 0.0, OutMax := 100.0, ManualOut := HandCV, Reverse := Reverse);
WasReady := Ready AND NOT Pid.Fault;
CV := Pid.CV;
Error := SP - PV;
InDeadBand := Pid.InDeadBand;
Fault := Pid.Fault;

END_FUNCTION_BLOCK
