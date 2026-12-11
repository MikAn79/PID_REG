#!/usr/bin/env bash
set -euo pipefail

tests_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
project_dir=$(cd -- "$tests_dir/../.." && pwd -P)
python="$tests_dir/.venv/bin/python"

if [[ ! -x "$python" ]]; then
    printf 'Окружение тестов не найдено. Команды установки приведены в %s/../README.md\n' "$tests_dir" >&2
    exit 1
fi

cd "$tests_dir"
version=$("$python" -B -c 'import run_tests; print(run_tests.VERSION)')
reports_dir="$tests_dir/reports/$version"
mkdir -p "$reports_dir"

failed=0
"$python" -B run_tests.py | tee "$reports_dir/run_log.txt" || failed=1
"$python" -B audit_pid_v23.py "$project_dir" | tee "$reports_dir/st_audit_log.txt" || failed=1
printf 'Результаты тестов находятся в %s\n' "$reports_dir"
exit "$failed"
