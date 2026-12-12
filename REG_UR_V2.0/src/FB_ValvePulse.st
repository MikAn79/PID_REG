FUNCTION_BLOCK FB_ValvePulse
VAR_INPUT
    Healthy : BOOL;
    Arm : BOOL;                 (* новый фронт после остановки *)
    PidFault : BOOL;
    PositionValid : BOOL;
    TuneFault : BOOL;
    CV : REAL;
    Position : REAL;
    PositionTol : REAL := 0.5;
    LimitOpen : BOOL;
    LimitClose : BOOL;
    PulseSec : REAL := 0.3;
    PauseTicks : INT := 3;
    ReverseTicks : INT := 8;
    StartTicks : INT := 10;
    CoastTicks : INT;           (* минимальная пауза с учётом заданного выбега *)
    Settling : BOOL;
    InhibitMotion : BOOL;       (* пауза без снятия разрешения *)
END_VAR
VAR_OUTPUT
    More : BOOL;
    Less : BOOL;
    Armed : BOOL;
    PulseRejected : BOOL;
    PulseTicks : INT;
    PulseActualSec : REAL;
    PulseLeft : INT;
    OffTicks : INT;
    PulsesInDirection : DINT;
    ConfigFault : BOOL;
END_VAR
VAR
    PreviousArm : BOOL;
    ArmEdge : BOOL;
    Stopped : BOOL;
    Active : INT;
    LastDirection : INT;
    Demand : INT;
    DelaySame : INT;
    DelayReverse : INT;
    StartLeft : INT;
    WasArmed : BOOL;
END_VAR

ArmEdge := Arm AND NOT PreviousArm;
PreviousArm := Arm;
PulseRejected := NOT ((PulseSec >= 0.0) AND (PulseSec <= 10.0));
PulseTicks := 0;
IF NOT PulseRejected THEN
    PulseTicks := DINT_TO_INT(TRUNC(PulseSec * 10.0 + 0.5));
END_IF;
PulseActualSec := INT_TO_REAL(PulseTicks) * 0.1;

More := FALSE;
Less := FALSE;
ConfigFault := PulseRejected OR TuneFault
           OR NOT ((PositionTol >= 0.0) AND (PositionTol <= 100.0))
           OR (CoastTicks < 0) OR (CoastTicks > 50)
           OR (PauseTicks < 1) OR (PauseTicks > 600)
           OR (ReverseTicks < 1) OR (ReverseTicks > 600)
           OR (StartTicks < 1) OR (StartTicks > 600);
Stopped := NOT Healthy OR PidFault OR NOT PositionValid OR ConfigFault OR (PulseTicks = 0)
           OR (LimitOpen AND LimitClose);
IF Stopped THEN
    Armed := FALSE;
    Active := 0;
    LastDirection := 0;
    PulseLeft := 0;
    StartLeft := 0;
    OffTicks := 0;
    PulsesInDirection := 0;
    RETURN;
END_IF;
WasArmed := Armed;
IF ArmEdge THEN
    Armed := TRUE;
END_IF;
IF NOT Armed THEN
    RETURN;
END_IF;
IF NOT WasArmed THEN
    StartLeft := MAX(MAX(StartTicks, CoastTicks), MAX(PauseTicks, ReverseTicks));
END_IF;
IF StartLeft > 0 THEN
    StartLeft := StartLeft - 1;
    RETURN;
END_IF;

Demand := 0;
IF NOT InhibitMotion THEN
    IF (CV - Position > PositionTol) AND NOT LimitOpen THEN
        Demand := 1;
    ELSIF (Position - CV > PositionTol) AND NOT LimitClose THEN
        Demand := -1;
    END_IF;
END_IF;

IF Active <> 0 THEN
    IF (Demand = Active) AND (PulseLeft > 0) THEN
        More := Active = 1;
        Less := Active = -1;
        PulseLeft := PulseLeft - 1;
        RETURN;
    END_IF;
    Active := 0;
    PulseLeft := 0;
    OffTicks := 0;
    DelaySame := MAX(PauseTicks, CoastTicks);
    DelayReverse := MAX(ReverseTicks, CoastTicks);
END_IF;

IF (Demand <> 0) AND NOT Settling THEN
    IF (LastDirection = 0)
        OR ((Demand = LastDirection) AND (OffTicks >= DelaySame))
        OR ((Demand <> LastDirection) AND (OffTicks >= DelayReverse)) THEN
        IF Demand <> LastDirection THEN
            PulsesInDirection := 0;
        END_IF;
        IF PulsesInDirection < 2147483647 THEN
            PulsesInDirection := PulsesInDirection + 1;
        END_IF;
        Active := Demand;
        LastDirection := Demand;
        PulseLeft := PulseTicks - 1;
        OffTicks := 0;
        More := Active = 1;
        Less := Active = -1;
        RETURN;
    END_IF;
END_IF;
OffTicks := MIN(600, OffTicks + 1);

END_FUNCTION_BLOCK
