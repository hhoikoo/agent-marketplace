#!/usr/bin/env bash
# The sample diagram passes diagram-lint; the seeded-defect copy fails and the
# expected finding codes appear. Static lint always runs; the layout check runs
# when puppeteer and Chrome are available (PUPPETEER_PATH, CHROME).
set -uo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
lint="${here}/../bin/diagram-lint"
sample="${here}/../skills/diagram/references/example.svg"
defect="${here}/defect.svg"
fail=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1 (got $2, want $3)"; fail=1; fi; }

"${lint}" --tokens >/dev/null 2>&1; check "missing option value is a usage error" "$?" 2
"${lint}" >/dev/null 2>&1; check "no files is a usage error" "$?" 2
for flag in --help -h; do
  out="$("${lint}" "${flag}" 2>&1)"; check "${flag} exits 0" "$?" 0
  case "${out}" in "usage: diagram-lint"*) echo "ok   ${flag} opens with the usage line" ;; *) echo "FAIL ${flag} does not open with the usage line"; fail=1 ;; esac
  case "${out}" in *"set -euo"*|*"#!"*) echo "FAIL ${flag} prints script source"; fail=1 ;; *) echo "ok   ${flag} prints no script source" ;; esac
done
"${lint}" --no-layout "${sample}" >/dev/null 2>&1; check "sample passes static lint" "$?" 0
out="$("${lint}" --no-layout "${defect}" 2>&1)"; check "defect fails static lint" "$?" 1
"${lint}" --no-layout "${here}/ok-marks.svg" >/dev/null 2>&1; check "check mark label passes" "$?" 0
"${lint}" --no-layout "${here}/ok-math.svg" >/dev/null 2>&1; check "math labels (product dot, minus sign) pass" "$?" 0
out="$("${lint}" --no-layout "${here}/prose-dot.svg" 2>&1)"; check "a middle dot between words still fails" "$?" 1
case "${out}" in *"middle dot"*) echo "ok   prose dot reports middle dot" ;; *) echo "FAIL prose dot does not report middle dot"; fail=1 ;; esac
for name in cpu api; do
  out="$("${lint}" --no-layout "${here}/prose-dot-${name}.svg" 2>&1)"; check "a middle dot between acronyms fails (${name})" "$?" 1
  case "${out}" in *"middle dot"*) echo "ok   acronym dot reports middle dot (${name})" ;; *) echo "FAIL acronym dot does not report middle dot (${name})"; fail=1 ;; esac
done
out="$("${lint}" --no-layout "${defect}" 2>&1)"
for code in PALETTE STROKE_WIDTH EFFECTS TERMINAL_PERIOD TEXT_BUDGET "double hyphen"; do
  case "${out}" in *"${code}"*) echo "ok   defect reports ${code}" ;; *) echo "FAIL defect does not report ${code}"; fail=1 ;; esac
done
out="$("${lint}" --no-layout "${here}/arrow-stem-defect.svg" 2>&1)"; check "stem reaching the tip fails static lint" "$?" 1
case "${out}" in *ARROW_STEM*) echo "ok   stem defect reports ARROW_STEM" ;; *) echo "FAIL stem defect does not report ARROW_STEM"; fail=1 ;; esac
out="$("${lint}" --no-layout "${sample}" 2>&1)"
case "${out}" in *ARROW_STEM*) echo "FAIL sample reports ARROW_STEM"; fail=1 ;; *) echo "ok   sample reports no ARROW_STEM" ;; esac
"${lint}" --no-layout "${here}/steps-ok.svg" >/dev/null 2>&1; check "stepped figure passes" "$?" 0
out="$("${lint}" --no-layout "${here}/steps-defect.svg" 2>&1)"; check "step defects fail static lint" "$?" 1
for code in "STEP_ORDER       data-at steps skip 2" STEP_STYLE STEP_CLASS STEP_ID; do
  case "${out}" in *"${code}"*) echo "ok   step defect reports ${code%% *}" ;; *) echo "FAIL step defect does not report ${code%% *}"; fail=1 ;; esac
done

out="$("${lint}" --no-layout "${here}/slide-canvas.svg" 2>&1)"; check "a 1120-wide slide figure fails the default canvas" "$?" 1
case "${out}" in *CANVAS*) echo "ok   slide figure reports CANVAS" ;; *) echo "FAIL slide figure does not report CANVAS"; fail=1 ;; esac
"${lint}" --no-layout --canvas 1120 "${here}/slide-canvas.svg" >/dev/null 2>&1; check "--canvas 1120 accepts a slide figure" "$?" 0
out="$("${lint}" --no-layout --canvas 1120 "${sample}" 2>&1)"; check "--canvas 1120 rejects a 1000-wide figure" "$?" 1
"${lint}" --canvas >/dev/null 2>&1; check "--canvas without a value is a usage error" "$?" 2
out="$("${lint}" --no-layout "${here}/sub-defect.svg" 2>&1)"; check "a subscript whose dy is never reset fails" "$?" 1
case "${out}" in *SUBSCRIPT_DY*) echo "ok   sub defect reports SUBSCRIPT_DY" ;; *) echo "FAIL sub defect does not report SUBSCRIPT_DY"; fail=1 ;; esac
n="$(printf '%s\n' "${out}" | grep -c SUBSCRIPT_DY)"; check "only the figure's unreset subscript is reported" "${n}" 1
"${lint}" --no-layout "${here}/sub-textdy.svg" >/dev/null 2>&1; check "dy on the text element or a leading tspan is not a shift" "$?" 0
out="$("${lint}" --no-layout "${here}/sub-partial.svg" 2>&1)"; check "a partial undo of a shift fails" "$?" 1
case "${out}" in *SUBSCRIPT_DY*) echo "ok   partial undo reports SUBSCRIPT_DY" ;; *) echo "FAIL partial undo does not report SUBSCRIPT_DY"; fail=1 ;; esac
"${lint}" --no-layout "${here}/sub-super.svg" >/dev/null 2>&1; check "a subscript then a superscript that resets passes" "$?" 0
"${lint}" --no-layout "${here}/sub-ok.svg" >/dev/null 2>&1; check "reset subscripts and new lines pass" "$?" 0

# The repo root package.json sets "type": "module", which makes a .js file ES module
# syntax only. The checker is CommonJS, so it must be a .cjs file. Run it without
# puppeteer: it must reach its own "puppeteer not found" error, not a module-syntax
# crash. Run it from the repo checkout and from a copy outside any package.json,
# the layout of the plugin cache.
if command -v node >/dev/null 2>&1; then
  checker="${here}/../skills/diagram/scripts/check-svg.cjs"
  cache="$(mktemp -d)"
  cp "${checker}" "${cache}/check-svg.cjs"
  for where in "${checker}" "${cache}/check-svg.cjs"; do
    out="$(cd "${cache}" && PUPPETEER_PATH=/nonexistent node "${where}" "${sample}" 2>&1)"; rc=$?
    check "checker reaches its puppeteer lookup (${where##*/}, $([ "${where}" = "${checker}" ] && echo repo || echo cache))" "${rc}" 3
    case "${out}" in *"puppeteer not found"*) echo "ok   checker reports a missing puppeteer, not a module crash" ;; *) echo "FAIL checker did not reach the puppeteer lookup: ${out}"; fail=1 ;; esac
  done
  rm -rf "${cache:?}"
fi

if node -e "process.exit(0)" 2>/dev/null && "${lint}" "${sample}" >/dev/null 2>&1; then
  out="$("${lint}" "${defect}" 2>&1)"; check "defect fails layout check" "$?" 1
  case "${out}" in *TEXT_OVERFLOW*) echo "ok   defect reports TEXT_OVERFLOW" ;; *) echo "FAIL defect does not report TEXT_OVERFLOW"; fail=1 ;; esac
  out="$("${lint}" "${here}/arrow-tip-defect.svg" 2>&1)"; check "misplaced arrow tips fail layout check" "$?" 1
  for code in TIP_CROSSES_BORDER TIP_SHORT_OF_BORDER; do
    case "${out}" in *"${code}"*) echo "ok   tip defect reports ${code}" ;; *) echo "FAIL tip defect does not report ${code}"; fail=1 ;; esac
  done
  out="$("${lint}" "${here}/fallback-font.svg" 2>&1)"; check "a text that overflows under a fallback font is not an error" "$?" 0
  case "${out}" in *"NoSuchFace"*"not verified"*|*"not verified"*"NoSuchFace"*) echo "ok   fallback says the text measures were not verified" ;; *) echo "FAIL fallback does not say the measures were not verified"; fail=1 ;; esac
  case "${out}" in *"[ERROR] TEXT_OVERFLOW"*) echo "FAIL fallback still reports a TEXT_OVERFLOW error"; fail=1 ;; *) echo "ok   fallback reports no TEXT_OVERFLOW error" ;; esac
  "${lint}" "${here}/circle-label.svg" >/dev/null 2>&1; check "a label next to a circle is not a container overflow" "$?" 0
else
  echo "skip layout check (puppeteer or Chrome not available)"
fi
exit "${fail}"
