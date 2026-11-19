"""Check every count file in data/measured/county-counts/ against the totals printed on the County sheet.

For each <name>.csv with a matching <name>.totals.csv:
  - each row: L + T + R + peds == app_total
  - each approach: column sums == printed grand totals
  - each hour: sum of app_totals == printed intersection total; and the grand intersection total
Any mismatch = a transcription error to fix before the data is used. Exit code 1 if anything fails.
"""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys
DIR = Path(__file__).resolve().parents[1] / "data/measured/county-counts"
APPROACHES = {"NB", "SB", "EB", "WB"}
FIELDS = ("L", "T", "R", "peds", "app_total")


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(line for line in stream if not line.startswith("#")))


def check_counts(counts, totals):
    errors = []
    by_approach = defaultdict(Counter)
    by_time = Counter()
    observed = set()
    for row in counts:
        time, approach = row["hour"], row["approach"]
        key = (time, approach)
        if key in observed or approach not in APPROACHES:
            errors.append(f"duplicate or unknown count row {key}")
        observed.add(key)
        values = {field: int(row[field]) for field in FIELDS}
        if min(values.values()) < 0 or sum(values[k] for k in FIELDS[:-1]) != values["app_total"]:
            errors.append(f"invalid movement counts or approach total at {key}")
        by_approach[approach].update(values)
        by_time[time] += values["app_total"]

    expected = {("grand", d) for d in APPROACHES} | {("int", time) for time in by_time} | {("int", "grand")}
    printed = set()
    for row in totals:
        kind, key = row["kind"], row["key"]
        if (kind, key) in printed or (kind, key) not in expected:
            errors.append(f"duplicate or unexpected printed total {(kind, key)}")
        printed.add((kind, key))
        if kind == "grand" and key in APPROACHES:
            for field in FIELDS:
                if by_approach[key][field] != int(row[field]):
                    errors.append(f"{key} {field}: sum {by_approach[key][field]} != printed {row[field]}")
        elif kind == "int":
            actual = sum(by_time.values()) if key == "grand" else by_time[key]
            if actual != int(row["app_total"]):
                errors.append(f"intersection {key}: sum {actual} != printed {row['app_total']}")
    if not counts:
        errors.append("count file is empty")
    for key in sorted(expected - printed):
        errors.append(f"missing printed total {key}")
    for time in sorted(by_time):
        for approach in sorted(APPROACHES):
            if (time, approach) not in observed:
                errors.append(f"missing count row {(time, approach)}")
    return errors


def main():
    bad = 0
    files = [file for file in sorted(DIR.glob("*.csv")) if not file.name.endswith(".totals.csv")]
    if not files:
        sys.exit(f"No turning count files found in {DIR}")
    for f in files:
        tf = f.with_name(f.stem+".totals.csv")
        R = rows(f)
        errs = check_counts(R, rows(tf)) if tf.exists() else [f"missing printed totals file {tf.name}"]
        status = "OK" if not errs else f"{len(errs)} ERRORS"
        print(f"{f.name}: {len(R)} rows, {status}")
        for e in errs:
            print("   ", e)
        bad += len(errs)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
