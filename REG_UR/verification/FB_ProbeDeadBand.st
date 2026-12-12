FUNCTION_BLOCK FB_ProbeDeadBand
VAR_INPUT
    PressureUnits : BOOL;
END_VAR
VAR_OUTPUT
    Done : BOOL;
    Checks : INT;
    FailAt : INT;
    Failures : INT;
    CutUP : BOOL;
    CutDown : BOOL;
    ResumedUP : BOOL;
    ResumedDown : BOOL;
    ManualDown : BOOL;
    ReturnedAuto : BOOL;
    HeldCV : REAL;
    HeldI : REAL;
    BeforeUP : BOOL;
    BeforeDown : BOOL;
    InBandCV : REAL;
    InBandI : REAL;
END_VAR
VAR
    Tick : INT;
    Border : REAL;
    PV : REAL;
    AutoMode : BOOL;
    ExpectedUP : BOOL;
    ExpectedDown : BOOL;
    ExpectedBand : BOOL;
    CheckOK : BOOL;
    BeforeCV : REAL;
    BeforeI : REAL;
    Controller : FB_ValveReg;
END_VAR

IF Done THEN
    RETURN;
END_IF;
Tick := Tick + 1;
Border := 5.0;
IF PressureUnits THEN
    Border := 0.02;
END_IF;
PV := -2.0 * Border;
AutoMode := TRUE;
ExpectedUP := FALSE;
ExpectedDown := FALSE;
ExpectedBand := FALSE;
CASE Tick OF
    6, 10:
        ExpectedUP := TRUE;
    7, 9:
        PV := -Border;
        ExpectedBand := TRUE;
    8:
        PV := 0.0;
        ExpectedBand := TRUE;
    11, 16, 18:
        PV := Border;
        ExpectedBand := TRUE;
    12, 13, 14:
        PV := 4.0 * Border;
    15, 19:
        PV := 4.0 * Border;
        ExpectedDown := TRUE;
    17, 21, 22, 23, 24:
        PV := 0.0;
        ExpectedBand := TRUE;
    20:
        PV := 0.0;
        AutoMode := FALSE;
        ExpectedDown := TRUE;
    25:
        PV := -6.0 * Border;
        ExpectedUP := TRUE;
END_CASE;

Controller(Healthy := TRUE, Arm := Tick >= 2, AutoMode := AutoMode, SP := 0.0, PV := PV,
           Kp := 10.0 / Border, Ti := 1.0, DeadBand := Border, ManualOut := 10.0,
           SensorPosition := 50.0, PulseSec := 2.0, PauseTicks := 3, ReverseTicks := 4,
           CoastTicks := 0, StartTicks := 1, CompSettle := FALSE);

CheckOK := (Controller.UP = ExpectedUP) AND (Controller.Down = ExpectedDown)
           AND (Controller.Control.InDeadBand = ExpectedBand);
IF Tick >= 2 THEN
    CheckOK := CheckOK AND Controller.Drive.Armed;
END_IF;
IF ExpectedBand THEN
    CheckOK := CheckOK AND (Controller.Control.CV = BeforeCV)
               AND (Controller.Control.Pid.I = BeforeI OR Tick = 21)
               AND (Controller.Control.Pid.ErrorPID = 0.0) AND (Controller.Drive.PulseLeft = 0);
END_IF;
CASE Tick OF
    6:
        BeforeUP := Controller.UP AND NOT Controller.Down;
        CheckOK := CheckOK AND (Controller.Control.CV > 50.5);
    7:
        CutUP := CheckOK AND BeforeUP;
        HeldCV := BeforeCV;
        HeldI := BeforeI;
        InBandCV := Controller.Control.CV;
        InBandI := Controller.Control.Pid.I;
    10:
        ResumedUP := CheckOK;
    15:
        BeforeDown := Controller.Down AND NOT Controller.UP;
        CheckOK := CheckOK AND (Controller.Control.CV < 49.5);
    16:
        CutDown := CheckOK AND BeforeDown;
    19:
        ResumedDown := CheckOK;
    20:
        ManualDown := CheckOK;
    21:
        ReturnedAuto := CheckOK;
END_CASE;
BeforeCV := Controller.Control.CV;
BeforeI := Controller.Control.Pid.I;
Checks := Checks + 1;
IF NOT CheckOK THEN
    Failures := Failures + 1;
    IF FailAt = 0 THEN
        FailAt := Tick;
    END_IF;
END_IF;
Done := Tick = 25;

END_FUNCTION_BLOCK
