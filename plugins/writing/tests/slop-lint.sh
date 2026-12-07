#!/usr/bin/env bash
# Checks that slop-lint catches the seeded examples, passes clean text, applies a config, and runs clean on the
# plugin's own files. Usage: plugins/writing/tests/slop-lint.sh
set -u

here="$(cd "$(dirname "$0")" && pwd -P)"
plugin="$(dirname "$here")"
lint="$plugin/bin/slop-lint"
fx="$here/fixtures"
fail=0

expect_codes() {
  local file="$1"; shift
  local out code
  out="$("$lint" -q "$fx/$file")"
  for code in "$@"; do
    if ! printf '%s\n' "$out" | grep -q " $code "; then
      echo "FAIL $file: expected $code"
      fail=1
    fi
  done
}

expect_exit() {
  local want="$1"; shift
  "$@" >/dev/null
  local got=$?
  if [ "$got" -ne "$want" ]; then
    echo "FAIL exit $got, wanted $want: $*"
    fail=1
  fi
}

expect_codes seeded-en.md PUNC-01 PUNC-04 PUNC-05 FMT-01 FMT-03 STR-01 STR-02 STR-03 STR-05 STR-06 STR-07 STR-08 \
  STR-09 STR-10 STR-11 STR-12 STR-13 STR-15 STR-16 EN-01 EN-02 EN-06 EN-07
expect_codes seeded-ko.md STR-01 STR-02 STR-03 STR-05 STR-06 STR-07 STR-09 STR-11 STR-14 KO-01 KO-02 KO-03 KO-05 \
  KO-06 KO-07
expect_codes seeded.svg SVG-01 SVG-02 SVG-04 SVG-05 SVG-06 SVG-07 SVG-08 SVG-09

expect_exit 0 "$lint" --strict "$fx/clean.md"
expect_exit 1 "$lint" "$fx/seeded-en.md"
expect_exit 1 "$lint" --gate "$fx/seeded-en.md"
expect_exit 0 "$lint" --gate "$fx/seeded-ko.md"
expect_exit 2 "$lint" "$fx/missing.md"

out="$("$lint" -q --config "$fx/config.json" "$fx/config-target.md")"
printf '%s\n' "$out" | grep -q ' X-01 .*\[gate\]' || { echo "FAIL config: X-01 not reported as a gate code"; fail=1; }
printf '%s\n' "$out" | grep -q ' EN-01 ' && { echo "FAIL config: EN-01 not disabled"; fail=1; }
expect_exit 1 "$lint" --gate --config "$fx/config.json" "$fx/config-target.md"

# The plugin's own docs quote bad examples only inside code or slop-lint: off markers.
if ! "$lint" --strict "$plugin/skills" "$plugin/agents" "$plugin/README.md" >/dev/null; then
  echo "FAIL the plugin's own files are not clean:"
  "$lint" --strict "$plugin/skills" "$plugin/agents" "$plugin/README.md"
  fail=1
fi

if [ "$fail" -eq 0 ]; then
  echo "slop-lint tests: ok"
fi
exit "$fail"
