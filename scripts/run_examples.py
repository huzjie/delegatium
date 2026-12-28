#!/usr/bin/env python3
"""依次跑 examples/*.py（每个示例都自带 sys.path 垫片，可单独运行）。"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def main():
    ex = os.path.join(ROOT, "examples")
    files = sorted(f for f in os.listdir(ex) if f.endswith(".py"))
    failed = []
    for f in files:
        code = subprocess.call([PY, os.path.join(ex, f)], cwd=ROOT)
        if code != 0:
            failed.append(f)
    print("examples: %d/%d 通过" % (len(files) - len(failed), len(files)))
    if failed:
        for f in failed:
            print("  ✗ %s" % f)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
