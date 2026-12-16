<!-- Copyright © 2026 Danele Murua -->
<!-- SPDX-License-Identifier: MIT -->

# Esporga

Esporga is a device lab for regression testing emulator cores. It plays the same save states with different builds
of a libretro core on phones, handhelds and PCs, records the time of every frame and takes screenshots, so two
builds can be compared for speed and for whether they draw the same pictures.

The name is Catalan and Valencian for pruning (from *esporgar*, to prune). The lab is there to find the changes that
make an emulator slower or change what it draws, so they can be cut out.

It was built for the Azahar 3DS emulator. Everything specific to Azahar is in `azahar/`; the server, the runner and
the agents only deal with libretro cores, save states and environment settings.

## Repositories

This repository ties the others together as submodules.

| Path | Repository | Content |
|---|---|---|
| `server/` | [esporga-server](https://github.com/onnie81/esporga-server) | Job server and command line. Python, standard library, SQLite. |
| `runner/` | [esporga-runner](https://github.com/onnie81/esporga-runner) | Headless libretro host that runs one job and logs frame times and screenshots. C++, for Android, Linux and Windows. |
| `agents/` | [esporga-agents](https://github.com/onnie81/esporga-agents) | What runs on the devices: an Android app, a Linux and Windows agent, a SpruceOS package for TrimUI handhelds. |
| `azahar/` | [esporga-azahar](https://github.com/onnie81/esporga-azahar) | Harness patches for the Azahar libretro core, core build scripts, the pipeline that makes goldens, and the regression harness that follows Azahar releases and master, with its results website. |
| `tools/` | here | Scripts to submit gates and read results. |
| `settings/` | here | Environment sets for runs. |
| `infra/` | here | Running the server behind a Cloudflare tunnel. |
| `docs/` | here | How the pieces fit. |

```
git clone --recursive https://github.com/onnie81/esporga
```

## What you provide

- A Linux machine for the server, with Python 3.11 or later and a Cloudflare tunnel. The server listens on 127.0.0.1
  only.
- Your own dumps of the games, in the server's ROM folder. A job names its ROM; a device that has its own copy uses
  it. For each registered device the operator decides whether the server may send it ROMs: if so, the server uploads
  a ROM the device lacks into the folder chosen at install; if not, the device must already have it.
- Goldens: the save states and reference pictures to test with. None are included. You make them from your own
  dumps with the pipeline in `azahar/`.

## Setting up

1. Server and tunnel: `infra/README.md`.
2. Agents on the devices, enrolled with the code they show: `agents/README.md`.
3. Cores to test: `azahar/README.md` builds patched Azahar cores for each platform.
4. Goldens: `azahar/docs/goldens.md`.
5. A gate and its results: `tools/README.md`.

A gate compares two cores on a list of states:

```
export ESPORGA_HOME=/var/lib/esporga ESPORGA_CORES=/var/lib/esporga/cores
tools/submit_list.sh thor states.txt g1 base,patched 3 settings/thor-gate.env off= a1=settings/gpu-1-ahead.env
tools/pairsum.py g1-off- base patched
```

`docs/architecture.md` describes the jobs, the results and how the tools measure.

`tests/smoke.sh` runs the tools against a local server and the server's test agent.

## License

MIT, for this repository and the four others. A core built with the patches in `azahar/` is still Azahar and stays
under Azahar's license (GPLv3 or later).
