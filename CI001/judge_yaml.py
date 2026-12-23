"""J1: does vacuity_ci read real workflow files the way PyYAML does?   python3 -I CI001/judge_yaml.py FOLDER      Needs PyYAML."""
import json
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vacuity_ci as v  # noqa: E402


def main(folder):
    count, refused, differ = dict(files=0, same=0, both_refuse=0, only_mine_refuses=0, differ=0), {}, []
    for top, _, names in sorted(os.walk(folder)):
        for name in sorted(n for n in names if n.endswith((".yml", ".yaml"))):
            path = os.path.join(top, name)
            with open(path, "rb") as handle:
                source = handle.read().decode("utf-8", "replace")
            count["files"] += 1
            try:
                theirs = yaml.load(source, Loader=yaml.BaseLoader)
            except (yaml.YAMLError, ValueError):
                theirs = "refused"
            try:
                mine = v.read_yaml(source)
            except v.Unreadable as problem:
                mine, why = "refused", str(problem).split(": ", 1)[-1]
            if mine == "refused" and theirs == "refused":
                count["both_refuse"] += 1
            elif mine == "refused":
                count["only_mine_refuses"] += 1
                refused[why] = refused.get(why, 0) + 1
            elif mine == theirs or (theirs is None and mine == ""):
                count["same"] += 1
            else:
                count["differ"] += 1
                differ.append(os.path.relpath(path, folder))
    accepted = count["same"] + count["differ"]
    print(json.dumps(dict(count, accepted_share=round(accepted / max(1, count["files"]), 4), why_refused=refused, differing_files=differ[:20]), indent=1))
    return int(bool(count["differ"]))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
