#!/bin/bash
# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
# A gate over a list of states ("<game> <frame>" a line): per state and mode one batch <tag>-<mode>-<n>-<frame> with
# every core, so the cores always run side by side. A mode is <name>=<settings.env>; without modes, one mode "off".
# usage: submit_list.sh <device> <list> <tag> <cores a,b> <reps> <base settings.env> [<mode>=<settings.env> ...]
DEVICE=$1; LIST=$2; TAG=$3; CORES=$4; REPS=$5; BASE=$6; shift 6
HERE=$(cd "$(dirname "$0")" && pwd)
MODES=("$@"); [ ${#MODES[@]} -eq 0 ] && MODES=("off=")
i=0
while read -r game frame _; do
  [ -z "$game" ] || [ "${game:0:1}" = "#" ] && continue
  n=$(printf %03d $i)
  for m in "${MODES[@]}"; do
    name=${m%%=*}; extra=${m#*=}
    "$HERE/submit.sh" "$DEVICE" "$TAG-$name-$n-$frame" "$game" "$frame" "$CORES" "$REPS" "$BASE${extra:+,$extra}"
  done
  i=$((i + 1))
done < "$LIST"
