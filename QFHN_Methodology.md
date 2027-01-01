# QFHN methodological overview and notebook map

PPC builds on the author's quantized Hopfield unit-commitment research. The current implementation uses explicit analytical dispatch, state-space dynamic programming, Lagrangian relaxation and cost-reducing updates. The word QFHN identifies the development lineage; this version does not train a neural network.

## Deterministic reference: preparation P0–P5

The reference establishes the fixed common maintenance schedule and a feasible annual thermal/hydro starting point. It uses thermal spinning reserve of 400 MW and no unserved load.

| Cell | Main purpose |
|---|---|
| P0 | Locate input files and detect compatible reference file; skip construction if it exists (validation occurs later). |
| P1 | Set data, cost parameters, settings and MOR. Schedule outage blocks with capacity/energy screens and minimize equivalent weekly load squared. |
| P2 | Build hourly commitment feasibility and analytical ED, including a chronological reference trajectory and thermal memory. |
| P3 | Quarterly hydro energy allocation and coordinated thermal-group dynamic programming refinement. |
| P4 | Lagrangian relaxation, bundle iterations, feasible mixed-solution recovery, memoization and annual driver. |
| P5 | Construct, optimize, validate and export the deterministic reference archive and weekly/stage summaries. |

### Economic dispatch and chronology

The ED routine inverts the aggregate piecewise-linear marginal-cost-to-power curve for a fixed binary commitment, subject to output bounds. Chronological construction tracks each unit's previous status and capped ON/OFF duration. Local updates carry state across weeks; a continuation can be constrained by the next window's commitment.

### Lagrangian relaxation in reference construction

Relax hourly energy balance with unrestricted prices (lambda_t) and reserve inequalities with nonnegative multipliers (mu_t). At fixed prices, thermal subproblems decompose by unit with minimum-time state-space DP, convex dispatch and startup/shutdown transitions; hydro subproblems optimize bounded use of available energy. The dual supplies a lower bound for the particular relaxed, conditional window. A proximal bundle master combines previous supporting cuts, taking serious or null steps. Mixed trial schedules are recovered to feasibility, and subsequent group optimization searches coordinated thermal status changes. Conditional window bounds must not be summed and represented as a certified lower bound for the unconstrained full-year problem.

### Group refinement and hydro allocation

Reference group search updates a small subset of generators while the other unit states and hydro are held fixed. DP enumerates feasible state transitions and compares objective savings. Quarter-level water scheduling prioritizes avoided cost increments and uses per-unit limits (with integer maximum flow to construct allocation). These operations alternate. The reference is a heuristic; no claim is made that the global optimum has been attained.

## Stochastic adequacy: MC Cells 1–7

| Cell | Main purpose and key functions |
|---|---|
| 1 | Load input data, configure scenario count/seed, outage model and VOLL. Validate deterministic reference signature, power balance, capacity, minimum times, maintenance, cost and energy. |
| 2 | `generate_for_path`: stationary geometric UP/DOWN paths; independent `SeedSequence` streams; combine FOR and MOR; compute physical capacity lower bounds. |
| 3 | `economic_dispatch_batch_mc`, `economic_dispatch_hour_mc`, `transition_memory_mc`: analytical scarcity-aware ED, exact dispatch cache and availability-aware transitions. Includes focused numerical checks. |
| 4 | `recover_hour_mc`, `recover_annual_mc`, `validate_scenario_mc`: forward hourly recovery using reference and previous commitment; adjust candidates for forced-outage availability, minimum times and oversupply. |
| 5 | `solve_vertical_mc`, `allocate_hydro_quarter_mc`: for fixed thermal commitment, rank incremental hydro replacement values, enforce quarter budgets and plant power limits; maximum-flow allocation; rerun ED. |
| 6 | `evaluate_unit_scarcity_mc`, `solve_scarcity_mc`: local DP to revise one thermal unit around shortage hours, retaining other commitment and hydro; preserve suffix status/memory; accept combined cost and ENS savings. |
| 7 | `solve_scenario_mc`: run all paths; up to two additional hydro/thermal passes when necessary, retain incumbent on worse trial; aggregate indices, calculate sample uncertainty and write outputs. |

### Initial chronological recovery

At each hour, compute commitment bounds (availability and minimum-duration restrictions). Test clipped reference commitment, prior commitment and mandatory ON set. If a shortage remains, consider an all-available candidate and economic prefixes of available starts. Choose the lowest tested stage cost including VOLL. Trim reference hydro only when required to accommodate thermal minimum output. Future known demand provides a minimum-output guard. This is a constructive heuristic, not exhaustive UC.

### Hydro reallocation

With thermal commitment fixed, evaluate ED cost plus shortage penalty for each integer feasible hydro increment. While replacing shortage, an increment can be worth VOLL; beyond that, the value is avoided marginal thermal cost. The greedy ordering and subset-energy slack checks preserve feasibility for nonidentical plant availability. A bipartite flow graph has source-to-hydro-unit arcs bounded by quarterly energy, unit-to-hour arcs bounded by available hourly MW and hour-to-sink arcs bounded by the chosen total hydro in that hour. A successful maximum flow realizes the chosen total as individual plant output. It does not itself optimize the economic objective; the preceding value ranking determines the target.

### Scarcity-directed horizontal refinement

For an hour whose shortage exceeds the fixed-hydro physical capacity bound, examine available OFF thermal units. Each unit is tested over a local window extending up to its minimum up + down duration on both sides of the target. Precompute ED costs for ON/OFF, holding other units and hydro fixed. A state-space dynamic program includes switching costs and the forced-trip exception. The terminal state and memory preserve compatibility with the unchanged trajectory after the window. Accept an update only if it reduces total local objective and ENS. Select among trials by objective saving.

The refinement uses realized outages and is allowed to revise earlier hours, hence it estimates scenario-wise performance with foresight. It is not a real-time non-anticipating dispatch policy.

### Performance and outputs

Input-dependent ED curves are cached by commitment; exact hourly ED results are cached by commitment bytes, residual load and VOLL. Parameters must remain fixed while these caches are reused. Sequential scenarios deliberately share caches; parallel worker pools are proposed, not implemented. Re-run from a fresh kernel after modifying model data or parameters.

The final NPZ stores chronological load shedding and forced outage states, initial states and aggregate hydro and cost results; full annual commitment/dispatch for every scenario is not stored. All feasibility checks on those matrices occur inside the notebook before summary export.

## Verification strategy

1. Validate input dimensions, values, data signature and reference alignment.
2. Check controlled ED cases (feasible dispatch, shortage and zero generation) and forced/normal transition rules.
3. Validate each annual scenario: status, availability, output bounds, continuous memory, hydro budgets, power balance and hourly shortage lower bound.
4. Independently recalculate ENS and LOLH from stored shortage trajectories and verify weighted cost.
5. Report capacity-only bounds and sample uncertainty. A matching lower bound certifies the corresponding shortage quantity for that path, not the cost.
6. Compare time and solution quality with appropriate alternative methods using identical model assumptions. Do not equate solver failure on one machine with general impossibility.
