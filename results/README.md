# Reported benchmark results

These CSVs record aggregate results from the author's local JupyterLab experiments. They are not raw scenario exports or a fresh independent full rerun. The original reference and raw historical NPZ archives are not included; a new run rebuilds a compatible reference as necessary. Costs are expressed in benchmark model cost units; the currency year is not established.

## Deterministic annual reference

[reported_annual_reference.csv](reported_annual_reference.csv): QFHN v12 MOR-quarter, 52 weeks, 400 MW thermal spinning reserve and quarterly hydro energy budgets. Reported annual objective 153,915,199.38394, reference stage time 218.136779 s including MOR and seed construction. Annual schedule validation passed. The reference is a feasible heuristic solution, not an annual global optimum.

## Deterministic weekly holdout comparison

[reported_weekly_benchmark.csv](reported_weekly_benchmark.csv): eight weeks (5, 10, 17, 22, 29, 37, 43, 49) with common maintenance, individual unit parameters, boundary conditions and per-unit weekly hydro energy budgets. Both methods selected hourly hydro dispatch. HiGHS used a piecewise-linear quadratic-cost approximation, with exact quadratic ED/cost evaluation afterwards. All eight HiGHS runs stopped at the 60-second solver limit and returned validated incumbents.

The aggregate relative cost difference (QFHN minus HiGHS, divided by HiGHS) is +1.126%; reported optimization time ratio (HiGHS/QFHN) is 17.8036. These are unequal-quality solutions with different stopping criteria. The separate weekly comparison notebook is not included, and its weekly budgets/boundaries differ from flexible annual operation. No equivalent stochastic HiGHS benchmark has been completed.

## PPC v3 Monte Carlo pilot

[reported_mc_pilot_100.csv](reported_mc_pilot_100.csv): 100 equally weighted annual trajectories, seed 20261231, 8,736 hours per trajectory. Common maintenance and quarterly hydro budgets; only two independent 400 MW thermal-unit forced-outage paths (MTTF 1,100 h, MTTR 150 h, FOR 12%). No forced hydro outages, weather variability or compulsory spinning reserve. VOLL = 10,000 model cost units/MWh; scenario-wise foresight is allowed.

The recorded run reported 839.219782 s of summed scenario time and 827.896195 s of batch wall time excluding already completed work. A prior deterministic reference build took 218.136779 s. Their stage-time sum is 1,057.356561 s (10.57 s/scenario including the one-time reference build), not a separately measured end-to-end wall time. Hardware and exact dependency versions for the historical runs were not recorded here.

All 100 scenarios passed feasibility validation and attained both capacity-only shortage bounds within numerical tolerance. This establishes the smallest ENS and LOLH for those realized paths under the modeled constraints, not minimum production cost, causal operational performance, or converged reliability. The sample standard errors are 52.93956 MWh for EENS (30.8% relative) and 0.694081 h for LOLH (22.2% relative).

## Reproduction and comparison

The data preparation script reproduces the historical numerical inputs to numerical precision; byte signatures and regenerated economic schedules may differ (see [data notes](../data/README.md)). The provided smoke tests check numerical primitives without a full-year solve. A full independent rerun was not performed when preparing this repository.

For new comparative experiments, record hardware, versions, input signature, seed, model constraints, time limits and solution quality. Include one-time reference/model construction in end-to-end timing, separately report incremental scenario time, and allow both methods to reuse suitable data and computational structures. Match reserve, maintenance, hydro budgets, individual unit data, outages, boundary conditions, objective and foresight. Check Monte Carlo sampling error and use common random scenarios for paired evaluation.

The notebook exports new scenario summaries and results when run. Keep them separate from the reported aggregate CSVs.
