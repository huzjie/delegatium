#!/usr/bin/env python3
"""门禁：CLI 子命令冒烟（simulate / check / doctor / version）。"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def run(args):
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run([PY, "-m", "delegatium"] + args, cwd=ROOT,
                          env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True)


def main():
    bad = []
    p = run(["doctor"])
    if p.returncode != 0:
        bad.append("doctor 返回 %d" % p.returncode)
    p = run(["check", "--kind", "read", "--target",
             "fs:/work/reports/q4.csv", "--actor", "agt:executor"])
    if p.returncode != 0 or "verdict=" not in p.stdout:
        bad.append("check 输出异常：%r" % p.stdout[:80])
    p = run(["simulate"])
    if p.returncode != 0 or "MISMATCH" in p.stdout:
        bad.append("simulate 异常：%r" % p.stdout[-120:])
    p = run(["version"])
    if p.returncode != 0 or not p.stdout.strip():
        bad.append("version 无输出")
    if bad:
        for b in bad:
            print("  ✗ " + b)
        print("FAIL")
        return 1
    print("PASS: CLI 冒烟（doctor / check / simulate / version）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
