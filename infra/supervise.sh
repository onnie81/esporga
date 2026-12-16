#!/bin/bash
# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
# Keeps the Esporga server (127.0.0.1) and its Cloudflare tunnel running, for hosts without systemd.
# usage: ESPORGA_SERVER=<path of esporga.py> setsid nohup supervise.sh > /dev/null 2>&1 &
# env: ESPORGA_HOME (./data), ESPORGA_PORT (8790), ESPORGA_LOGS ($ESPORGA_HOME/logs),
#      ESPORGA_TUNNEL_ENV (~/.config/esporga/tunnel.env, written by setup-tunnel.sh), CLOUDFLARED (cloudflared)
set -u
: "${ESPORGA_SERVER:?set ESPORGA_SERVER to the path of esporga.py}"
export ESPORGA_HOME=$(realpath -m "${ESPORGA_HOME:-data}")
PORT=${ESPORGA_PORT:-8790}
LOGS=${ESPORGA_LOGS:-$ESPORGA_HOME/logs}
export ESPORGA_TUNNEL_ENV=${ESPORGA_TUNNEL_ENV:-${XDG_CONFIG_HOME:-$HOME/.config}/esporga/tunnel.env}
export CLOUDFLARED=${CLOUDFLARED:-cloudflared}
mkdir -p "$LOGS"
keep() {
  local name=$1; shift
  while true; do
    echo "$(date -u +%FT%TZ) start $name" >> "$LOGS/supervisor.log"
    "$@" >> "$LOGS/$name.log" 2>&1
    echo "$(date -u +%FT%TZ) $name exited $?" >> "$LOGS/supervisor.log"
    sleep 5
  done
}
keep server python3 "$ESPORGA_SERVER" serve --port "$PORT" &
keep tunnel bash -c 'set -a; . "$ESPORGA_TUNNEL_ENV"; set +a; exec "$CLOUDFLARED" tunnel --no-autoupdate --protocol http2 --metrics 127.0.0.1:0 run' &
wait
