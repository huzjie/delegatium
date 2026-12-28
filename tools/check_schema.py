#!/usr/bin/env python3
"""门禁：schemas/*.json 合法 JSON，且已知预设符合 preset schema 的基本字段。"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMAS = os.path.join(ROOT, "schemas")
PRESETS = os.path.join(ROOT, "configs", "presets")


def main():
    if not os.path.isdir(SCHEMAS):
        print("FAIL: 无 schemas 目录")
        return 1
    names = sorted(f for f in os.listdir(SCHEMAS) if f.endswith(".json"))
    if not names:
        print("FAIL: 0 份 schema")
        return 1
    loaded = {}
    for fn in names:
        p = os.path.join(SCHEMAS, fn)
        try:
            with open(p, encoding="utf-8") as f:
                loaded[fn[:-5]] = json.load(f)
        except Exception as exc:  # noqa: BLE001
            print("  ✗ %s: %s" % (fn, exc))
            print("FAIL")
            return 1
    checked = 0
    for fn in sorted(os.listdir(PRESETS)):
        if not fn.endswith(".json"):
            continue
        with open(os.path.join(PRESETS, fn), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data.get("rules"), list) or not data["rules"]:
            print("  ✗ %s 缺 rules" % fn)
            print("FAIL")
            return 1
        for r in data["rules"]:
            if "id" not in r or "verdict" not in r:
                print("  ✗ %s 规则缺 id/verdict" % fn)
                print("FAIL")
                return 1
        checked += 1
    # schema 必须是对象（有 type/properties 等基本结构）
    for name, doc in loaded.items():
        if not isinstance(doc, dict) or "type" not in doc:
            print("  ✗ schema %s 缺 type" % name)
            print("FAIL")
            return 1
    print("PASS: %d 份 schema 合法，%d 份预设符合 preset schema"
          % (len(loaded), checked))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
