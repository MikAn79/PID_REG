FUNCTION_BLOCK FB_LevelInput
VAR_INPUT
    SPRequest : REAL;
    ModelPV : REAL;
    TestPV : REAL;
    UseTestPV : BOOL;
    ModelOpen : BOOL;
    ModelClose : BOOL;
    Enable : BOOL;
    Permit : BOOL;
    LevelFault : BOOL;
    DriveFault : BOOL;
    Reset : BOOL;
    InitModel : BOOL;
    LimitOpen : BOOL;
    LimitClose : BOOL;
END_VAR
VAR_OUTPUT
    SP : REAL;
    PV : REAL;
    EndOpen : BOOL;
    EndClose : BOOL;
    SPRejected : BOOL;
    Healthy : BOOL;
END_VAR

SPRejected := NOT ((SPRequest >= -315.0) AND (SPRequest <= 315.0));
IF NOT SPRejected THEN
    SP := SPRequest;
END_IF;
PV := ModelPV;
IF UseTestPV THEN
    PV := TestPV;
END_IF;
EndOpen := ModelOpen OR LimitOpen;
EndClose := ModelClose OR LimitClose;
Healthy := Enable AND Permit AND NOT (Reset OR InitModel OR LevelFault OR DriveFault)
           AND NOT (EndOpen AND EndClose)
           AND (PV >= -315.0) AND (PV <= 315.0);

END_FUNCTION_BLOCK
