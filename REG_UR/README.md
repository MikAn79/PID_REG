# REG_UR — стенд регулятора уровня

Стенд для **CoDeSys V2.3.9.41**, **ОВЕН PLC110.30-M v2**, таргет **3.20**, задача **100 мс**. ПИД задаёт открытие задвижки, привод получает импульсы «Открыть» и «Закрыть». Все сигналы и оборудование моделируются во встроенном симуляторе.

| Вариант | Готовый проект | Импорт блоков |
|---|---|---|
| FBD · графические связи | [REG_UR_FBD.pro](projects/REG_UR_FBD.pro) | [REG_UR_FBD.exp](codesys/REG_UR_FBD.exp) |
| ST · текстовая программа | [REG_UR_ST.pro](projects/REG_UR_ST.pro) | [REG_UR_ST.exp](codesys/REG_UR_ST.exp) |

[Все четыре стенда PID_REG](../README.md) · [Общая инструкция CoDeSys](../IMPORT_CODESYS.md)

[Руководство по настройке FB_ValveReg в Word](docs/Руководство_FB_ValveReg.docx) — схемы, все контакты и стартовые профили уровня и давления.

[Порядок запуска](GUIDE.md) · [Назначение всех входов и выходов FB_ValveReg](BLOCK.md) · [Журнал проверок](verification/REPORT.md) · [Исходники ST](src/)

[Работа без датчика положения](GUIDE.md#проверка-без-датчика-положения) · [Промт для продолжения работы над REG_UR](PROMPT_REG_UR.md)

## Первая проба

1. Откройте проект. На настроенном полигоне Fedora можно выполнить `./codesys.sh FBD` или `./codesys.sh ST`. В CoDeSys включите **Online → Simulation Mode**, выполните **Login** и **Run**. Проверьте индикаторы **SIM** и **RUNNING**.
2. Откройте `PLC_PRG`. Двойным щелчком подготовьте `Arm=TRUE` и примените через **Online → Write Values** (`Ctrl+F7`). При начальных `SP=PV=0 мм` и открытии 40 % стенд в равновесии.
3. Тем же способом запишите `SPRequest=50.0`. Прочтите `SP=50.0` и следите за `PV`, `UP` («Открыть») и `Down` («Закрыть»). Положение и CV доступны в списке наблюдения. Для удобства загрузите список [Уровень](codesys/REG_UR_Level.wtc) или [Привод](codesys/REG_UR_Drive.wtc) в **Resources → Watch- and Recipe Manager → Extras → Load Watch List**.
4. В FBD откройте блок **FB_ValveReg**. Его два выхода — `UP` и `Down`. `PulseSec` задаёт длительность включения. `BacklashTicks` задаёт суммарное активное время выбора люфта после полного реверса. `CoastTicks` учитывает выбег, `SettleTicks` задаёт выдержку после эффективного движения. Один такт равен 0,1 с.

[Регулятор с двумя выходами в CoDeSys](verification/FBD.png) · [Модель задвижки, расхода и уровня](verification/FBD-model.png)
