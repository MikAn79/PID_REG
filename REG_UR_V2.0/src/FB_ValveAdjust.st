FUNCTION_BLOCK FB_ValveAdjust
VAR_INPUT
    More : BOOL;                (* команды за истекшие 100 мс *)
    Less : BOOL;
    SensorPosition : REAL;
    UseSensor : BOOL := TRUE;
    SensorFault : BOOL;
    Armed : BOOL;
    LimitOpen : BOOL;
    LimitClose : BOOL;
    ClearEstimate : BOOL;       (* потеря опорной позиции *)
    Anchor : BOOL;
    AnchorPosition : REAL := 40.0;
    AnchorOpeningFlank : BOOL := TRUE;
    OpenTime : REAL := 40.0;
    CloseTime : REAL := 45.0;
    CompBacklash : BOOL := TRUE;
    BacklashTicks : INT := 6;
    CoastTicks : INT := 2;
    CompSettle : BOOL := TRUE;
    SettleTicks : INT := 4;
END_VAR
VAR_OUTPUT
    Position : REAL := 40.0;
    PositionValid : BOOL;
    PositionEstimated : BOOL;
    Moved : BOOL;               (* подтверждение либо расчёт, согласно PositionEstimated *)
    Settling : BOOL;
    SettleLeft : INT;
    TakeupLeft : INT;           (* оценка остатка для последней команды *)
    TuneFault : BOOL;
    PulsesToMotion : DINT;      (* включая импульс с первым обнаруженным ходом *)
END_VAR
VAR
    Estimate : FB_ValveMotion;
    PrevAnchor : BOOL;
    PrevValid : BOOL;
    PrevUseSensor : BOOL;
    Bound : BOOL;
    DoAnchor : BOOL;
    ReferencePosition : REAL;
    ReferenceOpeningFlank : BOOL;
    EndReference : INT;
    PrevEndReference : INT;
    InvalidLimits : BOOL;
    PrevPosition : REAL;
    Play : INT;
    PreviousCommand : INT;
    Command : INT;
    TrackedDirection : INT;
    MotionSeen : BOOL;
    ChangePP : REAL;
END_VAR

TuneFault := NOT ((OpenTime >= 0.1) AND (OpenTime <= 1000.0)
                  AND (CloseTime >= 0.1) AND (CloseTime <= 1000.0))
             OR (BacklashTicks < 0) OR (BacklashTicks > 100)
             OR (CoastTicks < 0) OR (CoastTicks > 50)
             OR (SettleTicks < 0) OR (SettleTicks > 600);
InvalidLimits := LimitOpen AND LimitClose;
EndReference := 0;
IF NOT (UseSensor OR ClearEstimate OR TuneFault OR InvalidLimits) THEN
    IF LimitOpen THEN
        EndReference := 1;
    ELSIF LimitClose THEN
        EndReference := -1;
    END_IF;
END_IF;

ReferencePosition := AnchorPosition;
ReferenceOpeningFlank := AnchorOpeningFlank;
DoAnchor := Anchor AND NOT PrevAnchor AND (EndReference = 0)
            AND NOT (Armed OR More OR Less OR ClearEstimate OR TuneFault OR InvalidLimits)
            AND (AnchorPosition >= 0.0) AND (AnchorPosition <= 100.0);

(* Однократная привязка позволяет уйти от концевика, пока контакт ещё держится. *)
IF (EndReference <> 0) AND (EndReference <> PrevEndReference) THEN
    DoAnchor := TRUE;
    ReferenceOpeningFlank := EndReference = 1;
    ReferencePosition := 0.0;
    IF ReferenceOpeningFlank THEN
        ReferencePosition := 100.0;
    END_IF;
END_IF;
PrevEndReference := EndReference;
PrevAnchor := Anchor;

IF ClearEstimate OR TuneFault OR InvalidLimits THEN
    Bound := FALSE;
ELSIF DoAnchor THEN
    Bound := TRUE;
END_IF;

Play := 0;
IF CompBacklash THEN
    Play := BacklashTicks;
END_IF;

(* Оценка обновляется каждый такт, если известна её опорная позиция. *)
Estimate(More := More AND Bound, Less := Less AND Bound, SetReference := DoAnchor,
         RefPosition := ReferencePosition, RefOpeningFlank := ReferenceOpeningFlank,
         OpenTime := OpenTime, CloseTime := CloseTime, BacklashTicks := Play, CoastTicks := CoastTicks);

PositionEstimated := NOT UseSensor;
IF UseSensor THEN
    PositionValid := NOT SensorFault AND (SensorPosition >= 0.0) AND (SensorPosition <= 100.0);
    Position := SensorPosition;
ELSE
    PositionValid := Bound;
    Position := Estimate.Position;
END_IF;

ChangePP := Position - PrevPosition;
Moved := PositionValid AND PrevValid AND (UseSensor = PrevUseSensor)
         AND NOT DoAnchor AND (ABS(ChangePP) > 0.0001);
PrevPosition := Position;
PrevValid := PositionValid;
PrevUseSensor := UseSensor;

(* Выдержка отсчитывается от последнего такта эффективного движения.
   Во время действующего импульса она не прерывает его. *)
IF NOT CompSettle OR NOT PositionValid OR TuneFault THEN
    SettleLeft := 0;
ELSIF Moved THEN
    SettleLeft := SettleTicks;
ELSIF SettleLeft > 0 THEN
    SettleLeft := SettleLeft - 1;
END_IF;
Settling := SettleLeft > 0;

TakeupLeft := 0;
IF NOT UseSensor AND Bound AND NOT TuneFault THEN
    IF More THEN
        TakeupLeft := Play - Estimate.Slack;
    ELSIF Less THEN
        TakeupLeft := Estimate.Slack;
    END_IF;
END_IF;

(* Счётчик помогает увидеть, в каком импульсе начался ход.
   Оценка по времени показывает расчётное, а не измеренное движение. *)
Command := 0;
IF More AND NOT Less THEN
    Command := 1;
ELSIF Less AND NOT More THEN
    Command := -1;
END_IF;
IF NOT Armed OR NOT PositionValid OR TuneFault THEN
    TrackedDirection := 0;
    PulsesToMotion := 0;
    MotionSeen := FALSE;
ELSIF Command <> 0 THEN
    IF Command <> TrackedDirection THEN
        TrackedDirection := Command;
        PulsesToMotion := 0;
        MotionSeen := FALSE;
    END_IF;
    IF NOT MotionSeen AND (Command <> PreviousCommand) AND (PulsesToMotion < 2147483647) THEN
        PulsesToMotion := PulsesToMotion + 1;
    END_IF;
    IF Moved AND ((More AND (ChangePP > 0.0)) OR (Less AND (ChangePP < 0.0))) THEN
        MotionSeen := TRUE;
    END_IF;
END_IF;
PreviousCommand := Command;

END_FUNCTION_BLOCK
