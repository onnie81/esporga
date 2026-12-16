#!/bin/bash
# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
# One batch of one state on one device: every core in the batch, the env of the settings files and any extra K=V.
# usage: submit.sh <device> <batch> <game> <frame> <cores a,b> <reps> <settings.env>[,<settings.env>...] [K=V ...]
# env: ESPORGA_HOME (data dir), ESPORGA_SERVER (esporga.py), ESPORGA_CORES (cores dir), ESPORGA_DRIVER, ESPORGA_PRIORITY
set -e
DEVICE=$1; BATCH=$2; GAME=$3; FRAME=$4; CORES=$5; REPS=$6; SETTINGS=$7; shift 7
HERE=$(cd "$(dirname "$0")" && pwd)
SERVER=${ESPORGA_SERVER:-$HERE/../server/esporga.py}
ARGS=()
for f in ${SETTINGS//,/ }; do
  while IFS= read -r line; do
    line=${line%%#*}; line=$(echo "$line" | xargs)
    [ -n "$line" ] && ARGS+=(--env "$line")
  done < "$f"
done
for kv in "$@"; do ARGS+=(--env "$kv"); done
[ -n "$ESPORGA_CORES" ] && ARGS+=(--cores-dir "$ESPORGA_CORES")
[ -n "$ESPORGA_DRIVER" ] && ARGS+=(--drivers "$ESPORGA_DRIVER")
python3 "$SERVER" submit --device "$DEVICE" --game "$GAME" --state "$FRAME" --cores "$CORES" --reps "$REPS" \
  --frames 450 --shots 40,420 --priority "${ESPORGA_PRIORITY:-0}" "${ARGS[@]}" --batch "$BATCH" | tail -1
