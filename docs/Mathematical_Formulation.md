# Mathematical formulation

This document describes the implemented prototype rather than a more general, unimplemented model. The problem is a **single-area** chronological hydrothermal system with one-hour time steps. The deterministic reference and the Monte Carlo scenario model use different reserve settings.

## 1. Indices, decisions and exogenous inputs

| Symbol | Meaning |
|---|---|
| $t=1,\ldots,T$ | Hour, $T=52\times168=8736$, $\Delta t=1$ h |
| $g$, $j$ | Thermal and hydro unit indices, respectively |
| $q$ | One of four 13-week quarters, 2,184 h each |
| $s$ | Monte Carlo annual realization |
| $D_t$ | Demand (MW) |
| $u_{t,g}^s$ | Binary thermal commitment |
| $p_{t,g}^s$, $h_{t,j}^s$ | Thermal and hydro output (MW); hydro integer on the 1 MW grid |
| $r_{t,g}^s$ | Consecutive duration of current commitment, capped by the appropriate minimum time |
| $A_{t,g}^s$ | Thermal availability (binary), separate from commitment |
| $L_t^s$ | Unserved load (MW) |
| $y_{t,g}^s, z_{t,g}^s$ | Startup and shutdown indicators computed from status transitions |
| $E_{q,j}$ | Quarterly hydro energy limit (MWh) |

All thermal and hydro units are modeled individually. Commitment is a decision; availability is an exogenous constraint for a given realization. All inputs other than sampled outages are held fixed in the pilot.

## 2. Objective

For a fixed annual scenario, let $a_g,b_g,c_g$ denote respectively the **constant, linear and quadratic** coefficients in the Python implementation (`cost_a`, `cost_b`, `cost_c`). The input CSV maps these as $a_g=\texttt{c}$, $b_g=\texttt{b}+\texttt{Var\_OM}$, $c_g=\texttt{a}$.

```math
C_s =
\sum_{t=1}^T\sum_g\left[(a_g u_{t,g}^s+b_g p_{t,g}^s+c_g(p_{t,g}^s)^2)\Delta t
+ S_g y_{t,g}^s + Z_g z_{t,g}^s\right]
+ VOLL\sum_t L_t^s\Delta t .
```

The objective includes startup and shutdown costs $S_g,Z_g$. Hydro has no additional variable generation cost in the prototype. Fixed O&M, fuel-supply constraints, emissions and transmission losses are not in the objective. VOLL is an illustrative fixed 10,000 cost units/MWh. The code requires VOLL above all thermal marginal production costs and uses shortage repair designed to reduce ENS. This is a **heuristic solution of the coupled cost/adequacy problem**, not a certificate of optimal cost.

## 3. Constraints

Power balance:

```math
\sum_g p_{t,g}^s+\sum_j h_{t,j}^s+L_t^s=D_t,\qquad L_t^s\geq 0.
```

Thermal limits and availability:

```math
P_g^{\min}u_{t,g}^s\leq p_{t,g}^s\leq P_g^{\max}u_{t,g}^s,
\qquad u_{t,g}^s\leq A_{t,g}^s,\qquad u_{t,g}^s\in\{0,1\}.
```

Let $M_{t,g}$ be the planned-maintenance availability and $F_{t,g}^s$ the forced-outage availability. $A_{t,g}^s=M_{t,g}F_{t,g}^s$; overlap is counted once. Derive transitions from adjacent statuses: $y=1$ when 0 changes to 1, $z=1$ for 1 to 0. Transition memory acts as the state of a finite automaton:

- ON to OFF is allowed after minimum up time, or at an exogenous forced outage.
- OFF to ON requires minimum down time to have elapsed and current availability.
- An unchanged status advances capped duration by one hour; a switch resets duration to one.
- Known planned maintenance cannot interrupt minimum up time; forced outages can. Forced-outage hours count toward minimum down time.
- There is no imposed end-of-year cyclic state. No ramping, startup trajectories or transient engineering constraints are modeled.

Hydro:

```math
0\leq h_{t,j}^s\leq \overline H_{t,j},
\qquad \sum_{t\in q}h_{t,j}^s\Delta t\leq E_{q,j}.
```

Here $\overline H_{t,j}$ includes seasonal derating and planned maintenance. Hydro energy is finite but no reservoir volume, inflow chronology, pumping, cascade or state of charge is represented.

Reference-only spinning reserve:

```math
\sum_g(P_g^{\max}u_{t,g}-p_{t,g})\geq400\ \mathrm{MW}.
```

The deterministic reference has no load shedding. The MC model does **not** constrain spinning reserve or penalize its shortfall, so it is an adequacy pilot based on energy supply, not a security-constrained operational assessment.

## 4. Analytical dispatch

With commitment vector $u_t$ fixed, first obtain thermal net demand $d_t=D_t-\sum_j h_{t,j}$. If $d_t<\sum_g P_g^{\min}u_{t,g}$, the commitment is infeasible; shedding cannot repair excess minimum generation. If $d_t>\sum_gP_g^{\max}u_{t,g}$, set $L_t=d_t-\sum_gP_g^{\max}u_{t,g}$ and dispatch committed units at capacity.

Otherwise, since every $c_g>0$, the fixed-commitment ED has a convex quadratic objective. The KKT conditions for committed units give

```math
p_{t,g}=\operatorname{clip}\left(\frac{\lambda_t-b_g}{2c_g},P_g^{\min},P_g^{\max}\right).
```

The marginal price $\lambda_t$ is chosen so outputs sum to demand served by thermal units. Breakpoints in $\lambda$ occur at $b_g+2c_gP_g^{\min}$ and $b_g+2c_gP_g^{\max}$. Their aggregate load curve is piecewise linear, so inversion by search and interpolation avoids iterative bisection. In shortage hours the returned marginal value is VOLL. Startup costs do not affect ED for a fixed commitment; they affect commitment choice.

## 5. Planned maintenance and forced outages

The common maintenance calendar is a deterministic preprocessing step. A unit's MOR consists of contiguous whole weeks. The heuristic favors lower weekly equivalent demand by minimizing

```math
\sum_{w=1}^{52}\bigl(D^{\mathrm{peak}}_w+\text{unavailable MW}_w\bigr)^2 ,
```

subject to screening of peak capacity with the reserve and aggregate/per-subset quarterly hydro-energy needs. The initial schedule is improved by feasible one-unit moves. This is a local heuristic, not a globally optimal maintenance–dispatch co-optimization.

Only two 400 MW thermal units have sampled independent FOR in the pilot. The hourly two-state Markov chain has failure probability $1/MTTF$ while UP and repair probability $1/MTTR$ while DOWN. Its geometric holding times have the given means. The stationary down probability is

```math
q_f=\frac{MTTR}{MTTF+MTTR}=\frac{150}{1100+150}=0.12.
```

A stationary state at hour -1 supplies an initial elapsed age; the random stream evolves in calendar time, including during maintenance. Maintenance and outages combine through the availability mask. No forced hydro outages, correlated outages or weather uncertainty are sampled.

## 6. Capacity-only lower bounds and reliability quantities

For each hour, relaxing thermal commitment and minimum times and the hydro energy budget yields

```math
\underline L_t^s=\max\left(0,D_t-\sum_g A_{t,g}^sP_g^{\max}-\sum_j\overline H_{t,j}\right).
```

Every feasible modeled schedule must have $L_t^s\geq\underline L_t^s$. Thus summing this bound and counting positive bound hours give lower bounds on ENS and LOLH for the particular path. If the actual schedule reaches these bounds (within stated numerical tolerances), the minimum possible ENS and shortage-hours are attained for that realization. This does not imply that cost, maintenance, or the real-time policy is optimal.

For $N$ equally weighted trajectories:

```math
ENS_s=\sum_t L_t^s\Delta t,
\qquad LOLH_s=\sum_t\mathbf{1}(L_t^s>\epsilon)\Delta t,
```

```math
EENS=\frac{1}{N}\sum_s ENS_s,
\qquad E[LOLH]=\frac{1}{N}\sum_s LOLH_s,
\qquad LOLP=\frac{E[LOLH]}{T\Delta t}.
```

The notebook uses $\epsilon=10^{-7}$ MW and an ENS matching tolerance of $10^{-5}$ MWh. LOLH is expected shortage-hours per modeled 52-week year (not a count of days or outage events). LOLP is the fraction of modeled hourly periods with shortage averaged across scenarios; it is not the probability of a blackout.

The sample standard error is the annual-path sample standard deviation divided by $\sqrt{N}$. Use independent annual paths, not the total number of hours, as the sampling units. Expected operating cost is the sample mean excluding shortage penalty, and expected total cost adds $VOLL\times EENS$. Rare-event convergence and confidence intervals need further investigation.
