#!/bin/sh
# build.sh: write the step series and the merged figure (steps/pagedkv.svg).
# Needs SLIDE_ENGINE (the slide-engine checkout) in the environment.
D=$(cd "$(dirname "$0")" && pwd)
python3 "$D/paged_kv.py" "$D/steps"
