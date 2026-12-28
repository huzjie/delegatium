#!/usr/bin/env python3
"""重算 docs/claims.json 的实测值（加东西后跑这个）。"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def count_tests():
    n = 0
    tdir = os.path.join(ROOT, "tests")
    if os.path.isdir(tdir):
        for fn in os.listdir(tdir):
            if fn.startswith("test_") and fn.endswith(".py"):
                with open(os.path.join(tdir, fn), encoding="utf-8") as f:
                    n += len(re.findall(r"def test_", f.read()))
    return n


def count_files(sub, suffix):
    d = os.path.join(ROOT, sub)
    return len([f for f in os.listdir(d) if f.endswith(suffix)]) \
        if os.path.isdir(d) else 0


def count_py():
    n = 0
    for dirpath, _d, fns in os.walk(os.path.join(ROOT, "delegatium")):
        if "__pycache__" in dirpath:
            continue
        n += len([f for f in fns if f.endswith(".py")])
    return n


def main():
    from delegatium.evals.registry import run_doctor
    rep = run_doctor()
    claims = {
        "tests": count_tests(),
        "presets": count_files(os.path.join("configs", "presets"), ".json"),
        "schemas": count_files("schemas", ".json"),
        "corpora": count_files("corpora", ".jsonl"),
        "examples": count_files("examples", ".py"),
        "adrs": count_files(os.path.join("docs", "adr"), ".md"),
        "doctor_items": rep["total"],
        "doctor_groups": rep["groups"],
        "py_modules": count_py(),
    }
    with open(os.path.join(ROOT, "docs", "claims.json"), "w",
              encoding="utf-8") as f:
        json.dump(claims, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("claims updated:", claims)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
