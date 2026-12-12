FUNCTION_BLOCK FB_ProbeChecks
VAR_OUTPUT
    Checks : INT;
    Failed : INT;
    FailAt : INT;
    Done : BOOL;
    RunTicks : ARRAY [0..3] OF INT;
    ActualAfter : ARRAY [0..5] OF REAL;
    EstOnAfter : ARRAY [0..5] OF REAL;
    EstOffAfter : ARRAY [0..5] OF REAL;
    FlowAfter : ARRAY [0..5] OF REAL;
    HeldCV : REAL;
    HeldI : REAL;
    BandError : REAL;
    BandErrorPID : REAL;
    BandCV : REAL;
    BandI : REAL;
    BandDChanged : BOOL;
END_VAR
VAR
    Tick : INT;
    CaseNo : INT;
    N : INT;
    Pulses : INT;
    C : BOOL;
    Seq : INT;
    Wanted : INT;
    Duration : REAL;
    Tgt : REAL;
    Ok : BOOL;
    Arm : BOOL;
    PidFault : BOOL;
    OpenEnd : BOOL;
    CloseEnd : BOOL;
    Ctrl : FB_ValvePulse;
    Actual : FB_ValveMotion;
    EstOn : FB_ValveAdjust;
    EstOff : FB_ValveAdjust;
    Flow : FB_LevelModel;
    MotionN : INT;
    MovingOpen : BOOL;
    MovingClose : BOOL;
    InputCheck : FB_LevelInput;
    Band : FB_PID;
    PreviousD : REAL;
    Level : FB_PositionPID;
    RequestedSP : REAL;
    MeasuredPV : REAL;
    ExpectBand : BOOL;
    ExpectSP : REAL;
    ExpectReject : BOOL;
END_VAR

IF Done THEN
    RETURN;
END_IF;
Tick := Tick + 1;
C := TRUE;

IF CaseNo <= 3 THEN
    CASE CaseNo OF
        0: Duration := 0.0;
        1: Duration := 0.1;
        2: Duration := 0.3;
        3: Duration := 10.0;
    END_CASE;
    Ctrl(Healthy := Tick > 1, Arm := Tick >= 2, PidFault := FALSE, PositionValid := TRUE,
         CV := 90.0, Position := 40.0, PulseSec := Duration, PauseTicks := 2, ReverseTicks := 4,
         StartTicks := 1);
    IF Ctrl.More AND (Pulses = 0) THEN
        RunTicks[CaseNo] := RunTicks[CaseNo] + 1;
    ELSIF RunTicks[CaseNo] > 0 THEN
        Pulses := 1;
    END_IF;
    C := NOT Ctrl.Less;
    IF Tick = 108 THEN
        C := C AND (RunTicks[CaseNo] = DINT_TO_INT(TRUNC(Duration * 10.0 + 0.5)));
        CASE CaseNo OF
            0: C := C AND NOT Ctrl.PulseRejected AND NOT Ctrl.Armed;
            1: C := C AND (RunTicks[1] = 1);
            2: C := C AND (RunTicks[2] = 3);
            3: C := C AND (RunTicks[3] = 100);
        END_CASE;
        CaseNo := CaseNo + 1;
        Tick := 0;
        Pulses := 0;
    END_IF;
ELSIF CaseNo = 4 THEN
    (* Контроль выходов в каждом такте. Пуск, паузы, реверс, пределы,
       останов и перезапуск, в том числе при удержанном Arm. *)
    Ok := TRUE;
    PidFault := FALSE;
    Arm := TRUE;
    OpenEnd := FALSE;
    CloseEnd := FALSE;
    Tgt := 90.0;
    Duration := 0.3;
    Wanted := 0;
    CASE Tick OF
        1: Ok := FALSE; Arm := FALSE;
        6, 7, 8, 11: Wanted := 1;
        10: Duration := 0.24;
        12, 13, 14, 15: Tgt := 10.0;
        16: Tgt := 10.0; Wanted := -1;
        17: Tgt := 10.0; CloseEnd := TRUE;
        18, 19: OpenEnd := TRUE;
        20, 21: OpenEnd := TRUE; Tgt := 10.0; Wanted := -1;
        22: Tgt := 10.0; Wanted := -1;
        23: Tgt := 10.0; PidFault := TRUE;
        24: Tgt := 10.0;
        25: Arm := FALSE;
        30: Wanted := 1;
        31: Duration := 0.0;
        32: Duration := -0.1;
        33: Duration := 10.1;
        34: Duration := 0.05;
        35: Arm := FALSE;
        40: Wanted := 1;
        41: Ok := FALSE;
        42: Arm := FALSE;
        43, 44, 45, 46: Tgt := 10.0;
        47: Tgt := 10.0; Wanted := -1;
        48: Tgt := 10.0; Ok := FALSE;
    END_CASE;
    Ctrl(Healthy := Ok, Arm := Arm, PidFault := PidFault, PositionValid := TRUE, CV := Tgt,
         Position := 40.0, LimitOpen := OpenEnd, LimitClose := CloseEnd,
         PulseSec := Duration, PauseTicks := 2, ReverseTicks := 4, StartTicks := 1);
    C := (Ctrl.More = (Wanted = 1)) AND (Ctrl.Less = (Wanted = -1));
    CASE Tick OF
        10: C := C AND (Ctrl.PulseTicks = 2);
        31: C := C AND NOT Ctrl.Armed AND (Ctrl.PulseLeft = 0) AND (Ctrl.PulsesInDirection = 0);
        32, 33: C := C AND Ctrl.PulseRejected;
        34: C := C AND (Ctrl.PulseTicks = 1) AND NOT Ctrl.Armed;
        48: CaseNo := CaseNo + 1; Tick := 0;
    END_CASE;
ELSIF CaseNo = 5 THEN
    (* Одинаковый повтор с импульсами по 3 и по 2 такта. *)
    MotionN := 3;
    IF Seq = 1 THEN
        MotionN := 2;
    END_IF;
    MovingClose := (Tick > 1) AND (Tick <= 1 + 4 * (MotionN + 1))
                   AND (((Tick - 2) MOD (MotionN + 1)) < MotionN);
    MovingOpen := (Tick = 20) OR (Tick = 21);
    Actual(More := MovingOpen, Less := MovingClose, SetReference := Tick = 1,
           RefPosition := 40.0, BacklashTicks := 6, CoastTicks := 0);
    EstOn(More := MovingOpen, Less := MovingClose, UseSensor := FALSE,
          Anchor := Tick = 1, AnchorPosition := 40.0, BacklashTicks := 6, CoastTicks := 0);
    EstOff(More := MovingOpen, Less := MovingClose, UseSensor := FALSE, CompBacklash := FALSE,
           Anchor := Tick = 1, AnchorPosition := 40.0, BacklashTicks := 6, CoastTicks := 0);
    Flow(Opening := Actual.Position, InitModel := Tick = 1, FlowTau := 3.0, DelayTicks := 2);
    C := ABS(Actual.Position - EstOn.Position) < 0.0001;
    IF (Tick > 1) AND (Tick <= 1 + 3 * (MotionN + 1))
       AND (((Tick - 2) MOD (MotionN + 1)) = MotionN - 1) THEN
        N := 3 * Seq + (Tick - 1 - MotionN) / (MotionN + 1);
        ActualAfter[N] := Actual.Position;
        EstOnAfter[N] := EstOn.Position;
        EstOffAfter[N] := EstOff.Position;
        FlowAfter[N] := Flow.ValveFlow;
        IF N = 2 THEN
            C := C AND (Actual.Position < 40.0);
        ELSE
            C := C AND (Actual.Position = 40.0);
        END_IF;
        C := C AND (EstOff.Position < 40.0);
    END_IF;
    IF Tick = (1 + 3 * (MotionN + 1) + 1) AND (Seq = 1) THEN
        C := C AND (Actual.Position < 40.0);
    END_IF;
    IF Tick = 23 THEN
        Tick := 0;
        Seq := Seq + 1;
        IF Seq = 2 THEN
            CaseNo := CaseNo + 1;
        END_IF;
    END_IF;
ELSIF CaseNo = 6 THEN
    (* В паузе частичный выбор сохраняется, при возврате к старому
       направлению выбираются только ранее пройденные такты. *)
    MovingClose := (Tick = 2) OR (Tick = 3) OR ((Tick >= 12) AND (Tick <= 15));
    MovingOpen := (Tick >= 7) AND (Tick <= 9);
    Actual(More := MovingOpen, Less := MovingClose, SetReference := Tick = 1,
           RefPosition := 40.0, BacklashTicks := 6, CoastTicks := 0);
    EstOn(More := MovingOpen, Less := MovingClose, UseSensor := FALSE, ClearEstimate := Tick = 16,
          Anchor := Tick = 1, AnchorPosition := 40.0, BacklashTicks := 6, CoastTicks := 0);
    C := ABS(Actual.Position - EstOn.Position) < 0.0001;
    IF (Tick >= 2) AND (Tick <= 8) THEN
        C := C AND (Actual.Position = 40.0);
    ELSIF (Tick >= 9) AND (Tick <= 15) THEN
        C := C AND (Actual.Position = 40.25);
    ELSIF Tick = 16 THEN
        C := C AND NOT EstOn.PositionValid;
        CaseNo := CaseNo + 1;
        Tick := 0;
    END_IF;
ELSIF CaseNo = 7 THEN
    RequestedSP := 0.0;
    ExpectSP := 0.0;
    ExpectReject := FALSE;
    ExpectBand := FALSE;
    CASE Tick OF
        1: MeasuredPV := 0.0; ExpectBand := TRUE;
        2: MeasuredPV := -315.0;
        3: MeasuredPV := -5.1;
        4: MeasuredPV := -5.0; ExpectBand := TRUE;
        5: MeasuredPV := 5.0; ExpectBand := TRUE;
        6: MeasuredPV := 5.1;
        7: MeasuredPV := 315.0;
        8: RequestedSP := 50.0; ExpectSP := 50.0; MeasuredPV := 45.0; ExpectBand := TRUE;
        9: RequestedSP := 50.0; ExpectSP := 50.0; MeasuredPV := 55.0; ExpectBand := TRUE;
        10: RequestedSP := -50.0; ExpectSP := -50.0; MeasuredPV := -55.0; ExpectBand := TRUE;
        11: RequestedSP := -50.0; ExpectSP := -50.0; MeasuredPV := -45.0; ExpectBand := TRUE;
        12: RequestedSP := 315.0; ExpectSP := 315.0;
        13: RequestedSP := -315.0; ExpectSP := -315.0;
        14: RequestedSP := -315.1; ExpectSP := -315.0; ExpectReject := TRUE;
        15: RequestedSP := 315.1; ExpectSP := -315.0; ExpectReject := TRUE;
    END_CASE;
    InputCheck(SPRequest := RequestedSP, ModelPV := MeasuredPV, Enable := TRUE, Permit := TRUE);
    Level(Healthy := TRUE, Armed := TRUE, AutoMode := TRUE, SP := InputCheck.SP, PV := MeasuredPV,
          Position := 40.0, Reverse := FALSE, Kp := 0.8, Ti := 30.0, Td := 0.0, Tf := 0.2);
    C := (InputCheck.SP = ExpectSP) AND (InputCheck.SPRejected = ExpectReject)
         AND (Level.Error = ExpectSP - MeasuredPV);
    IF Tick > 1 THEN
        C := C AND (Level.InDeadBand = ExpectBand);
    END_IF;
    IF Tick = 15 THEN
        Tick := 0;
        CaseNo := CaseNo + 1;
    END_IF;
ELSE
    CASE Tick OF
        1: MeasuredPV := -6.0;
        2: MeasuredPV := -7.0;
        3: MeasuredPV := -8.0;
        4: MeasuredPV := -5.0;
        5: MeasuredPV := 3.0;
        6: MeasuredPV := 6.0;
    END_CASE;
    Band(Enable := TRUE, AutoMode := Tick > 1, SP := 0.0, PV := MeasuredPV, Kp := 0.8,
         Ti := 30.0, Td := 0.5, Tf := 0.2, CycleTime := 0.1, DeadBand := 5.0,
         OutMin := 0.0, OutMax := 100.0, ManualOut := 40.0);
    IF Tick = 3 THEN
        HeldCV := Band.CV;
        HeldI := Band.I;
        PreviousD := Band.D;
    ELSIF (Tick = 4) OR (Tick = 5) THEN
        C := Band.InDeadBand AND (Band.CV = HeldCV) AND (Band.I = HeldI)
             AND (Band.ErrorPID = 0.0) AND (Band.P = 0.0) AND (Band.D <> PreviousD);
        PreviousD := Band.D;
        IF Tick = 5 THEN
            BandError := Band.Error;
            BandErrorPID := Band.ErrorPID;
            BandCV := Band.CV;
            BandI := Band.I;
            BandDChanged := Band.D <> 0.0;
        END_IF;
    ELSIF Tick = 6 THEN
        C := NOT Band.InDeadBand AND (Band.ErrorPID = -1.0) AND (Band.CV <> HeldCV);
        Done := TRUE;
    END_IF;
END_IF;
Checks := Checks + 1;
IF NOT C THEN
    Failed := Failed + 1;
    IF Failed = 1 THEN
        FailAt := Checks;
    END_IF;
END_IF;

END_FUNCTION_BLOCK
