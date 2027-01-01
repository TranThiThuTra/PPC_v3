"""Prepare the adapted PPC benchmark from public RTS-96 tables.

Downloads source tables directly from their publisher on the researcher's
computer, or accepts local copies. No original source tables are bundled.
Use for research/education subject to the archive's applicable terms.
"""
import argparse
import collections
import re
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd

from check_release import ROOT, FILES, EXPECTED_SIGNATURE, input_signature

BASE = "https://www2.ee.washington.edu/research/pstca/rts/rts96/"
TABLES = (2, 3, 4, 6, 7, 8, 9, 10)

# Economic assumptions of this particular PPC adaptation, not official RTS costs.
FUEL_PRICE = {12:2.3, 20:3.0, 76:1.2, 100:2.3, 155:1.2,
              197:2.3, 350:1.2, 400:0.6}  # model cost units / MMBtu
FIXED_OM_PER_MW = {12:10000, 20:300, 50:5000, 76:10000,
                   100:8500, 155:7000, 197:5000, 350:4500, 400:5000}
VAR_OM = {12:.9, 20:5., 76:.9, 100:.8, 155:.8, 197:.7, 350:.7, 400:.3}
NUCLEAR_START_COST = 2626.28571429  # illustrative PPC assumption; no RTS hot-start heat input
EXPECTED_COUNTS = {12:5, 20:4, 50:6, 76:4, 100:3, 155:4, 197:3, 350:1, 400:2}


def get_tables(source_dir):
    result = {}
    for number in TABLES:
        name = f"Table-{number:02d}.txt"
        if source_dir is None:
            print("Reading", BASE+name, flush=True)
            with urlopen(BASE+name, timeout=30) as response:
                content = response.read().decode("latin-1")
        else:
            content = (source_dir/name).read_text(encoding="latin-1")
        if f"Table {number}" not in content:
            raise ValueError(f"Unexpected RTS-96 table: {name}")
        result[number] = content.splitlines()
    return result


def make_load(tables):
    weekly = []
    for line in tables[2]:
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit():
            weekly.append((int(parts[0]), float(parts[1])))
    assert [w for w, _ in weekly] == list(range(1,53))
    day_names = ("Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday")
    daily = {p[0]:float(p[1]) for row in tables[3]
             if len(p:=row.split()) == 2 and p[0] in day_names}
    assert set(daily) == set(day_names)
    hourly = []
    for row in tables[4]:
        parts = row.split()
        # The hour label can contain spaces. The final six fields are percentages.
        if len(parts) >= 7:
            try:
                percentages = [float(x) for x in parts[-6:]]
            except ValueError:
                continue
            hourly.append(percentages)
    hourly = np.asarray(hourly)
    assert hourly.shape == (24,6)
    assert np.all((hourly > 0) & (hourly <= 100))
    load = []
    for w, w_percent in weekly:
        season = 0 if w <= 8 or w >= 44 else 1 if 18 <= w <= 30 else 2
        for d, name in enumerate(day_names):
            h_percent = hourly[:, 2*season+int(d>=5)]
            load.append(2850.*(w_percent/100.)*(daily[name]/100.)*(h_percent/100.))
    assert len(load)==364
    # Keep the historical 365-row format. The final (unused) row equals
    # Monday of week 52 in the archived adaptation.
    load.append(load[-7].copy())
    return pd.DataFrame(np.round(load, 8))


def make_units(tables):
    # One area only: the 100-series buses; do not count synchronous condensers.
    counts = collections.Counter()
    for row in tables[7]:
        parts = row.split()
        if len(parts)>=2 and parts[0].isdigit() and 100<=int(parts[0])<200:
            m = re.fullmatch(r"U(\d+)", parts[1])
            if m:
                counts[int(m.group(1))]+=1
    assert dict(counts)==EXPECTED_COUNTS, f"Unexpected area-1 unit roster: {counts}"

    reliability = {}
    for row in tables[6]:
        p=row.split()
        if p and re.fullmatch(r"U\d+",p[0]):
            reliability[int(p[0][1:])] = [float(x) for x in p[-4:]]
    assert set(reliability)==set(counts)
    assert np.allclose(reliability[400],[.12,1100,150,6])
    # Maintenance and FOR values are already encoded in the unchanged notebook.

    startup_heat={}
    for row in tables[8]:
        p=row.split()
        if p and re.fullmatch(r"U\d+",p[0]):
            size=int(p[0][1:])
            if size not in (50,400):
                startup_heat[size]=float(p[-2])
    cycling={}
    for row in tables[10]:
        p=row.split()
        if p and re.fullmatch(r"U\d+",p[0]):
            size=int(p[0][1:])
            if size!=50:
                cycling[size]=(int(p[-5]),int(p[-6])) # Tup, Tdn

    # RTS Table 9 lists (output, heat rate). Fit hourly fuel cost at those points.
    heat=collections.defaultdict(list)
    size=None
    for row in tables[9]:
        p=row.split()
        if not p:
            continue
        if len(p)>4 and p[0].isdigit() and int(p[0]) in counts:
            size=int(p[0])
        if size is None or size==50 or len(p)<4:
            continue
        try:
            pct,mw,rate,incremental=map(float,p[-4:])
        except ValueError:
            continue
        heat[size].append((mw,rate))
    thermal=[]
    hydro=[]
    for size, count in sorted(counts.items()):
        names=[f"U{size}_{k:02d}" for k in range(1,count+1)]
        if size==50:
            # Table 9 note: 200 GWh/unit/year, quarterly shares 35/35/10/20%.
            for name in names:
                hydro.append(dict(Name=name,Pmax=size,Fixed_OM=FIXED_OM_PER_MW[size]*size,
                                  E_Q1=70000,E_Q2=70000,E_Q3=20000,E_Q4=40000))
            continue
        points=np.array(heat[size])
        assert points.shape==(4,2), f"Missing heat-rate points for U{size}: {points}"
        mw, rate=points.T
        assert np.isclose(mw.max(),size)
        # MW * Btu/kWh / 1000 = MMBtu/hour.
        heat_input=mw*rate/1000.
        a,b,c=np.polyfit(mw,heat_input,2)*FUEL_PRICE[size]
        tup,tdn=cycling[size]
        sup=NUCLEAR_START_COST if size==400 else startup_heat[size]*FUEL_PRICE[size]
        for name in names:
            thermal.append(dict(Name=name,Pmax=size,Pmin=float(mw.min()),
                                Fixed_OM=FIXED_OM_PER_MW[size]*size,Var_OM=VAR_OM[size],
                                Tup=tup,Tdn=tdn,Sup=sup,Sd=0.0,a=a,b=b,c=c))
    return pd.DataFrame(thermal),pd.DataFrame(hydro)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir",type=Path,help="Use locally downloaded original Table-XX.txt files.")
    parser.add_argument("--out",type=Path,default=ROOT/"data",help="Output directory (default: repository data/).")
    parser.add_argument("--overwrite",action="store_true",help="Explicitly permit replacing CSV inputs.")
    args=parser.parse_args()
    if not args.overwrite and any((args.out/name).exists() for name in FILES):
        parser.error("Existing CSVs; choose a fresh output directory or explicitly use --overwrite.")
    if args.out.resolve()==(ROOT/"data").resolve() and all((ROOT/name).exists() for name in FILES):
        parser.error("Existing root CSVs take precedence in the notebook; move them first.")
    tables=get_tables(args.source_dir)
    load=make_load(tables)
    thermal,hydro=make_units(tables)
    assert thermal.shape==(26,12) and hydro.shape==(6,7) and load.shape==(365,24)
    assert np.isclose(thermal.Pmax.sum(),3105) and hydro.Pmax.sum()==300
    assert np.isclose(load.iloc[:364].to_numpy().sum(),15297074.71374,atol=1e-5,rtol=0)
    assert np.isclose(load.iloc[:364].to_numpy().max(),2850)
    args.out.mkdir(parents=True,exist_ok=True)
    thermal.to_csv(args.out/FILES[0],index=False)
    hydro.to_csv(args.out/FILES[1],index=False)
    load.to_csv(args.out/FILES[2],index=False,header=False)
    sig=input_signature(args.out)
    print("Wrote three reconstructed PPC inputs to",args.out.resolve())
    print("Input signature:",sig)
    print("Byte-identical to historical input:",sig==EXPECTED_SIGNATURE)
    print("Use a fresh deterministic reference for this signature.")
    print("Run check_release.py --allow-reconstructed, then open the notebook.")


if __name__=="__main__":
    main()
