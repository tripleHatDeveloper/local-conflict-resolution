# Scaling of exact conflict resolution on synthetic flow grids

Scripts, raw results and merged tables of the scaling study of the paper (Section "Verification and scaling of exact resolution"): time to a verified minimum-cardinality removal set on grids of side n (n x n parcels, up to side 200 and 11,956 estimates).

All commands are run **from the repository root**. The scripts of this folder import their modules (`synth.py`, `structures.py`, `graded.py`, `solvers_cmp.py`) from this folder: these are the copies used for the reported runs, and they differ from the earlier versions in `code/`.

## Methods and their names in the paper

| letter | name in the paper | what it does |
|---|---|---|
| A | GE | enumerates all minimal conflicts of the whole instance (MARCO), then a minimum hitting set (MaxSAT) |
| B | GL | global loop started without any conflict: minimum hitting set (RC2), one global SAT check, shrink the returned core to a conflict, repeat |
| C | WI | MaxSAT (RC2) on the whole instance |
| D | LD | local discovery of all minimal conflicts in the covers of thickness 2 of a C-structure (cores of radius `--core-radius`, default 2), then the global loop |
| F | +SH | D with the hitting sets computed by splitting the collection of conflicts into independent components |
| H | +NM | F in which the conflicts returned by the global checks are used without being minimised |
| I | LR_k | local resolution: in every cover of thickness k (`--thickness`, default 2) a loop of local hitting set and local check, then global verification; k = 2 gives LR_2 and k = 4 gives LR_4 |
| E, G | (ablations) | E: local MaxSAT with the original global loop; G: local shrinking of the cores; mentioned in one sentence in the paper |

Every method returns a verified minimum-cardinality removal set, so their optima must agree; `merge_results.py` checks this (77 instances with at least two finished methods, 0 disagreements).

## Instances

Instances are generated from their seed (`20000 + seed`) by `synth.py`, with noise 2 and estimate density 0.2, so there is no data to download. Sides 8 to 200; five instances per size up to side 64, three at sides 72 to 120, one or two from side 140.

## Setup

Python 3.10 or later.

```
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r scaling/requirements.txt
```

The reported runs used Python 3.14.7, python-sat 1.9.dev17 and CaDiCaL 1.5.3 on a workstation (Intel Core i7-10750H, 2.6 GHz, six cores, 32 GB of RAM, Windows 10), one run at a time. If your python-sat has no CaDiCaL, use `--solver glucose4`.

## Check the installation (about one minute)

```
python scaling/run_scaling.py --sizes 8,10 --seeds 0-1 --limit 60 --ab-limit 20 --core-radius 2 --out results/scaling/check.json
python scaling/merge_results.py results/scaling/check.json --reference scaling/reference_results.json --outdir results/scaling/check
```

The output must report `0 different` in the comparison with the reference runs and `0` disagreements on the optimum.

## Reproduce the tables from the raw results (a few seconds)

```
python scaling/merge_results.py results/scaling/raw/*.json --reference scaling/reference_results.json --outdir results/scaling/merged
```

writes in `results/scaling/merged/`:

* `tab_scaling_resolution.tex`: median time per size and method (columns A to I; the column I is the thickness given by `--thickness`);
* `scaling_summary.md`: the same table with ratios to method C, peak memory, the breakdown of the time (local formulas, hitting sets, SAT checks), the number of global SAT calls, the medians for each thickness of method I, and the checks (agreement of the optima, errors, comparison with the reference runs);
* `scaling_text.tex`: a draft of the results paragraph with the numbers filled in.

## Run the experiments again (hours to days)

Every run is a separate process with a hard time limit. The result file is rewritten after each run and the runs already in it are skipped, so a script can be stopped and restarted. Status `ok` is a finished run, `timeout` means that the limit was reached, and `error` that the process ended without a result, usually for lack of memory. The largest run (method C at side 200) took 8,721 s with a peak memory of 21.5 GB; use a machine with at least 32 GB for sides 180 and 200.

Plans: `existing` (sides 8 to 100), `extra` (sides 18, 20, 56, 72), `new` (sides 120 to 200). Limits used: 600 s for A and B (`--ab-limit`), 7,200 s per run for the other methods up to side 100 and 28,800 s above (`--limit`).

```
# global baselines A and B (not run above side 100)
python -u scaling/run_scaling.py --plan all --methods AB --ab-limit 600 --out results/scaling/raw/ab.json

# C, whole-instance MaxSAT
python -u scaling/run_scaling.py --plan existing --methods C --out results/scaling/raw/c_existing.json
python -u scaling/run_scaling.py --plan extra --methods C --out results/scaling/raw/c_extra.json
python -u scaling/run_scaling.py --plan new --methods C --seeds 0 --limit 28800 --out results/scaling/raw/c_new.json

# levels of locality D, F, H (replace the letter and the file name)
python -u scaling/run_scaling.py --plan existing --methods D --core-radius 2 --out results/scaling/raw/D_existing.json
python -u scaling/run_scaling.py --plan new --methods D --seeds 0 --limit 28800 --core-radius 2 --out results/scaling/raw/D_new.json

# local resolution I with covers of thickness k
python -u scaling/run_scaling.py --plan new --methods I --thickness 4 --seeds 0 --limit 28800 --out results/scaling/raw/I_new_k4.json
```

Other options: `--sizes 160,200 --seeds 0-2`, `--rerun-timeouts`, `--dry-run` (prints the plan).

## Raw results (`results/scaling/raw/`)

| files | method | sides | instances |
|---|---|---|---|
| `ab.json` | A, B | 8 to 100 | seeds 0 to 4 |
| `c_existing.json`, `c_extra.json`, `c_new.json` | C | 8 to 100, 18 to 72, 120 to 200 | seeds 0 to 4 (seed 0 for the new sizes) |
| `D_*.json`, `E_*.json`, `F_*.json` | D, E, F | `existing`, `extra`, `new` as above | same |
| `G_existing.json`, `G_extra.json` | G | 8 to 100, 18 to 72 | seeds 0 to 4 |
| `H_existing.json`, `H_extra.json`, `H_new.json` | H | 8 to 100, 18 to 72, 120 to 200 | same |
| `C_s12_120.json`, `D_s12_120.json`, `F_s12_120.json`, `H_s12_120.json` | C, D, F, H | 120 | additional instances (seeds 1 and 2) |
| `C_s1_160.json`, `H_s1_160.json` | C, H | 160 | additional instance (seed 1) |
| `I_k2.json`, `I_k4.json`, `I_k6.json`, `I_k8.json` | I with thickness 2, 4, 6, 8 | 32 to 64 | seeds 0 to 2 (thickness study) |
| `I_new_k2.json`, `I_new_k4.json`, `I_new_k6.json` | I | 80 to 200 (100 to 140 for k = 6) | seed 0 |
| `I_s12_k2.json`, `I_s12_k4.json`, `I_s1_160_k4.json` | I | 100 to 120; 160 | additional instances |

Recorded for every run: `time`, `opt` (the optimum), `estimates`, `peak_mb`, `limit`, `solver` and the machine description. For B, D and E also `build_time`, `hit_time`, `check_time`, `rounds`, `calls`, `conflicts`; for A `enum_time`; for D and E `local_time`, `parts`, `local_conflicts`; for F, G and H the number of components and of global SAT calls. Times are wall-clock seconds of the solving work, including the generation of the clauses and, for the local methods, the local discovery; the generation of the grid is not counted.

`scaling/reference_results.json` holds the finished runs of A, B, C and D (sides 8 to 100) made on another machine. The merge script uses it only to check that your instances are identical to those (same number of estimates, same optimum) and to report how much faster or slower your machine is.

## Pilot of the RC2 options

`scaling/rc2_pilot.py` compares the options of RC2 (default, `adapt`, `exhaust`, `minz`, and `exhaust` with `minz`) on one whole-instance problem (`python scaling/rc2_pilot.py 48`). The paper uses RC2 with its default configuration, which was the fastest of the options tested on a pilot instance. The pilot is not part of the reported experiments.
