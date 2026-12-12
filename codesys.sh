#!/usr/bin/env bash
set -euo pipefail

project_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
poligon=$(realpath -- "${REG_UR_POLIGON:-$project_root/../PID_REG/poligon-codesys}")
case "${1:-FBD}" in
    ST|FBD) variant="${1:-FBD}" ;;
    *) printf 'Использование: %s [ST|FBD]\n' "$0" >&2; exit 2 ;;
esac

project="$project_root/projects/REG_UR_$variant.pro"
export WINEPREFIX="$poligon/wine" WINEDEBUG=-all
unset WAYLAND_DISPLAY
ide="$WINEPREFIX/drive_c/CoDeSysIDE/CoDeSys_ProgSys/Codesys.exe"
if [[ -z ${DISPLAY:-} || ! -f "$ide" || ! -f "$project" ]]; then
    printf 'Проверьте графический сеанс, полигон CoDeSys и наличие %s.\n' "$project" >&2
    exit 1
fi

exec unshare -Urn wine "$ide" "Z:${project//\//\\}" /noinfo
