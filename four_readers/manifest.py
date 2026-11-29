"""Create a strict manifest pointing to the ACTUAL saved 235 MolDetV2 crops."""
from __future__ import annotations
import argparse
import csv
from pathlib import Path

KEYS = ("paper_id", "page", "region_id")


def create_manifest(base_csv: Path, output_csv: Path, expect: int | None = None):
    if not base_csv.is_file():
        raise FileNotFoundError(f"Existing DECIMER results not found: {base_csv}")
    base = base_csv.parent
    with base_csv.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if expect is not None and len(rows) != expect:
        raise ValueError(f"Expected {expect} crops, existing DECIMER CSV has {len(rows)}")
    if not rows:
        raise ValueError("DECIMER CSV has no rows")
    keys = set()
    output = []
    for r in rows:
        doc = str(r.get("document", ""))
        paper = Path(doc).stem
        if not paper:
            raise ValueError(f"Missing document: {r}")
        page = str(int(float(r["page"])))
        region = str(r["molecule_id"]).strip()
        if not region:
            raise ValueError(f"Missing molecule_id: {r}")
        crop_field = str(r.get("crop_path", "")).strip()
        if not crop_field:
            raise ValueError(f"Missing crop_path for {(paper,page,region)}")
        proposed = Path(crop_field)
        candidates = []
        if proposed.is_absolute() and proposed.is_file():
            candidates = [proposed]
        else:
            filename = proposed.name
            candidates = sorted(p for p in base.glob(f"{paper}_*/crops/{filename}") if p.is_file())
            if not candidates:
                # Handle save format in which document output is nested deeper.
                candidates = sorted(p for p in base.rglob(filename) if p.is_file() and p.parent.name == "crops" and p.parent.parent.name.startswith(paper + "_"))
        if len(candidates) != 1:
            raise ValueError(f"Expected exactly one existing crop for {(paper,page,region)}; got {len(candidates)}: {candidates[:5]}")
        key = (paper,page,region)
        if key in keys:
            raise ValueError(f"Duplicate molecule key: {key}")
        keys.add(key)
        output.append(dict(paper_id=paper, page=page, region_id=region, crop_path=str(candidates[0].resolve()), document=doc))
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(output[0]))
        writer.writeheader();writer.writerows(output)
    print(f"Verified manifest: {len(output)} unique existing molecular crops -> {output_csv}")
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--expected", type=int, default=None)
    a=p.parse_args()
    create_manifest(a.base, a.output, expect=a.expected)

if __name__ == "__main__":
    main()
