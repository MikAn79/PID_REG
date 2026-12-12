# Полигон CoDeSys V2.3

Рабочая среда проекта PID_REG для Fedora. Здесь сохранены отдельный профиль Wine, CoDeSys 2.3.9.41, библиотеки, установленный таргет ОВЕН PLC110.30-M v2 и распакованный пакет таргетов PLC1xx M02. Для запуска используется системный Wine. В рабочей среде нет ссылок на прежний каталог полигона в `/tmp`.

Команды запуска IDE относятся к установленному на рабочем компьютере полигону. Для открытия проекта из репозитория используйте [инструкцию по CoDeSys](../IMPORT_CODESYS.md).

Из корня PID_REG откройте локальный рабочий проект командой

```bash
./poligon-codesys/codesys.sh
```

Для пересборки без окна выполните

```bash
./poligon-codesys/codesys.sh build
```

Журнал появляется в `project/build.log`. Для сборки используется сохранённый файл `project/PID_REG_PLC110.pro`. Перед сборкой сохраните изменения в редакторе.

Редактируемая копия находится в `project/PID_REG_PLC110.pro`. CoDeSys видит этот каталог как диск `P:`. Для импульсного стенда 1.2.0 в Watch- and Recipe Manager используйте [PID_Impulse_watch.wtc](../codesys/PID_Impulse_watch.wtc), для стенда 1.1.0 — [PID_watch.wtc](../codesys/PID_watch.wtc). Для симуляции включите **Online → Simulation Mode**, затем **Login** и **Run**. Оба режима запуска из скрипта используют изолированную сеть.

По умолчанию открывается импульсный стенд со связями на ST. Для другого стенда или редактируемой схемы FBD откройте нужный `.pro` через **File → Open**. [Четыре стенда и готовые проекты](../README.md#выберите-стенд)

Если под Wine вместо русских комментариев видны нечитаемые символы, запустите `LC_ALL=ru_RU.UTF-8 ./poligon-codesys/codesys.sh` при установленной русской локали.

## Численные тесты и проверка ST

Из корня PID_REG запустите

```bash
./poligon-codesys/tests/run.sh
```

Команда запускает 26 сценариев Python с графиками и повторяет их для ST в float64 и приближённом REAL32. Каркас тестов расположен в [tests/](tests/) и использует рабочие исходники ST и Python-модель из корня PID_REG. Журналы, JSON и графики сохраняются в `tests/reports/<версия>/`. Старые команды `python3 run_tests.py --no-plots` и `python3 audit/audit_pid_v23.py .` ссылаются на те же тестовые скрипты. Для прямого запуска аудита нужен Python с установленным NumPy.

Окружение находится в `tests/.venv/`. Если его нужно восстановить, выполните из корня PID_REG

```bash
uv venv --python /usr/bin/python3 poligon-codesys/tests/.venv
uv pip install --link-mode copy --python poligon-codesys/tests/.venv/bin/python -r poligon-codesys/tests/requirements.txt
```

Регулятор уровня можно открыть тем же профилем Wine из корня PID_REG командой `./REG_UR/codesys.sh FBD` или `./REG_UR/codesys.sh ST`.
