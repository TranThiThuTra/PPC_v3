"""Check the input bytes, schema and notebook syntax without solving the model."""
import argparse
import ast
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ("RTS96_Thermal_26.csv", "RTS96_Hydro_6.csv", "RTS96_Load_365x24.csv")
EXPECTED_SIGNATURE = "e5edb3f717f73b735507ecc73c39633e3b02ada18e7e043e02159b18434a982b"


def find_data():
    for directory in (ROOT, ROOT / "data"):
        if all((directory / name).is_file() for name in FILES):
            return directory
    raise FileNotFoundError("Matching adapted CSVs required; see data/README.md.")


def input_signature(directory):
    digest = hashlib.sha256()
    for name in FILES:
        digest.update(name.encode("utf-8"))
        digest.update((directory / name).read_bytes())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-reconstructed", action="store_true", help="Check the supported input structure without requiring the historical byte hashes.")
    args = parser.parse_args()
    directory = find_data()
    expected = dict((name, digest) for digest, name in
                    (line.split() for line in (ROOT / "data/SHA256SUMS.txt").read_text().splitlines()))
    for name in FILES:
        digest = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        if not args.allow_reconstructed:
            assert digest == expected[name], f"SHA-256 mismatch: {name}"
    signature = input_signature(directory)
    if not args.allow_reconstructed:
        assert signature == EXPECTED_SIGNATURE, signature
    print("Historical byte signature matches:", signature == EXPECTED_SIGNATURE)
    if signature != EXPECTED_SIGNATURE:
        print("Structural check only; not a certification of byte-identical benchmark data.")
    with (directory / FILES[0]).open(newline="") as stream:
        thermal = list(csv.DictReader(stream))
    with (directory / FILES[1]).open(newline="") as stream:
        hydro = list(csv.DictReader(stream))
    with (directory / FILES[2]).open(newline="") as stream:
        load = [[float(v) for v in row] for row in csv.reader(stream)]
    assert len(thermal) == 26 and len(hydro) == 6
    names = [row["Name"] for row in thermal + hydro]
    assert len(set(names)) == len(names)
    for row in thermal + hydro:
        assert all(math.isfinite(float(v)) for k, v in row.items() if k != "Name")
    for row in thermal:
        assert 0 < float(row["Pmin"]) <= float(row["Pmax"])
        assert float(row["a"]) > 0
        assert int(row["Tup"]) >= 1 and int(row["Tdn"]) >= 1
        assert float(row["Sup"]) >= 0 and float(row["Sd"]) >= 0
    for row in hydro:
        assert float(row["Pmax"]) > 0
        assert all(float(row[f"E_Q{q}"]) >= 0 for q in range(1,5))
    assert len(load) == 365 and all(len(row) == 24 for row in load)
    assert all(math.isfinite(v) and v >= 0 for row in load for v in row)
    demand = [v for row in load[:364] for v in row]
    assert math.isclose(min(demand), 965.615625, abs_tol=1e-5)
    assert math.isclose(max(demand), 2850, abs_tol=1e-5)
    assert math.isclose(sum(demand), 15297074.71374, rel_tol=0, abs_tol=1e-3)
    assert math.isclose(sum(float(r["Pmax"]) for r in thermal), 3105)
    assert math.isclose(sum(float(r["Pmax"]) for r in hydro), 300)
    assert [sum(int(r[f"E_Q{q}"]) for r in hydro) for q in range(1,5)] == [420000, 420000, 120000, 240000]
    print("Input signature:", signature)
    print("Thermal / hydro units:", len(thermal), "/", len(hydro))
    print("Input days / modeled hours:", len(load), "/", len(demand))
    print("Min / max demand (MW):", min(demand), "/", max(demand))
    print(f"Modeled demand energy (MWh): {sum(demand):.5f}")
    path = ROOT / "PPC_v3.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    for i, cell in enumerate(code, 1):
        src = "".join(cell["source"])
        compile(ast.parse(src), f"notebook_code_cell_{i}", "exec")
        assert not cell.get("outputs") and cell.get("execution_count") is None
    print("Notebook code cells parsed:", len(code))
    print("Notebook SHA-256:", hashlib.sha256(path.read_bytes()).hexdigest())
    print("RELEASE CHECK: PASSED (integrity and syntax; not a full-year solve)")


if __name__ == "__main__":
    main()
