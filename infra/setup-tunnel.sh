#!/bin/bash
# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
# Stores the Cloudflare tunnel token, typed at the prompt, in an environment file readable only by its owner.
# usage: setup-tunnel.sh [file]   default /etc/esporga/tunnel.env as root, else ~/.config/esporga/tunnel.env
set -eu
if [ $# -ge 1 ]; then
  F=$1
elif [ "$(id -u)" = 0 ]; then
  F=/etc/esporga/tunnel.env
else
  F=${XDG_CONFIG_HOME:-$HOME/.config}/esporga/tunnel.env
fi
D=$(dirname "$F")
mkdir -p "$D"
if git -C "$D" rev-parse --is-inside-work-tree > /dev/null 2>&1; then
  echo "$D is inside a git work tree; keep the token outside any repository" >&2
  exit 1
fi
read -rsp 'Cloudflare tunnel token: ' TOKEN
echo
[ -n "$TOKEN" ] || { echo 'no token given' >&2; exit 1; }
umask 077
printf 'TUNNEL_TOKEN=%s\n' "$TOKEN" > "$F.tmp"
mv "$F.tmp" "$F"
chmod 600 "$F"
if [ "$(id -u)" = 0 ] && id esporga > /dev/null 2>&1; then
  chown esporga: "$F"
fi
echo "token stored in $F"
