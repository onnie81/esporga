# tools

Scripts to submit gates and read their results. They read the server's data directory from `ESPORGA_HOME`
(default `./data`): `esporga.db` and `results/<job id>/`.

Batches are named `<tag>-<mode>-<n>-<frame>`: one batch per state and mode, with every core of the comparison in
it, so the cores run side by side on the same device in the same conditions.

## Submitting

| Script | Use |
|---|---|
| `submit.sh` | One batch: one state, one device, the cores to compare, settings files and extra `K=V` env. |
| `submit_list.sh` | A gate: every state of a list, in one or more modes. |

```
export ESPORGA_HOME=/srv/esporga/data ESPORGA_CORES=/srv/esporga/cores ESPORGA_PRIORITY=50
tools/submit_list.sh thor states.txt g1 core-a,core-b 3 settings/thor-gate.env \
    off= a1=settings/gpu-1-ahead.env
```

`states.txt` has one `<game> <frame>` a line, where `<game>` is a golden directory name and `<frame>` one of its
states. The `settings/` files are env lists; `defaults.env` sets only what the harness needs, so different
emulators can be compared at their own defaults.

## Results

| Script | Use |
|---|---|
| `pairsum.py` | Two cores in the same batches: mean frame time per state, the ratio, whether the pictures match. |
| `coresum.py` | Any number of cores in the same batches: each core's rep means and the speedup over a base core. |
| `rfx.py` | Any columns of `<batch prefix>:<core>`, from different gates: per state means and median ratios. |
| `xcmp.py` | One core in two gates, mode by mode. |
| `xshots.py` | One core in one gate against another core in another gate: per state means, the ratio, whether the pictures match. |
| `perfdoc.py` | A Markdown comparison of several builds from a spec file (see `settings/compare-example.json`, and `settings/thor-performance.json` for the one in thor-master-gt), with the screenshots that differ from the reference build's drawn in a folder beside it. |
| `shotdiff.py` | How the screenshots of runs differ from a reference run's: share of pixels and PSNR, and a picture of both with where they differ. |
| `repvar.py` | How many different pictures the runs of each core give for the same state. |
| `gpuclock.py` | Per run, the frame time against the GPU clock and busy share from the telemetry, then per gate and core. A core that gives the GPU less work can get a lower clock from the governor, and a state that waits on the GPU then runs slower. |
| `inv.py` | What has run on a device, by core and settings. |

## Profiles and traces

These read files that the measuring patches of esporga-azahar write next to the results.

| Script | Reads | Use |
|---|---|---|
| `z0sum.py` | GPU stats lines (`AZAHAR_GPU_STATS`) | Guest waits, GPU thread busy and idle time per frame. |
| `gtrace.py` | `trace.txt` (`p_d_gtrace`) | Hand-offs between the emulated CPU and the GPU thread. |
| `schedsum.py` | `trace.txt` (`p_d_gtrace`) | Run time and run queue wait of each thread. |
| `spinwin.py` | `[spinwin]` log lines (`p_d_spinlog`) | Per run, the GPU queue's spin windows and the ones that stopped the spin. |
| `vsdump.py` | `[vsdump]` log lines (`p_d_vsdump`) | The vertex programs of a batch as files, for studying the shader generator offline. |
| `vsstat/vsstat.sh`, `vsstat/vsstat_cmp.py` | GLSL vertex shaders | Turnip's compiler statistics of each vertex shader and its binning pass shader (instructions, registers, waves), compiled on the host with a Mesa build on the noop DRM shim; `vsstat_cmp.py` compares two variants of each shader. |
| `wprof.py`, `wagg2.py` | `wprof.txt` (`p_h_wprof`) | Where every thread spent the wall time of slow frames. Needs the core with symbols and `llvm-symbolizer` (`LLVM_BIN`). |
