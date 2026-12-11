FUNCTION_BLOCK FB_PositionModel

VAR_INPUT
    More       : BOOL; (* «Больше» за завершившийся такт *)
    Less       : BOOL; (* «Меньше» за завершившийся такт *)
    CycleTime  : REAL; (* Период задачи, с *)
    TravelTime : REAL; (* Время полного хода, с *)
END_VAR

VAR_OUTPUT
    Position : REAL := 24.0; (* Виртуальная позиция, % *)
END_VAR

VAR
    Step : REAL;
END_VAR

Step := 100.0 * CycleTime / TravelTime;
IF More THEN
    Position := Position + Step;
ELSIF Less THEN
    Position := Position - Step;
END_IF;

IF Position > 100.0 THEN
    Position := 100.0;
ELSIF Position < 0.0 THEN
    Position := 0.0;
END_IF;

END_FUNCTION_BLOCK
