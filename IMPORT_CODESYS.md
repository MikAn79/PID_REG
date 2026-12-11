# Открытие и импорт PID_REG в CoDeSys V2.3

Для импульсного стенда 1.2.0 используйте [его проект, экспорт POU и список наблюдения](impulse/README.md#запуск). Ниже приведены инструкции для базового стенда 1.1.0.

Для стенда используется CoDeSys **2.3.9.41** и таргет ОВЕН **PLC110.30-M v2** версии **3.20** из пакета таргетов PLC1xx [М02]. Пакет можно установить штатной утилитой `InstallTarget.exe`, указав `plc.tnf` для этого исполнения. Название таргета в CoDeSys латиницей — `PLC110.30-M v2`. [Руководство ОВЕН по установке среды и таргетов](https://docs.owen.ru/product/plk110-plk160/doc/rukovodstvo-polzovatela-plk1hh-m_2/rabota-s-codesys/osnovnye-elementy-interfejsa/organizator-obektov)

## Открыть готовый стенд

1. Скачайте [PID_REG_PLC110.pro](reports/1.1.0/PID_REG_PLC110.pro). На странице файла в GitHub используйте кнопку **Download raw file**.
2. В CoDeSys V2.3 выберите **Файл → Открыть** (**File → Open**) и укажите скачанный `.pro`.
3. В **Ресурсы → Конфигурация задач** (**Resources → Task Configuration**) проверьте задачу `PID_100ms`. Её интервал `T#100ms`, выполняемая программа `PLC_PRG`.
4. Выполните **Проект → Перестроить всё** (**Project → Rebuild All**). При проверке на указанном таргете получено 0 ошибок и 0 предупреждений. [Журнал сборки](reports/1.1.0/verification/codesys_build_log.txt)

## Импортировать три POU в новый проект

1. Создайте новый стендовый проект через **File → New** с таргетом `PLC110.30-M v2`.
2. Скачайте [PID_REG.exp](codesys/PID_REG.exp) как исходный файл через **Download raw file**. Его кодировка Windows-1251, концы строк CRLF.
3. Выберите **Проект → Импорт** (**Project → Import**) и укажите `PID_REG.exp`. В дереве POU появятся функциональные блоки `FB_PID` и `FB_ProcessModel`, а также программа `PLC_PRG`. Если мастер нового проекта создал пустой `PLC_PRG`, подтвердите замену именно этой пустой программы. При переносе в существующий проект с рабочим `PLC_PRG` используйте ручной перенос нужного блока из раздела ниже. [Руководство CoDeSys V2.3, команда Project → Import](https://www.ee.pw.edu.pl/~purap/PLC/manuals/m07590333_00000000_1en.pdf#page=89)
4. В **Resources → Task Configuration** добавьте циклическую задачу `PID_100ms`, укажите приоритет 1 и интервал `T#100ms`. Добавьте в неё один вызов `PLC_PRG`. В программе `CycleTime = 0.1` с. Конфигурация задач входит в готовый `.pro` и настраивается вручную после импорта `.exp`.
5. Выполните **Project → Rebuild All** и сохраните проект как `.pro`. Сам файл импорта проверен в пустом проекте с выбранным таргетом. [Журнал проверки импорта](reports/1.1.0/verification/codesys_import_log.txt)

### Перенос отдельного блока из ST

Для [FB_PID.st](FB_PID.st) и [FB_ProcessModel.st](FB_ProcessModel.st) создайте POU типа **Function Block**, для [PLC_PRG.st](PLC_PRG.st) — **Program**. Выберите язык **ST**. В окно объявлений перенесите заголовок POU и разделы `VAR…END_VAR`, в окно реализации — инструкции после последнего `END_VAR` до закрывающего маркера `END_FUNCTION_BLOCK` или `END_PROGRAM`. При переносе одного `FB_PID` вызывайте экземпляр блока из своей стендовой задачи и задайте `CycleTime` равным её периоду.

## Проверить в симуляторе

1. В меню **Online** включите **Simulation Mode**. Проверьте отметку рядом с пунктом.
2. Выполните **Online → Login**, убедитесь в наличии индикатора **SIM**, затем выберите **Online → Run**.
3. Откройте **Resources → Watch- and Recipe Manager**. Через **Extras → Load Watch List** можно загрузить [PID_watch.wtc](codesys/PID_watch.wtc). Список содержит `PV`, `CVout`, `pid.I`, `pid.Status` и `pid.InDeadBand`.
4. После проверки выполните **Online → Stop** и **Online → Logout**. Файл проекта рассчитан на моделирование давления внутри `FB_ProcessModel`. Ход испытаний и значения PV и CV приведены в [TESTS.md](TESTS.md#сборка-и-симулятор-codesys).
