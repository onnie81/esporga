#!/bin/bash
# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
# Compiles GLSL vertex shaders with a host build of Turnip on the noop DRM shim and writes the compiler's statistics
# of each vertex shader and binning-pass vertex shader as a tab separated line.
# Needs a Mesa build with -Dvulkan-drivers=freedreno -Dtools=drm-shim, glslangValidator and the Vulkan loader.
# usage: vsstat.sh <mesa build dir> <gpu id, e.g. 740> <out.tsv> <shader.vert>...
set -e
B=$(realpath "$1"); GPU=$2; OUT=$(realpath "$3"); shift 3
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
[ -x "$HERE/vsstat" ] || g++ -O1 -std=c++17 "$HERE/vsstat.cpp" -o "$HERE/vsstat" -lvulkan
{
  echo '#version 450'
  for i in $(seq 0 15); do echo "layout(location = $i) in vec4 i$i;"; done
  echo 'layout(location = 0) out vec4 c;'
  printf 'void main() { c = i0'
  for i in $(seq 1 15); do printf ' + i%d' "$i"; done
  echo '; }'
} > "$W/sum.frag"
glslangValidator -V --target-env vulkan1.1 -S frag -o "$W/sum.frag.spv" "$W/sum.frag" > /dev/null
L=()
for f in "$@"; do
  o="$W/$(basename "$f").spv"
  glslangValidator -V --target-env vulkan1.1 -S vert -o "$o" "$f" > /dev/null
  L+=("$o")
done
VK_ICD_FILENAMES=$B/src/freedreno/vulkan/freedreno_devenv_icd.x86_64.json \
LD_PRELOAD=$B/src/freedreno/drm-shim/libfreedreno_noop_drm_shim.so \
FD_GPU_ID=$GPU MESA_SHADER_CACHE_DISABLE=true \
  "$HERE/vsstat" "$W/sum.frag.spv" "${L[@]}" | sed "s#$W/##; s#\.spv\t#\t#" > "$OUT"
