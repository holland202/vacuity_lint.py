"""Counts for P4, P5, P6 and P10 from a scan.   python3 CI001/count.py SCAN.json [SCAN.json ...]      (vacuity_ci.py --format json, run inside files/)"""
import collections
import json
import sys


def main():
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as handle:
            rows = json.load(handle)
        checks = rows["checks"]
        repo = lambda r: r["file"].split("/")[0].replace("__", "/", 1)  # noqa: E731
        judged = {repo(r) for r in checks}
        print(f"== {path}: {rows['files']} files, {len(checks)} checks in {len(judged)} repositories")
        for kind in ("noticed", "unnoticed", "declared", "unsure"):
            of = [r for r in checks if r["verdict"] == kind]
            print(f"{kind:<10} {len(of):>5} checks in {len({repo(r) for r in of}):>4} repositories ({100 * len({repo(r) for r in of}) / max(1, len(judged)):.1f}%)")
        print("causes, undeclared:", dict(collections.Counter(r["cause"] for r in checks if r["verdict"] == "unnoticed")))
        for r in checks:
            if r["verdict"] == "unnoticed":
                print(f"  {r['cause']:<9} {r['file'].replace('__', '/', 1)}:{r['line']}  {r['command'][:110]}")


if __name__ == "__main__":
    main()
