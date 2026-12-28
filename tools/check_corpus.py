#!/usr/bin/env python3
"""门禁：语料（corpora/*.jsonl）合法，且用 standard 预设跑一遍断言 expect 全部成立。"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from delegatium.chain.issuer import issue_child, issue_root  # noqa: E402
from delegatium.chain.signing import KeyRing, derive_key  # noqa: E402
from delegatium.contract.models import Chain, Request  # noqa: E402
from delegatium.policy.evaluator import Evaluator  # noqa: E402
from delegatium.policy.rules import load_rules  # noqa: E402
from delegatium.authorize.decision import authorize  # noqa: E402

CORPUS = os.path.join(ROOT, "corpora")
RULES = os.path.join(ROOT, "configs", "presets", "standard.json")
NOW = "2026-12-10T00:00:00Z"


def _kr() -> KeyRing:
    kr = KeyRing()
    for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
        kr.add(p, "k1", derive_key(p))
    return kr


def _base_chain(kr: KeyRing) -> Chain:
    root = issue_root(
        issuer="usr:alice", subject="agt:planner",
        caps=["read:fs:/work/**", "write:db:orders"],
        not_before="2026-12-01T00:00:00Z",
        not_after="2026-12-31T00:00:00Z", max_depth=2,
        budget=[("calls", "100")], require_approval=["write:db"],
        keyring=kr)
    child = issue_child(
        parent=root, subject="agt:executor",
        caps=["read:fs:/work/reports/**"],
        not_before="2026-12-01T00:00:00Z",
        not_after="2026-12-15T00:00:00Z", max_depth=0,
        budget=[("calls", "20")], keyring=kr)
    return Chain(delegations=(root, child), root_principal="usr:alice")


def main():
    if not os.path.isdir(CORPUS):
        print("FAIL: 无 corpora 目录")
        return 1
    files = sorted(f for f in os.listdir(CORPUS) if f.endswith(".jsonl"))
    if not files:
        print("FAIL: 0 条语料文件")
        return 1
    rules, _ = load_rules(RULES)
    ev = Evaluator(rules)
    kr = _kr()
    ch = _base_chain(kr)
    total = 0
    failures = []
    for fn in files:
        with open(os.path.join(CORPUS, fn), encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                try:
                    row = json.loads(line)
                except Exception as exc:  # noqa: BLE001
                    print("  ✗ %s:%d 非法 JSON: %s" % (fn, i, exc))
                    print("FAIL")
                    return 1
                if "expect" not in row or "request" not in row:
                    print("  ✗ %s:%d 缺 expect/request" % (fn, i))
                    print("FAIL")
                    return 1
                r = row["request"]
                req = Request(actor=r.get("actor", "agt:executor"),
                              kind=r.get("kind", "read"),
                              target=r.get("target", ""),
                              session=r.get("session", "corpus"))
                d = authorize(req, ch, ev, kr, now=row.get("now", NOW))
                total += 1
                if d.verdict != row["expect"]:
                    failures.append("%s %s: 期望 %s 实得 %s（规则 %s）" % (
                        fn, row.get("id", i), row["expect"], d.verdict,
                        list(d.rule_ids)))
    if failures:
        for x in failures:
            print("  ✗ " + x)
        print("FAIL")
        return 1
    print("PASS: %d 条语料，%d 个文件" % (total, len(files)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
