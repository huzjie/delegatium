#!/usr/bin/env python3
"""门禁：分层单向依赖。

层号（越小越底层）：
  contract(0) → caps(1) → chain(2) → policy(2) → authorize(3) → audit(3)
  → runtime(4) → report(5) → web(5) → cli(6)
evals 是旁路层：不得被生产代码 import。
"""
import ast
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "delegatium")

RANK = {
    "contract": 0,
    "caps": 1,
    "chain": 2,
    "policy": 2,
    "authorize": 3,
    "audit": 3,
    "runtime": 4,
    "report": 5,
    "web": 5,
    "cli": 6,
    "evals": 99,          # 旁路
}
BYPASS = {"evals"}


def layer_of_file(path):
    rel = os.path.relpath(path, PKG).replace("\\", "/")
    if "/" not in rel:
        return RANK.get("cli", 6)
    head = rel.split("/")[0]
    return RANK.get(head, 6)


def main():
    imports = 0
    bad = []
    for dirpath, _d, fns in os.walk(PKG):
        if "__pycache__" in dirpath:
            continue
        for fn in fns:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, PKG).replace("\\", "/")
            src_layer = layer_of_file(p)
            with open(p, encoding="utf-8") as f:
                tree = ast.parse(f.read(), p)
            for node in ast.walk(tree):
                targets = []
                if isinstance(node, ast.Import):
                    for a in node.names:
                        if a.name.startswith("delegatium."):
                            targets.append(a.name.split(".")[1])
                elif isinstance(node, ast.ImportFrom):
                    if node.module and node.module.startswith("delegatium."):
                        targets.append(node.module.split(".")[1])
                    elif node.level and node.module:
                        parts = rel.split("/")
                        if node.level == 1:
                            targets.extend([parts[0]] if node.module else [])
                for t in targets:
                    imports += 1
                    if t in BYPASS and src_layer < 99:
                        bad.append((rel, t, "旁路层被生产层 import"))
                        continue
                    if src_layer < 99 and RANK.get(t, 6) > src_layer:
                        bad.append((rel, t, "逆流 %d→%d" % (
                            src_layer, RANK.get(t, 6))))
    if imports == 0:
        print("FAIL: 扫描到 0 条 import（检查器沉默失效）")
        return 1
    if bad:
        for b in bad[:20]:
            print("  ✗ %s → %s (%s)" % b)
        print("FAIL")
        return 1
    print("PASS: %d 条包内 import，分层单向" % imports)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
