#!/bin/bash
# the whole thing, from nothing: bash tools/models/ownproj/run.sh <empty work folder>   (about 10 minutes, ~500 MB there)
# then: python3 tools/build_fgproj.py --ours
set -e
H=$(cd "$(dirname "$0")" && pwd); export SITE=$(cd "$H/../../.." && pwd); mkdir -p "$1/raw" "$1/v"; cd "$1"
python3 "$H/fetch.py"; python3 "$H/people.py"; python3 "$H/ctx.py"; python3 "$H/il.py"
cp "$H"/*.py v/; cp people.json v/; ln -sfn ../raw v/raw; cd v
python3 aug.py; python3 s1.py; python3 final.py; python3 out.py; python3 look.py; cp ours.json "$H/ours-2027.json"
