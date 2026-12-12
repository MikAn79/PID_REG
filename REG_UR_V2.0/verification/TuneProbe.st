PROGRAM TuneProbe
VAR
    Done : BOOL;
    Errors : INT;
    Trial : REAL;
    Kept : REAL;
    Restored : REAL;
    SawUp : BOOL;
    SawDown : BOOL;
    T : INT;
    K : INT;
    Sample : REAL;
    Tune : FB_AutoTune;
END_VAR
(* @END_DECLARATION := '0' *)
IF Done THEN
    RETURN;
END_IF;
FOR K := 1 TO 100 DO
    T := T + 1;
    Sample := 10.0 + INT_TO_REAL(T MOD 2);
    IF (T > 1200) AND (T <= 2400) THEN
        Sample := 0.0;
    END_IF;
    Tune(TuneEnable := T <> 3602, TuneStart := T = 1, TuneStop := FALSE,
         TuneReset := T = 3601, Healthy := TRUE, Armed := TRUE, AutoMode := TRUE,
         SP := 0.0, PV := Sample, Kp := 0.8, Ti := 30.0, Td := 0.0,
         DeadBand := 5.0, Reverse := FALSE, Saturated := FALSE);
    CASE T OF
        1200: Trial := Tune.EffectiveTi;
        2400: Kept := Tune.EffectiveTi;
        3600: Restored := Tune.EffectiveTi;
        3601:
            IF (Tune.Stage <> 0) OR (Tune.BaseCost <> 0.0) THEN
                Errors := Errors + 1;
            END_IF;
    END_CASE;
    PLC_PRG.Arm := TRUE;
    PLC_PRG.UseFeedFlow := T MOD 2 = 0;
    PLC_PRG.FeedFlowValid := TRUE;
    CASE T OF
        20: PLC_PRG.SPRequest := 50.0;
        500: PLC_PRG.SPRequest := -50.0;
        1000: PLC_PRG.SPRequest := -316.0;
    END_CASE;
    PLC_PRG();
    SawUp := SawUp OR PLC_PRG.UP;
    SawDown := SawDown OR PLC_PRG.Down;
    IF (PLC_PRG.UP AND PLC_PRG.Down)
        OR (PLC_PRG.EffectiveTi <> 30.0)
        OR ((T >= 500) AND (PLC_PRG.SP <> -50.0))
        OR ((T >= 20) AND (T < 500) AND (PLC_PRG.SP <> 50.0))
        OR ((PLC_PRG.ChannelMask = 1) <> PLC_PRG.UseFeedFlow) THEN
        Errors := Errors + 1;
    END_IF;
END_FOR;
Done := T >= 3700;
IF Done AND ((Trial <> 27.0) OR (Kept <> 27.0) OR (Restored <> 30.0)
             OR NOT SawUp OR NOT SawDown) THEN
    Errors := Errors + 1;
END_IF;

END_PROGRAM
