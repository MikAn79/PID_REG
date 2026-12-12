FUNCTION_BLOCK FB_PressurePermit
VAR_INPUT
    Enable : BOOL;
    Permit : BOOL;
    Reset : BOOL;
    PressureFault : BOOL;
    InitModel : BOOL;
END_VAR
VAR_OUTPUT
    Healthy : BOOL;
END_VAR

Healthy := Enable AND Permit AND NOT (Reset OR PressureFault OR InitModel);

END_FUNCTION_BLOCK
