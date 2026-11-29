#!/bin/bash
# 使い方: step.sh <tag> <番号> <コードのファイル>  → res_N.json を表示し、view_N.png を同じフォルダに落とす
set -e
TAG=$1; N=$(printf %04d $2); SRC=$3; R=DiceKakumei/landscape-3d-cloud-pilot
D=$(dirname "$0")/$TAG; mkdir -p "$D"
cp "$SRC" "$D/cmd_$N.py"
gh release upload "$TAG" "$D/cmd_$N.py" -R $R --clobber >/dev/null
for i in $(seq 1 90); do
  if gh release view "$TAG" -R $R --json assets --jq '.assets[].name' | grep -q "res_$N.json"; then
    gh release download "$TAG" -R $R -p "res_$N.json" -p "view_$N.png" -p "extra_*" -D "$D" --clobber 2>/dev/null || true
    cat "$D/res_$N.json"; exit 0
  fi
  sleep 5
done
echo TIMEOUT; exit 1
