"""Which verdicts differ between two scans of the same files?   python3 CI001/changed.py BEFORE.json AFTER.json      (vacuity_ci.py --format json, run inside files/)"""
import collections
import json
import sys


def main(before, after):
    old, new = collections.defaultdict(list), collections.defaultdict(list)
    for path, rows in ((before, old), (after, new)):
        with open(path, encoding="utf-8") as handle:
            for r in json.load(handle)["checks"]:
                rows[r["file"], r["line"], r["command"]].append(r)
    if old.keys() != new.keys():
        raise SystemExit("the two scans did not find the same checks")
    pairs = [(k, a, b) for k in old for a, b in zip(old[k], new[k])]
    changed = [(k, a, b) for k, a, b in pairs if a["verdict"] != b["verdict"]]
    for (file, line, _), a, b in changed:
        print(f"{a['verdict']} -> {b['verdict']}   {file.replace('__', '/', 1)}:{line}   {b.get('why', '')}")
    print(f"{len(changed)} of {len(pairs)} verdicts changed")


if __name__ == "__main__":
    main(*sys.argv[1:])
