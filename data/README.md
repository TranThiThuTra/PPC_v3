# Adapted RTS-96 benchmark inputs

PPC uses an adapted one-area RTS-96 case with individual generating units and no modeled transmission network. The script reconstructs the numerical inputs from the original source tables and the benchmark assumptions described below.

| File | Dimensions | Interpretation |
|---|---|---|
| `RTS96_Thermal_26.csv` | 26 rows + header | Individual thermal-unit capacities, economic and commitment parameters |
| `RTS96_Hydro_6.csv` | 6 rows + header | Hydro-unit capacities and per-quarter energy budgets |
| `RTS96_Load_365x24.csv` | 365 rows × 24 columns, no header | Chronological hourly MW load; notebook uses the first 364 days (52 weeks) |

Data checks on the retrieved inputs: total thermal rated capacity 3,105 MW, hydro nameplate 300 MW; peak demand 2,850 MW, minimum 965.615625 MW, modeled demand energy 15,297,074.71374 MWh. The quarterly hydro energy totals are 420,000; 420,000; 120,000; and 240,000 MWh. The final 365th day is intentionally excluded.

### Thermal columns

| Column | Meaning in code |
|---|---|
| Name | Unique unit ID |
| Pmax, Pmin | MW output limits (when ON) |
| Tup, Tdn | Minimum up and down time (hours) |
| Sup, Sd | Startup and shutdown cost per event |
| a, b, c | Quadratic, linear and constant production-cost coefficients respectively |
| Var_OM | Additional linear variable operating cost per MWh |
| Fixed_OM | Present in data; not part of the current dispatch objective |

The modeled per-hour cost is `c*u + (b+Var_OM)*p + a*p**2`. All costs are expressed in benchmark model cost units; the currency year is not established. The coefficient reconstruction is described below.

### Hydro columns

`Name`, `Pmax` (MW), `Fixed_OM` (not included in the current objective), and `E_Q1` through `E_Q4` (MWh per plant per 13-week quarter). Hydro capacity in Q3 and Q4 is derated to 90% in code before maintenance is applied. The budget is an upper limit, not a required release. Maintenance durations and FOR assumptions are defined in the notebook, not in these files.

### Provenance and permitted use

Original benchmark: C. Grigg et al., *IEEE Transactions on Power Systems* 14(3), 1010–1020, 1999, [doi:10.1109/59.780914](https://doi.org/10.1109/59.780914).

The [University of Washington RTS-96 archive](https://www2.ee.washington.edu/research/pstca/rts/pg_tcarts.htm) provides the source tables. Its [content policy](https://www2.ee.washington.edu/research/pstca/pg_tcaintro.htm) describes research and education as intended uses. The source tables and generated data are not bundled, and the MIT software licence does not grant third-party data rights.

From the repository root, run:

```bash
python scripts/prepare_rts96_inputs.py
python scripts/check_release.py --allow-reconstructed
```

Alternatively, download the eight linked text tables below to a local directory and pass its path with `--source-dir`. Place all three generated CSVs together in `data/` (default) or beside the notebook.

## Reconstruction details

### Individual generating units

Use [Table 7](https://www2.ee.washington.edu/research/pstca/rts/rts96/Table-07.txt), selecting area 1 (100-series buses) and excluding synchronous condensers. The 26 thermal units correspond to 12, 20, 76, 100, 155, 197, 350 and 400 MW groups; the additional six hydro units are rated 50 MW each. Name individual units `U<size>_01`, `U<size>_02`, etc., in ascending rated capacity and then numeric ID order (hydro in its own file).

- [Table 9](https://www2.ee.washington.edu/research/pstca/rts/rts96/Table-09.txt): the smallest and largest thermal output points are the modeled minimum and maximum MW.
- [Table 10](https://www2.ee.washington.edu/research/pstca/rts/rts96/Table-10.txt): minimum up/down hours.
- [Table 6](https://www2.ee.washington.edu/research/pstca/rts/rts96/Table-06.txt): the planned-maintenance weeks and U400 FOR parameters as encoded in the notebook.
- Table 9 hydro note supplies 200 GWh per hydro unit per year, split across the quarters in shares 35%, 35%, 10%, 20%; available MW is full rated capacity in quarters 1–2 and 90% in quarters 3–4. No inflow time series or storage dynamics are modeled.

### Thermal economic parameters

For each thermal unit group, Table 9 supplies data points (output P in MW, plant heat rate HR in Btu/kWh). Compute heat input in MMBtu/h as `P*HR/1000`. Fit a degree-two polynomial to the four data points with NumPy `polyfit`, and multiply the resulting coefficients by the assumed fuel price. Store the quadratic, linear and constant coefficients as `a,b,c`. The following are the adaptation's economic assumptions recovered and checked against the archived PPC input, not official values supplied in the RTS-96 tables:

| Rated MW | Fuel price (model cost units/MMBtu) | Fixed O&M per MW (not used in cost) | Variable O&M per MWh |
|---:|---:|---:|---:|
| 12 | 2.3 | 10000 | 0.9 |
| 20 | 3.0 | 300 | 5.0 |
| 76 | 1.2 | 10000 | 0.9 |
| 100 | 2.3 | 8500 | 0.8 |
| 155 | 1.2 | 7000 | 0.8 |
| 197 | 2.3 | 5000 | 0.7 |
| 350 | 1.2 | 4500 | 0.7 |
| 400 | 0.6 | 5000 | 0.3 |

The CSV stores Fixed_OM for the whole unit (multiply the rate by Pmax). Hydro Fixed_OM is 5,000 per MW and is not used in the current dispatch objective. For fossil units, use hot-start heat input from [Table 8](https://www2.ee.washington.edu/research/pstca/rts/rts96/Table-08.txt) times the assumed fuel price. RTS-96 does not give a nuclear startup heat input; the archived PPC adaptation uses an illustrative startup cost of 2626.28571429 per U400 startup. Shutdown costs are zero. These choices are for benchmark reproduction, not factual fuel-price or plant-cost estimates.

### Chronological demand

Use [Table 2](https://www2.ee.washington.edu/research/pstca/rts/rts96/Table-02.txt) for each week's fraction of the annual peak, [Table 3](https://www2.ee.washington.edu/research/pstca/rts/rts96/Table-03.txt) for each weekday's fraction of the weekly peak and [Table 4](https://www2.ee.washington.edu/research/pstca/rts/rts96/Table-04.txt) for each hour's fraction of the daily peak. Demand (MW) is 2850 times these three fractions. Use winter profiles in weeks 1–8 and 44–52, summer in weeks 18–30, and spring/fall elsewhere; the weekday/weekend split follows the original tables. The 365th, unused row in the original PPC file equals Monday of week 52. The script appends that row solely for format compatibility.

### Reconstruction validation

The reconstruction parser was tested with staged text retrieved from the original archive, comparing its output with the historical PPC CSVs. Names, row order and dimensions matched. Hydro and demand values matched exactly; the largest absolute numerical difference in thermal fields was approximately 1.6e-10. The direct-download branch was not tested in that environment. This validates the numerical reconstruction, not a new complete annual solve.

### Integrity

The notebook's combined input signature updates SHA-256 with each filename (UTF-8) followed by its original file bytes in this order:

1. RTS96_Thermal_26.csv
2. RTS96_Hydro_6.csv
3. RTS96_Load_365x24.csv

Expected combined signature:

```
e5edb3f717f73b735507ecc73c39633e3b02ada18e7e043e02159b18434a982b
```

See `SHA256SUMS.txt` for historical per-file hashes. Reconstructed CSVs can have different hashes due to numerical formatting or floating-point precision. The notebook verifies reference compatibility using the actual input signature. Regenerate the reference when the signature changes; document the signature with new results.
