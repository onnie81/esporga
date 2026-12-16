# Architecture

## Pieces

```
 submit scripts ──> server (127.0.0.1) <── cloudflared tunnel <── agents on devices ──> runner + core
                      │                                                │
                      └── data/: esporga.db, results/<job>/            └── ROM folder, cached cores and states
```

- The server keeps a queue of jobs in SQLite and hands them to devices that poll for them.
- An agent enrolls once with a code that the server owner approves, then polls with its token. For each job it
  downloads what it does not have (core, save state, driver), starts the runner and uploads the results.
- ROMs come from the server's ROM folder. A device uses its own copy when it has one. The operator decides per
  registered device whether the server may send it ROMs; for those devices the server uploads a missing ROM into the
  folder chosen at install, and can also send a device a list of ROMs ahead of the jobs that need them.
- The runner is a headless libretro frontend. It loads the core and the game, loads the save state at a fixed
  frame, plays the frames the job asks for, logs the time of every frame and saves the screenshots asked for.

## A job

A job is one run of one core on one state:

- the core, by name, from the server's cores directory
- the golden game and the frame of the state
- how many frames to play and which to screenshot
- the env and core options of the run
- the driver, on devices that can switch GPU drivers

`submit` makes one job per core and repetition, interleaving the cores, plus a warm-up run of each core that is not
counted (`rep` -1). A batch is all the jobs of one submit.

## Results

`results/<job id>/` holds what the agent uploaded:

| File | Content |
|---|---|
| `frames.log` | One line a frame: frame number and its time in microseconds. |
| `shot_<frame>.png` | The screenshots. |
| `telemetry.csv` | Temperatures, CPU and GPU clocks during the run. |
| `runner.log` | The runner's and the core's log. |
| `perf.log` | The core's own counters, if it writes any. |

Other files appear when the core is built with measuring patches (`trace.txt`, `wprof.txt`).

## Measuring

The tools take the mean frame time from frame 61 on, so the load and the first frames after it do not count, and
average it over the repetitions. Cores to be compared go in the same batch so they run back to back on the same
device. Two builds of the same emulator are compared at the same settings; different emulators are compared each at
its own defaults, with only the harness settings set (`settings/defaults.env`), because they do not read the same
settings.

Pictures are compared by hash: same or different. A build that is meant to give the same pictures as another must
match it in every state.

## Goldens

A golden is a game's set of save states and reference pictures, made with the pipeline in esporga-azahar from your
own dump of the game. See `azahar/docs/goldens.md` for the format and how to make them.
