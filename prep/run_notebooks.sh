#!/usr/bin/env bash
# Execute every notebook top to bottom (blank stubs) into a temp folder.
set -euo pipefail
cd "$(dirname "$0")/.."
out="$(mktemp -d)"
for nb in *.ipynb solutions/*.ipynb; do
  [ -e "$nb" ] || continue
  jupyter nbconvert --to notebook --execute --ExecutePreprocessor.timeout=600 \
    --output-dir "$out/$(dirname "$nb")" "$nb" >/dev/null 2>&1 \
    && echo "OK   $nb" || { echo "FAIL $nb"; exit 1; }
done
echo "all notebooks executed (outputs in $out)"
