FUNCTION_BLOCK FB_ValveMotion
VAR_INPUT
    More : BOOL;
    Less : BOOL;
    SetReference : BOOL;
    RefPosition : REAL := 40.0;
    RefOpeningFlank : BOOL := TRUE;
    OpenTime : REAL := 40.0;  (* с на полный ход *)
    CloseTime : REAL := 45.0;
    BacklashTicks : INT;     (* один такт = 0,1 с *)
    CoastTicks : INT;        (* выбег на половине скорости *)
END_VAR
VAR_OUTPUT
    Position : REAL := 40.0;
    LimitOpen : BOOL;
    LimitClose : BOOL;
    Moved : BOOL;
    Slack : INT;            (* 0 — упор люфта при закрытии *)
END_VAR
VAR
    FirstScan : BOOL := TRUE;
    Direction : INT;
    LastDirection : INT;
    CoastLeft : INT;
    Play : INT;
    StepPP : REAL;
    NextPosition : REAL;
END_VAR

Play := LIMIT(0, BacklashTicks, 100);
IF FirstScan OR SetReference THEN
    FirstScan := FALSE;
    Position := LIMIT(0.0, RefPosition, 100.0);
    Slack := 0;
    IF RefOpeningFlank THEN
        Slack := Play;
    END_IF;
    LastDirection := 0;
    CoastLeft := 0;
    Moved := FALSE;
ELSE
    Slack := LIMIT(0, Slack, Play);
    Direction := 0;
    StepPP := 0.0;
    IF More AND NOT Less THEN
        Direction := 1;
    ELSIF Less AND NOT More THEN
        Direction := -1;
    END_IF;
    IF Direction <> 0 THEN
        CoastLeft := 0;
        LastDirection := Direction;
        IF (Direction = 1) AND (Slack < Play) THEN
            Slack := Slack + 1;
        ELSIF (Direction = -1) AND (Slack > 0) THEN
            Slack := Slack - 1;
        ELSE
            (* Такт, завершивший выбор люфта, целиком ушёл на люфт. *)
            StepPP := 1.0;
            CoastLeft := LIMIT(0, CoastTicks, 50);
        END_IF;
    ELSIF CoastLeft > 0 THEN
        Direction := LastDirection;
        CoastLeft := CoastLeft - 1;
        StepPP := 0.5;
    END_IF;
    NextPosition := Position;
    IF Direction = 1 THEN
        NextPosition := MIN(100.0, Position + StepPP * 10.0 / MAX(OpenTime, 0.1));
    ELSIF Direction = -1 THEN
        NextPosition := MAX(0.0, Position - StepPP * 10.0 / MAX(CloseTime, 0.1));
    END_IF;
    Moved := NextPosition <> Position;
    Position := NextPosition;
END_IF;
LimitOpen := Position >= 100.0;
LimitClose := Position <= 0.0;

END_FUNCTION_BLOCK
