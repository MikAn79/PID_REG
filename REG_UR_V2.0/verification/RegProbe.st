PROGRAM RegProbe
VAR
    Sc : INT;                   (* 0..10 — сценарии замкнутого контура *)
    T : INT;
    K : INT;
    Done : BOOL;
    Failed : DINT;
    FirstReturn : ARRAY [0..10] OF INT;
    LastOutside : ARRAY [0..10] OF INT;
    Starts : ARRAY [0..10] OF INT;
    Cross : ARRAY [0..10] OF REAL;
    FinalPV : ARRAY [0..10] OF REAL;
    MaxError : ARRAY [0..10] OF REAL;
    WentOutside : BOOL;
    WasActive : BOOL;
    Active : BOOL;
    SignErr : REAL;
    Offset : INT;
    StoredCV : REAL;
    Tracking : BOOL;
    Unit : FB_ProbeChecks;
    EndStops : FB_ProbeEndStops;
    BandLevel : FB_ProbeDeadBand;
    BandPressure : FB_ProbeDeadBand;
    WireCase : INT;
    WireTick : INT;
    WireFailed : INT;
    WireChecked : INT;
    ManualClose : BOOL;
    DirectionObserved : BOOL;
    WasInClosedStartup : BOOL;
END_VAR

IF Done THEN
    RETURN;
END_IF;
FOR K := 1 TO 600 DO
    Unit();
    EndStops();
    BandLevel(PressureUnits := FALSE);
    BandPressure(PressureUnits := TRUE);
    IF WireCase < 14 THEN
        WireTick := WireTick + 1;
        ManualClose := (WireCase MOD 2) = 1;
        PLC_PRG.AutoMode := FALSE;
        PLC_PRG.CompSettle := FALSE;
        PLC_PRG.ManualOut := 90.0;
        IF ManualClose THEN
            PLC_PRG.ManualOut := 10.0;
        END_IF;
        PLC_PRG.InitModel := WireTick = 1;
        PLC_PRG.Arm := WireTick >= 2;
        PLC_PRG.Enable := NOT ((WireTick = 13) AND ((WireCase - WireCase MOD 2) / 2 = 0));
        PLC_PRG.Permit := NOT ((WireTick = 13) AND ((WireCase - WireCase MOD 2) / 2 = 1));
        PLC_PRG.Reset := (WireTick = 13) AND ((WireCase - WireCase MOD 2) / 2 = 2);
        PLC_PRG.LevelFault := (WireTick = 13) AND ((WireCase - WireCase MOD 2) / 2 = 3);
        PLC_PRG.DriveFault := (WireTick = 13) AND ((WireCase - WireCase MOD 2) / 2 = 4);
        PLC_PRG.SensorFault := (WireTick = 13) AND ((WireCase - WireCase MOD 2) / 2 = 5);
        PLC_PRG.LimitOpen := (WireTick = 13) AND ((WireCase - WireCase MOD 2) / 2 = 6) AND NOT ManualClose;
        PLC_PRG.LimitClose := (WireTick = 13) AND ((WireCase - WireCase MOD 2) / 2 = 6) AND ManualClose;
        PLC_PRG();
        IF WireTick = 12 THEN
            DirectionObserved := (PLC_PRG.UP = NOT ManualClose) AND (PLC_PRG.Down = ManualClose);
        ELSIF WireTick = 13 THEN
            IF NOT DirectionObserved OR PLC_PRG.UP OR PLC_PRG.Down THEN
                WireFailed := WireFailed + 1;
            END_IF;
            WireChecked := WireChecked + 1;
        ELSIF WireTick = 14 THEN
            WireCase := WireCase + 1;
            WireTick := 0;
        END_IF;
    ELSE
        T := T + 1;
        CASE T OF
            1:
                PLC_PRG.Arm := FALSE;
                PLC_PRG.InitModel := TRUE;
                PLC_PRG.InitialOpening := 40.0;
                PLC_PRG.InitialLevel := 0.0;
                PLC_PRG.Disturb := 0.0;
                PLC_PRG.SPRequest := 0.0;
                PLC_PRG.AutoMode := TRUE;
                PLC_PRG.ValveAtDrain := (Sc = 5) OR (Sc = 10);
                PLC_PRG.Reverse := PLC_PRG.ValveAtDrain;
                PLC_PRG.CompSettle := (Sc <> 0) AND (Sc <> 6) AND (Sc <> 8);
                PLC_PRG.UseSensor := (Sc <> 6) AND (Sc <> 7) AND (Sc <> 8) AND (Sc <> 9);
                PLC_PRG.CompBacklash := (Sc <> 6) AND (Sc <> 8);
                PLC_PRG.Anchor := FALSE;
                WentOutside := FALSE;
                WasActive := FALSE;
                Offset := 30;
                SignErr := -1.0;
                CASE Sc OF
                    2: PLC_PRG.InitialLevel := -60.0;
                    3: PLC_PRG.InitialLevel := 60.0; SignErr := 1.0;
                    4:
                        PLC_PRG.InitialOpening := 0.0;
                        PLC_PRG.AutoMode := FALSE;
                        PLC_PRG.ManualOut := 40.0;
                    5: PLC_PRG.InitialLevel := -60.0;
                    10: PLC_PRG.InitialLevel := 60.0; SignErr := 1.0;
                END_CASE;
            2:
                PLC_PRG.InitModel := FALSE;
                PLC_PRG.Arm := TRUE;
                PLC_PRG.Anchor := TRUE;
            3:
                PLC_PRG.Anchor := FALSE;
            30:
                CASE Sc OF
                    0, 1, 6, 7: PLC_PRG.Disturb := -1.2;
                    8, 9: PLC_PRG.Disturb := 1.2; SignErr := 1.0;
                END_CASE;
                IF Sc = 2 THEN
                    PLC_PRG.AutoMode := FALSE;
                    PLC_PRG.ManualOut := 40.0;
                END_IF;
            31:
                IF Sc = 2 THEN
                    PLC_PRG.AutoMode := TRUE;
                END_IF;
        END_CASE;

        IF (Sc = 4) AND (T > 2) AND (PLC_PRG.ValvePosition >= 39.5) THEN
            PLC_PRG.AutoMode := TRUE;
        END_IF;
        PLC_PRG();
        IF (Sc = 4) AND (T = 1) THEN
            WasInClosedStartup := PLC_PRG.ValvePosition = 0.0;
        END_IF;
        IF PLC_PRG.UP AND PLC_PRG.Down THEN
            Failed := Failed + 1;
        END_IF;
        IF (Sc = 2) AND (T = 30) THEN
            StoredCV := PLC_PRG.regulator.Control.CV;
        ELSIF (Sc = 2) AND (T = 31) THEN
            Tracking := PLC_PRG.regulator.Control.CV = StoredCV;
        END_IF;

        IF T >= Offset THEN
            MaxError[Sc] := MAX(MaxError[Sc], ABS(PLC_PRG.regulator.Control.Error));
            IF ABS(PLC_PRG.regulator.Control.Error) > 5.0 THEN
                WentOutside := TRUE;
                LastOutside[Sc] := T - Offset;
            ELSIF WentOutside AND (FirstReturn[Sc] = 0) THEN
                FirstReturn[Sc] := T - Offset;
            END_IF;
            IF WentOutside THEN
                Cross[Sc] := MAX(Cross[Sc], -SignErr * PLC_PRG.PV);
            END_IF;
            Active := PLC_PRG.UP OR PLC_PRG.Down;
            IF Active AND NOT WasActive THEN
                Starts[Sc] := Starts[Sc] + 1;
            END_IF;
            WasActive := Active;
        END_IF;
        IF T = 6030 THEN
            FinalPV[Sc] := PLC_PRG.PV;
            IF Sc = 10 THEN
                Done := TRUE;
                RETURN;
            END_IF;
            Sc := Sc + 1;
            T := 0;
        END_IF;
    END_IF;
END_FOR;

END_PROGRAM
