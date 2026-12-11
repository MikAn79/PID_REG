PROGRAM PLC_PRG

VAR CONSTANT
    CycleTime  : REAL := 0.1;   (* Период задачи PID_100ms, с *)
    TravelTime : REAL := 20.0;  (* Полный ход модели привода, с *)
END_VAR

VAR
    pid   : FB_PID;
    drive : FB_PositionPulse;
    obj   : FB_ProcessModel;

    SP        : REAL := 1.5;    (* МПа *)
    Kp        : REAL := 20.0;   (* %/МПа *)
    Ti        : REAL := 10.0;   (* с *)
    Td        : REAL := 1.0;    (* с *)
    Tf        : REAL := 0.2;    (* с *)
    DeadBand  : REAL := 0.02;   (* Полуширина зоны ПИД, МПа *)

    PulseTicks  : UINT := 3;    (* До 300 мс *)
    PauseTicks  : UINT := 2;    (* 200 мс *)
    PositionTol : REAL := 0.5;  (* Полудопуск позиции, п.п. *)

    Enable    : BOOL := TRUE;
    AutoMode  : BOOL := TRUE;
    Reset     : BOOL := FALSE;
    Reverse   : BOOL := FALSE;
    ManualOut : REAL := 30.0;   (* Ручное задание позиции, % *)
    Disturb   : REAL := 0.0;    (* Возмущение модели давления, МПа *)

    PV        : REAL;           (* Давление, МПа *)
    CVout     : REAL;           (* Задание позиции, % *)
    Position  : REAL := 24.0;   (* Положение виртуального привода, % *)
    More      : BOOL;
    Less      : BOOL;
    DriveStep : REAL;
END_VAR

(* 1. Учёт движения за завершившийся 100-мс интервал. *)
DriveStep := 100.0 * CycleTime / TravelTime;
IF More THEN
    Position := Position + DriveStep;
ELSIF Less THEN
    Position := Position - DriveStep;
END_IF;

IF Position > 100.0 THEN
    Position := 100.0;
ELSIF Position < 0.0 THEN
    Position := 0.0;
END_IF;

(* 2. Объект получает фактическую позицию. *)
obj(
    Enable  := TRUE,
    CV      := Position,
    Disturb := Disturb,
    Gain    := 0.05,
    Ttau    := 5.0,
    Ts      := CycleTime,
    Y0      := 1.2
);
PV := obj.Y;

(* 3. ПИД рассчитывает задание позиции. *)
pid(
    Enable    := Enable,
    AutoMode  := AutoMode,
    Reset     := Reset,
    SP        := SP,
    PV        := PV,
    Kp        := Kp,
    Ti        := Ti,
    Td        := Td,
    Tf        := Tf,
    CycleTime := CycleTime,
    DeadBand  := DeadBand,
    OutMin    := 0.0,
    OutMax    := 100.0,
    ManualOut := ManualOut,
    Reverse   := Reverse
);
CVout := pid.CV;

(* 4. Сигналы движения действуют до следующего вызова задачи. *)
drive(
    Enable      := Enable,
    Reset       := Reset,
    Fault       := pid.Fault,
    SetPosition := CVout,
    Position    := Position,
    PositionTol := PositionTol,
    PulseTicks  := PulseTicks,
    PauseTicks  := PauseTicks
);
More := drive.More;
Less := drive.Less;

END_PROGRAM
