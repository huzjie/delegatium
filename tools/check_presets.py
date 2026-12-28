#!/usr/bin/env python3
"""门禁：配置预设全部合法（每份能被 load_rules 加载且规则自洽）。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from delegatium.policy.rules import load_rules  # noqa: E402
from delegatium.policy.evaluator import Evaluator  # noqa: E402

PRESETS = os.path.join(ROOT, "configs", "presets")


def main():
    if not os.path.isdir(PRESETS):
        print("FAIL: 无 configs/presets 目录")
        return 1
    files = sorted(f for f in os.listdir(PRESETS) if f.endswith(".json"))
    if not files:
        print("FAIL: 0 份预设")
        return 1
    bad = []
    total_rules = 0
    for fn in files:
        p = os.path.join(PRESETS, fn)
        try:
            rules, _digest = load_rules(p)
            total_rules += len(rules)
            problems = Evaluator(rules).check_consistency()
            if problems:
                bad.append((fn, problems))
        except Exception as exc:  # noqa: BLE001
            bad.append((fn, [str(exc)]))
    if bad:
        for fn, ps in bad:
            print("  ✗ %s: %s" % (fn, "; ".join(ps)))
        print("FAIL")
        return 1
    print("PASS: %d 份预设全部合法（%d 条规则）" % (len(files), total_rules))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
