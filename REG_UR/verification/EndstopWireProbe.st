PROGRAM EndstopWireProbe
VAR
    T : INT;
    K : INT;
    Stage : INT;
    Done : BOOL;
    UnknownStops : BOOL := TRUE;
    BothOutputs : BOOL;
    ClosedReference : BOOL;
    OpenReference : BOOL;
    ReturnedClosed : BOOL;
    OpeningSeen : BOOL;
    ClosingSeen : BOOL;
    BeforeOpen : REAL;
    AtOpen : REAL;
    BeforeClose : REAL;
    AtClose : REAL;
    NoManualAnchor : BOOL := TRUE;
END_VAR
(* @END_DECLARATION := '0' *)

IF Done THEN
    RETURN;
END_IF;
FOR K := 1 TO 100 DO
    T := T + 1;
    CASE T OF
        1:
            PLC_PRG.InitModel := TRUE;
            PLC_PRG.AutoMode := FALSE;
            PLC_PRG.UseSensor := FALSE;
            PLC_PRG.PulseSec := 2.0;
            PLC_PRG.PositionTol := 0.0;
            PLC_PRG.ManualOut := 0.0;
            PLC_PRG.ModelOpenTime := 20.0;
            PLC_PRG.ModelCloseTime := 20.0;
            PLC_PRG.ModelBacklashTicks := 0;
            PLC_PRG.ModelCoastTicks := 0;
            PLC_PRG.OpenTime := 25.0;
            PLC_PRG.CloseTime := 25.0;
            PLC_PRG.BacklashTicks := 0;
            PLC_PRG.CoastTicks := 0;
            PLC_PRG.CompSettle := FALSE;
        2: PLC_PRG.InitModel := FALSE;
        3: PLC_PRG.Arm := TRUE;
        19:
            PLC_PRG.UseSensor := TRUE;
            PLC_PRG.Arm := FALSE;
        20: PLC_PRG.Arm := TRUE;
    END_CASE;
    IF Stage = 1 THEN
        PLC_PRG.UseSensor := FALSE;
        PLC_PRG.SensorFault := TRUE;
        PLC_PRG.ManualOut := 100.0;
    ELSIF Stage = 3 THEN
        PLC_PRG.ManualOut := 0.0;
        Stage := 4;
    END_IF;

    PLC_PRG();
    BothOutputs := BothOutputs OR (PLC_PRG.UP AND PLC_PRG.Down);
    NoManualAnchor := NoManualAnchor AND NOT PLC_PRG.Anchor;
    IF (T >= 3) AND (T <= 18) THEN
        UnknownStops := UnknownStops AND NOT (PLC_PRG.UP OR PLC_PRG.Down OR PLC_PRG.Regulator.Adjust.PositionValid);
    END_IF;

    CASE Stage OF
        0:
            IF (T >= 25) AND (PLC_PRG.ValvePosition = 0.0) THEN
                Stage := 1;
            END_IF;
        1:
            ClosedReference := PLC_PRG.Regulator.Adjust.PositionEstimated
                               AND PLC_PRG.Regulator.Adjust.PositionValid
                               AND (PLC_PRG.Regulator.Adjust.Position = 0.0);
            Stage := 2;
        2:
            OpeningSeen := OpeningSeen OR PLC_PRG.UP;
            IF PLC_PRG.ValvePosition < 100.0 THEN
                BeforeOpen := PLC_PRG.Regulator.Adjust.Position;
            ELSE
                AtOpen := PLC_PRG.Regulator.Adjust.Position;
                OpenReference := PLC_PRG.Regulator.Adjust.PositionEstimated AND PLC_PRG.Regulator.Adjust.PositionValid
                                 AND (AtOpen = 100.0) AND (BeforeOpen < 95.0)
                                 AND NOT PLC_PRG.UP;
                Stage := 3;
            END_IF;
        4:
            ClosingSeen := ClosingSeen OR PLC_PRG.Down;
            IF PLC_PRG.ValvePosition > 0.0 THEN
                BeforeClose := PLC_PRG.Regulator.Adjust.Position;
            ELSE
                AtClose := PLC_PRG.Regulator.Adjust.Position;
                ReturnedClosed := PLC_PRG.Regulator.Adjust.PositionEstimated AND PLC_PRG.Regulator.Adjust.PositionValid
                                  AND (AtClose = 0.0) AND (BeforeClose > 5.0)
                                  AND NOT PLC_PRG.Down;
                Done := TRUE;
                RETURN;
            END_IF;
    END_CASE;
    IF T = 1500 THEN
        Done := TRUE;
        RETURN;
    END_IF;
END_FOR;

END_PROGRAM
