#!/usr/bin/env bash
# Сборка и проверка учебной реализации Guardian (ЛР №6).
#
# Требуется JDK 17+ (javac). Если javac нет в PATH, можно указать компилятор
# Eclipse JDT (org.eclipse.jdt.core.compiler.batch-*.jar) — он работает на JRE.
#
#   ./lab6/scripts/build.sh            # компиляция + демонстрация сценария
#   ./lab6/scripts/build.sh test       # компиляция + проверки + демонстрация
set -euo pipefail

LAB6="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$LAB6/src/main/java"
TEST="$LAB6/src/test/java"
JAVA_OPTS="${JAVA_OPTS:--Dfile.encoding=UTF-8 -Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8}"
OUT="$LAB6/build/classes"
TEST_OUT="$LAB6/build/test-classes"

rm -rf "$OUT" "$TEST_OUT"
mkdir -p "$OUT" "$TEST_OUT"

compile() {
  local dest="$1"; shift
  if command -v javac >/dev/null 2>&1; then
    javac -encoding UTF-8 -d "$dest" "$@"
  else
    : "${ECJ_JAR:?Укажите ECJ_JAR (путь к org.eclipse.jdt.core.compiler.batch-*.jar) или установите JDK}"
    "${JAVA:-java}" -cp "$ECJ_JAR" org.eclipse.jdt.internal.compiler.batch.Main \
      -17 -encoding UTF-8 -d "$dest" "$@"
  fi
}

mapfile -t SOURCES < <(find "$SRC" -name '*.java')
echo "Компиляция ${#SOURCES[@]} файлов..."
compile "$OUT" "${SOURCES[@]}"

echo
echo "Демонстрация основного функционала:"
"${JAVA:-java}" $JAVA_OPTS -cp "$OUT" com.guardian.cli.GuardianCli demo

if [[ "${1:-}" == "test" ]]; then
  mapfile -t TESTS < <(find "$TEST" -name '*.java')
  echo
  echo "Компиляция и запуск проверок (${#TESTS[@]} файлов):"
  compile "$TEST_OUT" -cp "$OUT" "${TESTS[@]}"
  "${JAVA:-java}" $JAVA_OPTS -cp "$OUT:$TEST_OUT" com.guardian.GuardianChecks
fi
