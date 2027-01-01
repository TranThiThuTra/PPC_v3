"""Recompute exported Monte Carlo metrics, not full commitment feasibility."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from check_release import FILES, find_data, input_signature, EXPECTED_SIGNATURE


def close(actual, expected, atol=1e-5, label="numeric consistency"):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=atol, err_msg=label)


def verify(path, allow_reconstructed=False):
    data = find_data()
    signature = input_signature(data)
    if not allow_reconstructed:
        assert signature == EXPECTED_SIGNATURE
    therm = pd.read_csv(data / FILES[0])
    hydro = pd.read_csv(data / FILES[1])
    load = pd.read_csv(data / FILES[2], header=None).to_numpy(float)[:364].ravel()
    T = len(load)
    E = hydro[[f"E_Q{q}" for q in range(1,5)]].to_numpy(int).T
    with np.load(path, allow_pickle=False) as z:
        assert z["input_signature"].item() == signature, "Different input data"
        assert np.array_equal(z["unit_names"], therm.Name.to_numpy(str))
        assert np.array_equal(z["hydro_names"], hydro.Name.to_numpy(str))
        dt = float(z["dt_hours"].item())
        voll = float(z["voll"].item())
        assert dt == 1.0 and np.isfinite(voll) and voll > 0
        ls = z["load_shedding"]
        assert ls.ndim == 2 and ls.shape[1] == T and len(ls) > 0
        N = len(ls)
        w = z["scenario_weights"]
        assert w.shape == (N,) and np.all(w >= 0) and np.all(np.isfinite(w))
        close(w.sum(), 1, 1e-10, "scenario weights")
        assert np.all(np.isfinite(ls)) and np.all(ls >= -1e-7)
        assert np.all(ls <= load[None,:]+1e-7)
        forced = z["forced_available"]
        mor = z["mor_thermal_available"]
        cap = z["mor_hydro_cap"]
        assert forced.shape == (N,T,len(therm))
        assert mor.shape == (T,len(therm)) and cap.shape == (T,len(hydro))
        assert np.all((forced == 0)|(forced == 1))
        assert np.all((mor == 0)|(mor == 1))
        derating = np.repeat([1., 1., .9, .9], T//4)
        assert np.all(np.isfinite(cap)) and np.all(cap >= 0)
        assert np.all(cap <= derating[:,None]*hydro.Pmax.to_numpy()[None,:]+1e-7)
        energy = z["hydro_energy"]
        assert energy.shape == (N,4,len(hydro)) and np.all(energy >= 0)
        assert np.all(energy <= E[None,:,:]+1e-7)
        # Quarterly energy cannot exceed availability times hour length.
        available_energy = cap.reshape(4,T//4,len(hydro)).sum(axis=1)*dt
        assert np.all(energy <= available_energy[None,:,:]+1e-7)
        lower = np.maximum(0., load[None,:] -
                           (forced.astype(bool)&mor[None,:,:].astype(bool)) @ therm.Pmax.to_numpy(float)
                           - cap.sum(axis=1)[None,:])
        assert np.all(ls >= lower-1e-7), "Shedding below physical capacity bound"
        ens = ls.sum(axis=1)*dt
        hours = (ls>1e-7).sum(axis=1)*dt
        ens_lb = lower.sum(axis=1)*dt
        hours_lb = (lower>1e-7).sum(axis=1)*dt
        close(z["annual_ens"], ens)
        close(z["annual_lolh"], hours, 1e-7)
        op = z["annual_operating_cost"]
        total = z["annual_total_cost"]
        assert op.shape == total.shape == (N,) and np.all(np.isfinite(op))
        close(total, op + voll*ens, 1e-3, "scenario total cost")
        eens = float(w@ens)
        lolh = float(w@hours)
        lolp = lolh/(T*dt)
        for key, val, tol in [
            ("eens",eens,1e-5), ("lolh",lolh,1e-7), ("lolp",lolp,1e-10),
            ("expected_operating_cost",w@op,1e-3),
            ("expected_shortage_cost",voll*eens,1e-3),
            ("expected_total_cost",w@total,1e-3)]:
            close(z[key].item(),val,tol,key)
    print("Scenarios:",N)
    print(f"EENS (MWh/modeled year): {eens:.5f}")
    print(f"Expected LOLH (h/modeled year): {lolh:.6f}")
    print(f"LOLP (%): {100*lolp:.8f}")
    print(f"Capacity-only EENS LB: {w@ens_lb:.5f}")
    print("ENS LB attained:",int(np.count_nonzero(np.abs(ens-ens_lb)<=1e-5)),"/",N)
    print("LOLH LB attained:",int(np.count_nonzero(np.abs(hours-hours_lb)<=1e-7)),"/",N)
    print("EXPORTED METRICS CHECK: PASSED")
    print("Note: archived arrays omit full dispatch/commitment trajectories; this is not a full schedule validation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--allow-reconstructed", action="store_true", help="Use the current data signature, still requiring an exact match to the result archive.")
    args = parser.parse_args()
    verify(args.archive, args.allow_reconstructed)
