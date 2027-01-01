# PPC v3 — Probabilistic Production Cost Simulation for Power System Planning

**Research prototype | Tran Thi Thu Tra, PhD**

PPC simulates chronological hydrothermal operation and generation adequacy for power system planning. It builds on the author's earlier unit-commitment research, using analytical economic dispatch, Lagrangian relaxation, dynamic programming and QFHN-based schedule refinement. The Python implementation was developed with AI-assisted coding and benchmark testing by the author.

## Method

- Individual thermal-unit commitment and quadratic generation costs, including minimum up/down times and startup/shutdown costs.
- Annual planned-maintenance (MOR) scheduling and quarterly hydro energy allocation.
- A reusable deterministic QFHN reference, automatically constructed by the notebook if absent.
- Sequential Monte Carlo forced-outage paths, chronological commitment recovery, hydro reallocation and scarcity-directed thermal refinement.
- Scenario feasibility validation, capacity-only shortage lower bounds, reliability indices and expected cost including unserved-energy penalties.

```mermaid
flowchart TD
    A[Input data] --> B[Deterministic reference and maintenance]
    A --> C[Monte Carlo outage paths]
    B --> D[Scenario commitment and dispatch]
    C --> D
    D --> E[Hydro and thermal refinement]
    E --> F[Validate schedules]
    F --> G[LOLP, expected LOLH, EENS and expected cost]
```

## Quick start

Requires Python 3.12 (used for the original experiments), NumPy, pandas, SciPy and JupyterLab. No separate QFHN v12 notebook, PyPSA or HiGHS is required.

From the repository root, create a virtual environment:

```bash
python -m venv .venv
```

Activate it: Windows Command Prompt: `.venv\Scripts\activate.bat`; PowerShell: `.\.venv\Scripts\Activate.ps1`; macOS/Linux: `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
python scripts/prepare_rts96_inputs.py
python scripts/check_release.py --allow-reconstructed
python scripts/smoke_test.py --allow-reconstructed
python -m jupyterlab
```

Open `PPC_v3.ipynb` and run all cells in order. For a smaller pilot, set `N_SCENARIOS = 10` in MC Cell 1; the default is 100. Preparation P0–P5 builds a deterministic reference if `QFHN12_MOR_Quarter_Accurate_P1.npz` is absent. If an existing reference has a different input signature, move it out of the repository/data directory and rerun from a fresh kernel.

The first run includes deterministic optimization; subsequent runs with unchanged, compatible input may reuse the reference. The exact historical reference and dependency lockfile are not included, so regenerated schedules and timings may differ.

The notebook displays concise validation and stage summaries, plus Monte Carlo progress after the first scenario, every ten scenarios and at completion. Full weekly reference and scenario records are exported, rather than printed. MC Cell 7 exports scenario summaries and an NPZ archive. Recalculate the saved indices and cost:

```bash
python scripts/verify_mc_results.py PPC_v3_MC_100scenarios_seed20261231_VOLL10000.npz --allow-reconstructed
```

Use your actual output filename. This recalculates aggregate metrics and physical lower bounds from saved trajectories; the notebook itself validates complete schedules before export.

## Benchmark input: adapted one-area IEEE RTS-96

There are 26 thermal and six hydro units, with 3,105 MW and 300 MW of rated capacity respectively. Peak demand is 2,850 MW. The horizon is 8,736 hours (52 weeks), with four 13-week hydro energy budgets.

Original source: [University of Washington RTS-96 archive](https://www2.ee.washington.edu/research/pstca/rts/pg_tcarts.htm). The archive describes research and education as its intended use; see its [data policy](https://www2.ee.washington.edu/research/pstca/pg_tcaintro.htm). No raw or adapted third-party CSVs are distributed here. The preparation script retrieves the original tables on the researcher's machine and reconstructs the three PPC files using documented benchmark assumptions.

| Required file | Format |
|---|---|
| `RTS96_Thermal_26.csv` | 26 rows + header: `Name,Pmax,Pmin,Fixed_OM,Var_OM,Tup,Tdn,Sup,Sd,a,b,c` |
| `RTS96_Hydro_6.csv` | 6 rows + header: `Name,Pmax,Fixed_OM,E_Q1,E_Q2,E_Q3,E_Q4` |
| `RTS96_Load_365x24.csv` | 365 chronological rows × 24 hourly MW values; no header. The final row is not simulated. |

Tables 2–4 provide the load profiles; Tables 6–10 provide generation data, reliability, heat rates, startup inputs and cycling constraints. Full source links, units, economic assumptions and reconstruction details are in [data/README.md](data/README.md).

If direct download is unavailable, download those text tables manually and run `python scripts/prepare_rts96_inputs.py --source-dir path/to/source_tables`. If you already possess the exact historical CSVs, put all three in `data/` or the repository root and omit `--allow-reconstructed` to check their byte-level hashes.

## Reported results

The following are results recorded in the author's previous local runs, not results of an independent full rerun. Detailed assumptions, comparison limitations and aggregate CSVs are in [results/](results/README.md).

### Monte Carlo pilot: 100 annual paths

| Metric | Reported result |
|---|---:|
| Validated scenarios | 100/100 |
| Capacity-only ENS and LOLH lower bounds attained | 100/100 |
| EENS (MWh per modeled year) | 171.98563 |
| Expected LOLH (h per modeled year) | 3.13 |
| LOLP (% of modeled hours) | 0.03582875% |
| Expected operating cost (model cost units) | 158,782,115.49 |
| Expected total cost including unserved energy (model cost units) | 160,501,971.82 |
| Accumulated scenario time | 839.22 s |
| Historical deterministic reference preparation time | 218.14 s |
| Sum of these reported stage times | 1,057.36 s |
| Average including reference preparation (100 paths) | 10.57 s/path |

Only the two 400 MW units have sampled independent forced outages (FOR 12%, MTTF 1,100 h, MTTR 150 h). Illustrative VOLL is 10,000 cost units/MWh; compulsory spinning reserve is zero in the adequacy model and 400 MW in the deterministic reference. Matching physical shortage lower bounds establishes the minimum ENS and shortage-hours for those realized paths under the modeled constraints and foresight, not globally optimal production cost. The EENS relative standard error is approximately 31%.

### Earlier deterministic comparison

Eight holdout weeks of matched weekly hydrothermal cases:

| Metric | Refined QFHN | PyPSA + HiGHS |
|---|---:|---:|
| Sum of weekly objectives | 23,499,951.68 | 23,238,246.67 |
| Reported optimization time | 28.58 s | 508.84 s |
| Validated schedules | 8/8 | 8/8 |

HiGHS took 17.8 times the reported QFHN optimization time; QFHN's objective was 1.126% higher. HiGHS had a 60 s weekly solver limit. This is an earlier deterministic experiment with unequal-quality feasible solutions, not an equal-accuracy speed comparison or a Monte Carlo solver benchmark.

## Scope and further research

This release is configured for the adapted RTS-96 benchmark. Applying it to another power system requires adapting the notebook’s input dimensions, maintenance, hydro and outage parameters and revalidating the model. The current model is single-area and uses complete scenario foresight. It is a heuristic planning simulator, not a real-time operating policy, global cost-optimality certificate, or black-start/restoration simulator. It does not yet model wind, solar, stochastic hydrology, reservoirs with explicit water balances, storage state of charge, transmission constraints or correlated failures. Future work includes these extensions, parallel scenario evaluation, statistical convergence and integration with generation-expansion planning.

## Documentation and citation

- [Mathematical formulation](docs/Mathematical_Formulation.md)
- [Algorithm and notebook map](docs/QFHN_Methodology.md)
- [Input data and reconstruction](data/README.md)
- [Benchmark results and interpretation](results/README.md)

Please cite the software using [CITATION.cff](CITATION.cff) and acknowledge the original IEEE RTS-96 benchmark: C. Grigg et al., *IEEE Transactions on Power Systems*, 14(3), 1010–1020 (1999), [doi:10.1109/59.780914](https://doi.org/10.1109/59.780914).

Original source code and project documentation: [MIT licence](LICENSE). Third-party data and dependencies are not covered by this licence.
