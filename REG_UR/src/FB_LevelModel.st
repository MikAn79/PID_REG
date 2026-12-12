FUNCTION_BLOCK FB_LevelModel
VAR_INPUT
    Opening : REAL;
    InitModel : BOOL;
    InitialLevel : REAL;
    ValveAtDrain : BOOL;
    Disturb : REAL;         (* добавка к притоку, мм/с *)
    DelayTicks : INT := 20;
    FlowTau : REAL := 3.0;  (* с *)
END_VAR
VAR_OUTPUT
    PV : REAL;
    ValveFlow : REAL;      (* расход в пересчёте на скорость уровня, мм/с *)
    NetFlow : REAL;
END_VAR
VAR
    Buffer : ARRAY [0..300] OF REAL;
    Head : INT;
    Index : INT;
    K : INT;
    TargetFlow : REAL;
    FirstScan : BOOL := TRUE;
    InitSample : BOOL;
END_VAR

TargetFlow := 0.1 * Opening;
InitSample := FirstScan OR InitModel;
IF InitSample THEN
    FirstScan := FALSE;
    PV := LIMIT(-315.0, InitialLevel, 315.0);
    Head := 0;
    ValveFlow := TargetFlow;
    FOR K := 0 TO 300 DO
        Buffer[K] := TargetFlow;
    END_FOR;
ELSE
    Buffer[Head] := TargetFlow;
    Index := Head - LIMIT(0, DelayTicks, 300);
    IF Index < 0 THEN
        Index := Index + 301;
    END_IF;
    ValveFlow := ValveFlow + (Buffer[Index] - ValveFlow) * (0.1 / (0.1 + MAX(0.0, FlowTau)));
    Head := Head + 1;
    IF Head > 300 THEN
        Head := 0;
    END_IF;
END_IF;

IF ValveAtDrain THEN
    NetFlow := 4.0 + Disturb - ValveFlow;
ELSE
    NetFlow := ValveFlow + Disturb - 4.0;
END_IF;
IF NOT InitSample THEN
    PV := LIMIT(-315.0, PV + 0.1 * NetFlow, 315.0);
END_IF;

END_FUNCTION_BLOCK
