"""Run selected original notebook functions without executing the full benchmark."""
import argparse
import ast
from functools import lru_cache
import json

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow

from check_release import ROOT, FILES, find_data, input_signature, EXPECTED_SIGNATURE

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--allow-reconstructed", action="store_true")
args = parser.parse_args()
data = find_data()
if not args.allow_reconstructed:
    assert input_signature(data) == EXPECTED_SIGNATURE
thermal = pd.read_csv(data / FILES[0])
n_units = len(thermal)
p_min = thermal.Pmin.to_numpy(float)
p_max = thermal.Pmax.to_numpy(float)
cost_a = thermal.c.to_numpy(float)
cost_b = (thermal.b + thermal.Var_OM).to_numpy(float)
cost_c = thermal.a.to_numpy(float)
startup_cost = thermal.Sup.to_numpy(float)
shutdown_cost = thermal.Sd.to_numpy(float)
min_up = thermal.Tup.to_numpy(int)
min_down = thermal.Tdn.to_numpy(int)
VOLL, DT_HOURS, TOL_MC = 10000.0, 1.0, 1e-7
ed_curve_cache_mc = {}

# Extract only these top-level definitions, retaining decorators and original code.
wanted = {"generate_for_path", "_ed_feasible_batch_mc", "economic_dispatch_batch_mc",
          "_ed_cached_mc", "economic_dispatch_hour_mc", "stage_cost_mc",
          "transition_memory_mc", "allocate_hydro_quarter_mc"}
nb = json.loads((ROOT / "PPC_v3.ipynb").read_text(encoding="utf-8"))
found = set()
for cell in nb["cells"]:
    if cell["cell_type"] != "code":
        continue
    for node in ast.parse("".join(cell["source"])).body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), "<notebook>", "exec"), globals())
            found.add(node.name)
assert found == wanted

u = np.zeros(n_units, dtype=int)
i = int(np.flatnonzero(thermal.Name == "U400_01")[0])
u[i] = 1
load = (p_min[i] + p_max[i]) / 2
p, lam, cost, ls = economic_dispatch_hour_mc(u, load)
assert np.isclose(p.sum(), load) and ls == 0
assert np.isclose(lam, cost_b[i] + 2 * cost_c[i] * p[i])
assert np.isclose(cost, cost_a[i] + cost_b[i]*p[i] + cost_c[i]*p[i]**2)
p, lam, cost, ls = economic_dispatch_hour_mc(u, p_max[i]+50)
assert np.isclose(p.sum(), p_max[i]) and ls == 50 and lam == VOLL
p, lam, cost, ls = economic_dispatch_hour_mc(np.zeros(n_units, int), 50)
assert np.all(p == 0) and cost == 0 and ls == 50
economic_dispatch_hour_mc(u, load)
assert _ed_cached_mc.cache_info().hits >= 1
print("Analytical dispatch, scarcity and cache: PASSED")

j = int(np.flatnonzero(thermal.Name == "U197_01")[0])
prev = np.zeros(n_units, int)
prev[j] = 1
ages = min_down.copy()
ages[j] = 1
available = np.ones(n_units, bool)
off = prev.copy()
off[j] = 0
assert transition_memory_mc(prev, ages, off, available, available) is None
forced = available.copy()
forced[j] = False
new_age = transition_memory_mc(prev, ages, off, available, forced)
assert new_age is not None and new_age[j] == 1
assert transition_memory_mc(prev, ages, off, forced, available) is None
assert transition_memory_mc(off, new_age, prev, available, available) is None
new_age[j] = min_down[j]
restarted = transition_memory_mc(off, new_age, prev, available, available)
assert restarted is not None and restarted[j] == 1
print("Minimum-time / forced-outage transitions: PASSED")

args = (8736, 0.12, 1100.0, 150.0)
a = generate_for_path(np.random.default_rng(100), *args)
b = generate_for_path(np.random.default_rng(100), *args)
assert a[0].shape == (8736,) and a[0].dtype == bool
assert np.array_equal(a[0], b[0]) and a[1:] == b[1:] and a[2] >= 1
print("Seeded sequential forced-outage generation: PASSED")

h, dispatch = allocate_hydro_quarter_mc(
    np.array([0,0]), np.array([1,1]), np.array([[3.],[2.]]),
    np.array([[1,0],[0,1]]), np.array([1,1])
)
assert np.array_equal(h, [1,1])
assert np.array_equal(dispatch, [[1,0],[0,1]])
print("Hydro allocation with non-identical availability: PASSED")
print("SMOKE TEST: PASSED (selected actual notebook functions only)")
