FUNCTION_BLOCK FB_AutoTune
VAR_INPUT
    TuneEnable : BOOL;
    TuneStart : BOOL;
    TuneStop : BOOL;
    TuneReset : BOOL;
    Healthy : BOOL;
    Armed : BOOL;
    AutoMode : BOOL;
    SP : REAL;
    PV : REAL;
    Kp : REAL;
    Ti : REAL;
    Td : REAL;
    DeadBand : REAL;
    Reverse : BOOL;
    Saturated : BOOL;
END_VAR
VAR_OUTPUT
    EffectiveTi : REAL;
    Stage : INT; (* 0 ожидание, 1 база, 2 проба, 3 удержание, 4 откат *)
    BaseCost : REAL;
    WindowCost : REAL;
    TrialTi : REAL;
END_VAR
VAR
    LastStart : BOOL;
    Edge : BOOL;
    Ready : BOOL;
    SavedSP : REAL;
    SavedTi : REAL;
    SavedKp : REAL;
    SavedBand : REAL;
    SavedReverse : BOOL;
    Ticks : INT;
    Excess : REAL;
    Total : REAL;
    Crossings : INT;
    Side : INT;
    LastSide : INT;
    Blocked : BOOL;
    HasResponse : BOOL;
    LastPV : REAL;
END_VAR

(* Стенд 100 мс. Штатный Ti всегда имеет приоритет при отмене. *)
EffectiveTi := Ti;
Edge := TuneStart AND NOT LastStart;
LastStart := TuneStart;
Ready := TuneEnable AND NOT TuneStop AND Healthy AND Armed AND AutoMode
         AND (Kp > 0.0) AND (Ti >= 1.0) AND (Ti <= 3600.0) AND (Td = 0.0)
         AND (DeadBand >= 0.0);
IF TuneReset THEN
    Stage := 0;
    BaseCost := 0.0;
    WindowCost := 0.0;
    TrialTi := 0.0;
    Ticks := 0;
    Total := 0.0;
    Crossings := 0;
    LastSide := 0;
    Blocked := FALSE;
    HasResponse := FALSE;
    RETURN;
END_IF;
IF NOT Ready THEN
    Stage := 0;
    RETURN;
END_IF;

IF Edge AND ((Stage = 0) OR (Stage = 4)) THEN
    SavedSP := SP;
    SavedTi := Ti;
    SavedKp := Kp;
    SavedBand := DeadBand;
    SavedReverse := Reverse;
    TrialTi := Ti;
    Stage := 1;
    BaseCost := 0.0;
    WindowCost := 0.0;
    Ticks := 0;
    Total := 0.0;
    Crossings := 0;
    LastSide := 0;
    Blocked := FALSE;
    HasResponse := FALSE;
    LastPV := PV;
END_IF;
IF (Stage < 1) OR (Stage > 3) THEN
    RETURN;
END_IF;
IF (SavedSP <> SP) OR (SavedTi <> Ti) OR (SavedKp <> Kp)
   OR (SavedBand <> DeadBand) OR (SavedReverse <> Reverse) THEN
    Stage := 4;
    RETURN;
END_IF;

(* Оцениваем средний выход за полосу. Смена стороны учитывается за пределами зоны. *)
Excess := MAX(0.0, ABS(SP - PV) - DeadBand);
IF Excess > 0.0 THEN
    Side := 1;
    IF PV > SP THEN
        Side := -1;
    END_IF;
    IF (LastSide <> 0) AND (LastSide <> Side) THEN
        Crossings := Crossings + 1;
    END_IF;
    LastSide := Side;
END_IF;
HasResponse := HasResponse OR (ABS(PV - LastPV) > 0.1);
Blocked := Blocked OR Saturated;
Total := Total + Excess;
Ticks := Ticks + 1;

(* Окно 120 с. Один пробный шаг, затем только контроль и откат. *)
IF Ticks >= 1200 THEN
    WindowCost := Total / 1200.0;
    IF Stage = 1 THEN
        IF NOT Blocked AND HasResponse AND (WindowCost > 0.5) THEN
            BaseCost := WindowCost;
            IF Crossings >= 2 THEN
                TrialTi := MIN(3600.0, Ti * 1.1);
            ELSE
                TrialTi := MAX(1.0, Ti * 0.9);
            END_IF;
            IF TrialTi <> Ti THEN
                Stage := 2;
            END_IF;
        END_IF;
    ELSIF Blocked OR (WindowCost >= BaseCost * 0.95)
          OR ((WindowCost > 0.0) AND NOT HasResponse) THEN
        Stage := 4;
    ELSE
        Stage := 3;
    END_IF;
    Ticks := 0;
    Total := 0.0;
    Crossings := 0;
    LastSide := 0;
    Blocked := FALSE;
    HasResponse := FALSE;
    LastPV := PV;
END_IF;
IF (Stage = 2) OR (Stage = 3) THEN
    EffectiveTi := TrialTi;
END_IF;

END_FUNCTION_BLOCK
