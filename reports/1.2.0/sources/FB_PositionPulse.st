FUNCTION_BLOCK FB_PositionPulse

VAR_INPUT
    Enable       : BOOL; (* Разрешение движения *)
    Reset        : BOOL; (* Сброс по уровню *)
    Fault        : BOOL; (* Внешняя неисправность, на стенде от FB_PID *)
    SetPosition  : REAL; (* Задание, ограничивается шкалой 0...100 % *)
    Position     : REAL; (* Фактическая позиция, % *)
    PositionTol  : REAL; (* Полудопуск по позиции, процентные пункты *)
    PulseTicks   : UINT; (* Максимальная длительность импульса в тактах, от 1 *)
    PauseTicks   : UINT; (* Пауза после импульса в тактах, от 1 *)
END_VAR

VAR_OUTPUT
    More       : BOOL; (* Увеличить позицию *)
    Less       : BOOL; (* Уменьшить позицию *)
    ParamFault : BOOL; (* Недопустимая длительность, пауза или допуск *)
END_VAR

VAR
    Target          : REAL;
    PositionError   : REAL;
    RequestedDir    : INT; (* 1 — Больше, -1 — Меньше, 0 — стоп *)
    ActiveDir       : INT;
    PulseLeft       : UINT;
    PauseLeft       : UINT;
END_VAR

More := FALSE;
Less := FALSE;
ParamFault := (PulseTicks = 0) OR (PauseTicks = 0)
           OR (PositionTol < 0.0) OR (PositionTol > 100.0);

IF (NOT Enable) OR Reset OR Fault OR ParamFault THEN
    ActiveDir := 0;
    PulseLeft := 0;
    PauseLeft := 0;
    RETURN;
END_IF;

Target := SetPosition;
IF Target > 100.0 THEN
    Target := 100.0;
ELSIF Target < 0.0 THEN
    Target := 0.0;
END_IF;

PositionError := Target - Position;
RequestedDir := 0;
IF (PositionError > PositionTol) AND (Position < 100.0) THEN
    RequestedDir := 1;
ELSIF (PositionError < -PositionTol) AND (Position > 0.0) THEN
    RequestedDir := -1;
END_IF;

(* Исчерпание времени, допуск, граница и смена направления
   прекращают текущий импульс. Этот такт — первый такт паузы. *)
IF (ActiveDir <> 0) AND ((PulseLeft = 0) OR (RequestedDir <> ActiveDir)) THEN
    ActiveDir := 0;
    PulseLeft := 0;
    PauseLeft := PauseTicks;
END_IF;

IF PauseLeft > 0 THEN
    PauseLeft := PauseLeft - 1;
    RETURN;
END_IF;

IF ActiveDir = 0 THEN
    IF RequestedDir = 0 THEN
        RETURN;
    END_IF;
    ActiveDir := RequestedDir;
    PulseLeft := PulseTicks;
END_IF;

More := ActiveDir = 1;
Less := ActiveDir = -1;
PulseLeft := PulseLeft - 1;

END_FUNCTION_BLOCK
