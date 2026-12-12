FUNCTION_BLOCK FB_ProbeEndStops
VAR_OUTPUT
    Checks : INT;
    Failures : INT;
    FailAt : INT;
    Done : BOOL;
    AtClose : REAL;
    AwayFromClose : REAL;
    AtOpen : REAL;
    AwayFromOpen : REAL;
    ConflictInvalid : BOOL;
    ResetRecovery : BOOL;
    FeedbackPreserved : BOOL;
    SwitchToEstimate : BOOL;
END_VAR
VAR
    Adjust : FB_ValveAdjust;
    Tick : INT;
    ExpectedPosition : REAL;
    ExpectedValid : BOOL;
    Passed : BOOL;
END_VAR

IF Done THEN
    RETURN;
END_IF;
Tick := Tick + 1;

Adjust(UseSensor := Tick = 15, SensorPosition := 72.0,
       More := (Tick >= 3) AND (Tick <= 7), Less := (Tick >= 8) AND (Tick <= 11),
       LimitClose := ((Tick >= 2) AND (Tick <= 5)) OR (Tick = 11) OR (Tick = 17),
       LimitOpen := ((Tick >= 7) AND (Tick <= 11)) OR ((Tick >= 13) AND (Tick <= 16)),
       ClearEstimate := Tick = 13, Anchor := Tick = 2, AnchorPosition := 37.0,
       OpenTime := 20.0, CloseTime := 20.0, BacklashTicks := 2, CoastTicks := 0,
       CompBacklash := TRUE, CompSettle := FALSE);

ExpectedValid := TRUE;
ExpectedPosition := 0.0;
CASE Tick OF
    1, 11, 12, 13: ExpectedValid := FALSE;
    5: ExpectedPosition := 0.5;
    6: ExpectedPosition := 1.0;
    7, 8, 9, 14, 16: ExpectedPosition := 100.0;
    10: ExpectedPosition := 99.5;
    15: ExpectedPosition := 72.0;
END_CASE;
Passed := (Adjust.PositionValid = ExpectedValid) AND (Adjust.PositionEstimated = (Tick <> 15));
IF ExpectedValid THEN
    Passed := Passed AND (Adjust.Position = ExpectedPosition);
END_IF;

CASE Tick OF
    2: AtClose := Adjust.Position;
    5: AwayFromClose := Adjust.Position;
    7: AtOpen := Adjust.Position;
    10: AwayFromOpen := Adjust.Position;
    11: ConflictInvalid := Passed;
    14: ResetRecovery := Passed;
    15: FeedbackPreserved := Passed;
    16: SwitchToEstimate := Passed;
END_CASE;
Checks := Checks + 1;
IF NOT Passed THEN
    Failures := Failures + 1;
    IF FailAt = 0 THEN
        FailAt := Tick;
    END_IF;
END_IF;
Done := Tick = 17;

END_FUNCTION_BLOCK
