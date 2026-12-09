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
expect_exit 0 "$lint" --strict "$fx/clean-ko.md"

# A contrast that corrects a belief is allowed: it warns but never fails the default run or the gate.
expect_codes contrast.md STR-04
expect_exit 0 "$lint" "$fx/contrast.md"
out="$("$lint" -q "$fx/contrast.md")"
printf '%s\n' "$out" | grep -qE ' (STR-03|STR-11|KO-01|KO-02|EN-06) ' && { echo "FAIL contrast.md: unexpected ERROR code"; fail=1; }

# Visible text only: quoted fences, indented code, Setext headings, HTML lines, definition lines and SVG
# comments are not prose; entities are decoded.
out="$("$lint" -q "$fx/markup.md")"
if ! { [ "$(printf '%s\n' "$out" | grep -cE '^(ERROR|WARN) ')" -eq 1 ] && printf '%s\n' "$out" | grep -q ' PUNC-01 '; }; then
  echo "FAIL markup.md: expected only PUNC-01 from the &mdash; entity"; printf '%s\n' "$out"; fail=1
fi
out="$("$lint" -q "$fx/markup.svg")"
if ! { [ "$(printf '%s\n' "$out" | grep -cE '^(ERROR|WARN) ')" -eq 1 ] && printf '%s\n' "$out" | grep -q ' SVG-01 .* 1 hit'; }; then
  echo "FAIL markup.svg: expected one SVG-01 from the numeric dash reference"; printf '%s\n' "$out"; fail=1
fi

# STR-18: a "no X" point on two slides, or a slide and a figure, warns; the same point made once does not.
out="$("$lint" -q "$fx/deck-repeat")"
printf '%s\n' "$out" | grep -q ' STR-18 ' || { echo "FAIL deck-repeat: expected STR-18"; fail=1; }
"$lint" -q "$fx/deck-once" | grep -q ' STR-18 ' && { echo "FAIL deck-once: unexpected STR-18"; fail=1; }
# A section file holding one slide, with no --- line, still counts as a slide when the run is a deck.
"$lint" -q "$fx/deck-single" | grep -q ' STR-18 ' || { echo "FAIL deck-single: expected STR-18"; fail=1; }
# A horizontal rule in one doc does not turn the other docs into slides, and marp: true counts only inside the
# front-matter block.
"$lint" -q "$fx/docs-rule" | grep -q ' STR-18 ' && { echo "FAIL docs-rule: unexpected STR-18"; fail=1; }
"$lint" -q "$fx/marp-late" | grep -q ' STR-18 ' && { echo "FAIL marp-late: unexpected STR-18"; fail=1; }
# Without a deck in the run, plain documents never count.
"$lint" -q "$fx/deck-single/01.md" "$fx/deck-single/02.md" | grep -q ' STR-18 ' && { echo "FAIL deck-single without front matter: unexpected STR-18"; fail=1; }

# A raw-scope config check sees the Markdown source of table rows, inline code included.
"$lint" -q --config "$fx/table-raw.json" "$fx/table-raw.md" | grep -q ' X-02 ' || { echo "FAIL table-raw: expected X-02"; fail=1; }

# --help and -h print a usage message and exit 0.
for flag in --help -h; do
  expect_exit 0 "$lint" "$flag" >/dev/null
  case "$("$lint" "$flag")" in "usage: slop-lint"*) ;; *) echo "FAIL $flag does not open with the usage line"; fail=1 ;; esac
done

# Unreadable input is a usage error, also under --gate.
bad="$(mktemp -d)/bad.md"
printf '\377\376 not utf-8\n' >"$bad"
expect_exit 2 "$lint" --gate "$bad" 2>/dev/null
rm -f "$bad"
expect_exit 1 "$lint" "$fx/seeded-en.md"
expect_exit 1 "$lint" --gate "$fx/seeded-en.md"
expect_exit 0 "$lint" --gate "$fx/seeded-ko.md"
expect_exit 2 "$lint" "$fx/missing.md"

out="$("$lint" -q --config "$fx/config.json" "$fx/config-target.md")"
printf '%s\n' "$out" | grep -q ' X-01 .*\[gate\]' || { echo "FAIL config: X-01 not reported as a gate code"; fail=1; }
printf '%s\n' "$out" | grep -q ' EN-01 ' && { echo "FAIL config: EN-01 not disabled"; fail=1; }
expect_exit 1 "$lint" --gate --config "$fx/config.json" "$fx/config-target.md"

# Bad configs exit 2: missing pattern, wrong top level, unknown scope, reused built-in code, bad regex (also with --list).
cfgdir="$(mktemp -d)"
n=0
for cfg in '{"checks":[{"code":"X-01"}]}' '[]' '{"checks":[{"code":"X-01","pattern":"a","scope":"nope"}]}' \
  '{"checks":[{"code":"PUNC-01","pattern":"a"}]}' '{"checks":[{"code":"X-01","pattern":"("}]}'; do
  n=$((n + 1))
  printf '%s\n' "$cfg" >"$cfgdir/$n.json"
  expect_exit 2 "$lint" --list --config "$cfgdir/$n.json" 2>/dev/null
done
rm -rf "${cfgdir:?}"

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
