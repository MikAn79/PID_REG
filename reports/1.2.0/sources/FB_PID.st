(* =====================================================================
   FB_PID - универсальный ПИД-регулятор для АСУ ТП
   Стандарт: IEC 61131-3, язык: Structured Text (ST)
   Среда: CoDeSys V2.3 (целевая платформа - ОВЕН ПЛК110)

   МАТЕМАТИЧЕСКАЯ МОДЕЛЬ (дискретная, период вызова Ts = CycleTime):

   Ошибка (прямое действие, Reverse = FALSE):   e(k) = SP - PV(k)
   Обратное действие (Reverse = TRUE):          e(k) = PV(k) - SP

   DeadBand > 0: при |e| <= DeadBand ошибка для ПИД равна 0,
   интегрирование приостановлено, CV предыдущего такта удерживается
   с учётом текущих пределов. Снаружи ошибка равна e - sign(e)*DeadBand.

   P = Kp * ErrorPID; шаг I = Kp * (CycleTime / Ti) * ErrorPID.
   Anti-Windup ограничивает шаг I доступным запасом до границы по
   направлению интегрирования. При Ti = 0 накопитель I обнуляется.

   D-фильтр ведётся по PV в прямом направлении:
     a = Tf / (Tf + CycleTime)
     Dstate = a * Dstate + Kp * Td / (Tf + CycleTime) * (PVprev - PV)
   При Reverse = TRUE знак всего Dstate меняется на противоположный.
   В ручном режиме и в зоне нечувствительности фильтр продолжает работу.

   При переходе в авто с Ti > 0 первый CV равен последнему ручному CV
   в текущих пределах. I подстраивается под текущие P и D, шаг I пропущен.
   При выходе из DeadBand с Ti > 0 отсчёт идёт от удержанного CV:
   действуют новые P, изменение D за один такт и штатный шаг I.

   ВНИМАНИЕ: предназначено для моделирования и стендового тестирования,
   не для непосредственного внедрения на действующем оборудовании.
   ===================================================================== *)

FUNCTION_BLOCK FB_PID

(* ------------------- Входные параметры ------------------- *)
VAR_INPUT
    Enable    : BOOL;  (* Разрешение работы: FALSE - блок остановлен, CV = 0 *)
    AutoMode  : BOOL;  (* Режим: TRUE - автоматический, FALSE - ручной *)
    Reset     : BOOL;  (* Сброс по уровню: пока Reset = TRUE, выходы обнулены *)
    SP        : REAL;  (* Уставка регулирования *)
    PV        : REAL;  (* Измеренное значение (вход датчика) *)
    Kp        : REAL;  (* Коэффициент усиления, должен быть >= 0 *)
    Ti        : REAL;  (* Время интегрирования, с; Ti = 0 - интеграл отключен *)
    Td        : REAL;  (* Время дифференцирования, с; Td = 0 - дифференциал отключен *)
    Tf        : REAL;  (* Постоянная времени фильтра D, с *)
    CycleTime : REAL;  (* Период вызова блока Ts, с; должен быть > 0 *)
    DeadBand  : REAL;  (* Полуширина зоны нечувствительности в ед. PV; 0 - отключена *)
    OutMin    : REAL;  (* Нижний предел выхода CV *)
    OutMax    : REAL;  (* Верхний предел выхода CV; должно быть OutMax >= OutMin *)
    ManualOut : REAL;  (* Выход в ручном режиме (ограничивается пределами) *)
    Reverse   : BOOL;  (* FALSE - прямое, TRUE - обратное направление регулирования *)
END_VAR

(* ------------------- Выходные параметры ------------------- *)
VAR_OUTPUT
    CV         : REAL;  (* Управляющее воздействие. При останове, сбросе или Fault = 0 *)
    Error      : REAL;  (* Фактическая ошибка с учетом направления регулирования *)
    ErrorPID   : REAL;  (* Ошибка, скорректированная зоной нечувствительности *)
    P          : REAL;  (* Пропорциональная составляющая *)
    I          : REAL;  (* Интегральная составляющая (текущее значение интегратора) *)
    D          : REAL;  (* Дифференциальная составляющая (фильтрованная) *)
    InDeadBand : BOOL;  (* TRUE - в автомате ошибка внутри включённой зоны *)
    Saturated  : BOOL;  (* TRUE - рабочий выход равен одному из текущих пределов *)
    Fault      : BOOL;  (* TRUE - обнаружена ошибка входных параметров *)
    Status     : UINT;  (* Код состояния регулятора (таблица - в README.md) *)
END_VAR

(* ------------------- Внутренние переменные ------------------- *)
VAR
    FirstCycle : BOOL := TRUE; (* Инициализация истории PV при первом вызове *)
    Istate     : REAL;         (* Накопитель интегратора *)
    Iround     : REAL;         (* Поправка округления при суммировании шагов I *)
    Dstate     : REAL;         (* Состояние D-фильтра в прямом направлении *)
    Dprev      : REAL;         (* Предыдущий D со знаком текущего направления *)
    PVprev     : REAL;         (* Предыдущее измерение PV *)
    PrevAuto   : BOOL;         (* Предыдущий рабочий такт был автоматическим *)
    PrevValid  : BOOL;         (* Снимок предыдущего рабочего CV действителен *)
    PrevInBand : BOOL;         (* Предыдущий рабочий такт был внутри зоны *)
    Dtime      : REAL;         (* Tf + CycleTime *)
    PD         : REAL;         (* Сумма P и D *)
    BaseCV     : REAL;         (* Неограниченный выход без нового шага I *)
    Istep      : REAL;         (* Шаг I с поправкой округления *)
    NextI      : REAL;         (* Сумма I после очередного шага *)
    Track      : BOOL;         (* Первый такт из ручного в авто при Ti > 0 *)
    Hold       : BOOL;         (* Удержание предыдущего CV в зоне *)
END_VAR

(* ---------- 1. Проверка параметров и приоритетные режимы ---------- *)
Fault := (Kp < 0.0) OR (Ti < 0.0) OR (Td < 0.0) OR (Tf < 0.0)
      OR (DeadBand < 0.0) OR (CycleTime <= 0.0) OR (OutMin > OutMax);

IF FirstCycle THEN
    FirstCycle := FALSE;
    PVprev := PV;
END_IF;

IF (NOT Enable) OR Fault OR Reset THEN
    Status := 0;
    IF Enable AND Fault THEN
        Status := 16;
    END_IF;
    CV         := 0.0;
    Error      := 0.0;
    ErrorPID   := 0.0;
    P          := 0.0;
    I          := 0.0;
    D          := 0.0;
    InDeadBand := FALSE;
    Saturated  := FALSE;
    Istate     := 0.0;
    Iround     := 0.0;
    Dstate     := 0.0;
    PVprev     := PV;
    PrevValid  := FALSE;
    PrevAuto   := FALSE;
    PrevInBand := FALSE;
    RETURN;
END_IF;

(* ---------- 2. Ошибка и D-фильтр (общие для ручного и авто) ---------- *)
Error := SP - PV;
Dprev := Dstate;
IF Td > 0.0 THEN
    Dtime := Tf + CycleTime;
    Dstate := (Tf / Dtime) * Dstate + (Kp * Td / Dtime) * (PVprev - PV);
ELSE
    Dstate := 0.0;
END_IF;
PVprev := PV;
D := Dstate;
IF Reverse THEN
    Error := -Error;
    D := -D;
    Dprev := -Dprev;
END_IF;

(* ---------- 3. Режимы работы ---------- *)
Track := AutoMode AND PrevValid AND (NOT PrevAuto) AND (Ti > 0.0);
IF NOT AutoMode THEN
    P := 0.0;
    D := 0.0;
    ErrorPID := 0.0;
    InDeadBand := FALSE;
    Istate := 0.0;
    Iround := 0.0;
    CV := ManualOut;
ELSE
    InDeadBand := (DeadBand > 0.0) AND (ABS(Error) <= DeadBand);
    IF InDeadBand THEN
        ErrorPID := 0.0;
    ELSIF Error > 0.0 THEN
        ErrorPID := Error - DeadBand;
    ELSE
        ErrorPID := Error + DeadBand;
    END_IF;
    P := Kp * ErrorPID;
    PD := P + D;

    Hold := InDeadBand AND PrevValid AND PrevAuto;
    IF Ti = 0.0 THEN
        Istate := 0.0;
        Iround := 0.0;
    END_IF;

    IF (NOT Track) AND (NOT Hold) THEN
        IF Ti > 0.0 THEN
            IF PrevInBand THEN
                (* Компенсируем D предыдущего такта, чтобы в CV попало
                   изменение D за один такт и новая реакция на ошибку. *)
                Istate := CV - Dprev;
                Iround := 0.0;
            END_IF;

            (* Компенсация округления сохраняет малые шаги I в REAL. *)
            BaseCV := PD + Istate;
            Istep := Kp * (CycleTime / Ti) * ErrorPID - Iround;
            IF ((Istep > 0.0) AND (BaseCV >= OutMax))
               OR ((Istep < 0.0) AND (BaseCV <= OutMin)) THEN
                Iround := 0.0;
                CV := BaseCV;
            ELSIF (Istep > 0.0) AND (Istep >= OutMax - BaseCV) THEN
                Istate := OutMax - PD;
                Iround := 0.0;
                CV := OutMax;
            ELSIF (Istep < 0.0) AND (Istep <= OutMin - BaseCV) THEN
                Istate := OutMin - PD;
                Iround := 0.0;
                CV := OutMin;
            ELSE
                NextI := Istate + Istep;
                Iround := (NextI - Istate) - Istep;
                Istate := NextI;
                CV := PD + Istate;
            END_IF;
        ELSE
            CV := PD;
        END_IF;
    END_IF;
END_IF;

(* ---------- 4. Текущие пределы, трекинг и диагностика ---------- *)
IF CV > OutMax THEN
    CV := OutMax;
ELSIF CV < OutMin THEN
    CV := OutMin;
END_IF;
IF Track THEN
    Istate := CV - PD;
    Iround := 0.0;
END_IF;

I := Istate;
Saturated := (CV = OutMin) OR (CV = OutMax);
IF NOT AutoMode THEN
    Status := 1;
ELSIF Saturated THEN
    Status := 4;
ELSIF InDeadBand THEN
    Status := 3;
ELSE
    Status := 2;
END_IF;

PrevAuto := AutoMode;
PrevValid := TRUE;
PrevInBand := InDeadBand;

END_FUNCTION_BLOCK
