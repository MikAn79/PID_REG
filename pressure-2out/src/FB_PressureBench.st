FUNCTION_BLOCK FB_PressureBench
VAR_INPUT
    Enable : BOOL;
    Permit : BOOL;
    Reset : BOOL;
    PressureFault : BOOL;
    InitModel : BOOL;
    StartBelowSetpoint : BOOL;
END_VAR
VAR_OUTPUT
    Healthy : BOOL;
    ModelEnable : BOOL;
    InitialOpening : REAL;
    InitialPressure : REAL;
    ActiveStartBelowSetpoint : BOOL;
END_VAR
VAR
    FirstScan : BOOL := TRUE;
END_VAR

(* Выбор сценария применяется при запуске или инициализации модели. *)
IF FirstScan OR InitModel THEN
    FirstScan := FALSE;
    ActiveStartBelowSetpoint := StartBelowSetpoint;
    IF ActiveStartBelowSetpoint THEN
        InitialOpening := 24.0;
        InitialPressure := 1.2;
    ELSE
        InitialOpening := 30.0;
        InitialPressure := 1.5;
    END_IF;
END_IF;

ModelEnable := NOT InitModel;
Healthy := Enable AND Permit AND NOT (Reset OR PressureFault OR InitModel);

END_FUNCTION_BLOCK
