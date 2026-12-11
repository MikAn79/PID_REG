# Комплекты проектов PID_REG

Для каждого стенда можно открыть текстовую программу ST или схему FBD. Файлы `.pro` открывают через **File → Open**. Файлы `.exp` переносят блоки и программу в другой проект через **Project → Import**. Список `.wtc` показывает текущие значения в симуляторе.

| Стенд | Проект и импорт ST | Проект и импорт FBD | Наблюдение |
|---|---|---|---|
| Базовый 1.1.0, выход 0–100 % | [Проект .pro](1.1.0/PID_REG_PLC110.pro) · [Импорт .exp](1.1.0/sources/PID_REG.exp) | [Проект .pro](1.1.0/fbd/PID_REG_PLC110_FBD.pro) · [Импорт .exp](1.1.0/fbd/sources/PID_REG_FBD.exp) | [Файл .wtc](1.1.0/sources/PID_watch.wtc) |
| Импульсный 1.2.0, «Больше» / «Меньше» | [Проект .pro](1.2.0/PID_REG_PLC110.pro) · [Импорт .exp](1.2.0/sources/PID_REG_Impulse.exp) | [Проект .pro](1.2.0/fbd/PID_REG_PLC110_FBD.pro) · [Импорт .exp](1.2.0/fbd/sources/PID_REG_FBD.exp) | [Файл .wtc](1.2.0/sources/PID_Impulse_watch.wtc) |

| Стенд | Исходники | Проверки |
|---|---|---|
| Базовый 1.1.0 | [Три POU на ST и численные тесты](1.1.0/sources) · [Экспорт схемы](1.1.0/fbd/sources) | [ST](../TESTS.md) · [FBD](1.1.0/fbd/README.md) |
| Импульсный 1.2.0 | [Четыре POU на ST](1.2.0/sources) · [Экспорт схемы и модель привода](1.2.0/fbd/sources) | [ST](1.2.0/SIMULATION.md) · [FBD](1.2.0/fbd/README.md) |

[Установка, запуск и импорт по шагам](../IMPORT_CODESYS.md)
