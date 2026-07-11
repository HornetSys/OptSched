#!/usr/bin/python3
#
# Compares "Final occupancy for function X:N" lines between two build logs,
# matched BY FUNCTION NAME rather than row position. Row-position matching
# (e.g. pasting two extractOccupancy.py outputs into adjacent spreadsheet
# columns) is unsafe: `make -j` does not guarantee the same kernel compile
# order across separate runs, so unrelated kernels can end up compared
# against each other.
#
# Usage: compare_occupancy.py <baseline.log> <candidate.log> [--out diff.csv]

import collections
import re
import sys

PATTERN = re.compile(r"Final occupancy for function ([a-zA-Z_0-9]+):(\d+)")


def load(path):
    """Returns {function_name: [occupancy values in file order]}."""
    occs = collections.defaultdict(list)
    with open(path, errors="ignore") as f:
        for line in f:
            m = PATTERN.search(line)
            if m:
                occs[m.group(1)].append(int(m.group(2)))
    return occs


def compare(base_path, cand_path):
    base = load(base_path)
    cand = load(cand_path)

    common = sorted(set(base) & set(cand))
    only_base = set(base) - set(cand)
    only_cand = set(cand) - set(base)

    rows = []
    better = worse = same = 0
    for name in common:
        # A name can legitimately repeat (same kernel instantiated/compiled
        # in multiple translation units); pair up occurrences positionally
        # WITHIN that name's own group, which is stable since it reflects
        # the same set of call sites in the same source files.
        for b, c in zip(base[name], cand[name]):
            rows.append((name, b, c, c - b))
            if c > b:
                better += 1
            elif c < b:
                worse += 1
            else:
                same += 1

    return rows, better, worse, same, only_base, only_cand


def main():
    if len(sys.argv) < 3:
        print(f"usage: {sys.argv[0]} <baseline.log> <candidate.log> [--out diff.csv]")
        sys.exit(1)
    base_path, cand_path = sys.argv[1], sys.argv[2]
    out_path = None
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]

    rows, better, worse, same, only_base, only_cand = compare(base_path, cand_path)

    print(f"matched occurrences: {len(rows)}")
    print(f"better: {better}  worse: {worse}  same: {same}")
    if only_base:
        print(f"functions only in baseline ({len(only_base)}): possible log mismatch")
    if only_cand:
        print(f"functions only in candidate ({len(only_cand)}): possible log mismatch")

    if worse:
        print("\nregressions (name, baseline, candidate, delta):")
        for name, b, c, d in rows:
            if d < 0:
                print(f"  {name}: {b} -> {c} ({d:+d})")

    if out_path:
        import csv
        with open(out_path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["function_name", "baseline_occupancy", "candidate_occupancy", "delta"])
            w.writerows(rows)
        print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
