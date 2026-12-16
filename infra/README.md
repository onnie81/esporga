<!-- Copyright © 2026 Danele Murua -->
<!-- SPDX-License-Identifier: MIT -->

# Running the lab server

The server listens on 127.0.0.1 only. Devices reach it through a Cloudflare tunnel; no port is opened on the host,
and ports 80 and 443 are never exposed directly.

| File | Use |
|---|---|
| `systemd/esporga-server.service` | The server as a system service |
| `systemd/esporga-tunnel.service` | cloudflared, reading the tunnel token from `/etc/esporga/tunnel.env` |
| `esporga.env.example` | Server environment, for `/etc/esporga/esporga.env` |
| `setup-tunnel.sh` | Asks for the tunnel token and stores it in an environment file with mode 0600 |
| `supervise.sh` | Keeps the server and the tunnel running on hosts without systemd |

## With systemd

The units expect this repository at `/opt/esporga` (server at `/opt/esporga/server/esporga.py`), Python 3.11 at
`/usr/bin/python3` and cloudflared at `/usr/bin/cloudflared`. Edit `ExecStart` if yours differ.

```
sudo useradd --system --home /var/lib/esporga --create-home esporga
sudo install -d -m 755 /etc/esporga
sudo install -m 644 infra/esporga.env.example /etc/esporga/esporga.env
sudo install -m 644 infra/systemd/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now esporga-server
```

Then the tunnel:

1. In the Cloudflare dashboard, create a tunnel (Zero Trust, Networks, Tunnels) and give it a public hostname whose
   service is `http://127.0.0.1:8790`.
2. Store its token. The script prompts for it, so it does not end up in your shell history:
   ```
   sudo infra/setup-tunnel.sh
   sudo systemctl enable --now esporga-tunnel
   ```
3. Check: `curl https://<your hostname>/v1/ping` answers `{"ok": true}`.

To update in place: `git -C /opt/esporga pull --recurse-submodules`, then `sudo systemctl restart esporga-server`.
The database and results in `ESPORGA_HOME` are kept.

## Without systemd

```
infra/setup-tunnel.sh
ESPORGA_SERVER=$PWD/server/esporga.py ESPORGA_HOME=$PWD/data setsid nohup infra/supervise.sh > /dev/null 2>&1 &
```

Logs go to `$ESPORGA_HOME/logs`. Set `CLOUDFLARED` if cloudflared is not on `PATH`.

## Enrolling devices

1. Install an agent on the device and give it the tunnel's URL. The agent shows a six-character code.
2. On the server, with the same environment as the service:
   ```
   set -a; . /etc/esporga/esporga.env; set +a
   python3 /opt/esporga/server/esporga.py devices
   python3 /opt/esporga/server/esporga.py approve K7PX2M --name thor --send-roms
   ```
   `--send-roms` lets the server upload ROMs from `ESPORGA_ROMS` to this device when it lacks them. Leave it out for a
   device that must only use its own copies. Change it later with `device thor --send-roms on|off`.
3. The agent picks up its token on its next contact and starts polling for jobs.
