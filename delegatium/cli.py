"""命令行入口：check / validate / simulate / doctor / report / serve / version。

子命令（与 docs/guides/11-cli.md 一一对应）：
  check      单条请求 → 决策（用内置 demo 链）
  issue      签发一条委派链（demo 密钥，可 --json 输出）
  validate   校验一条链（JSON 文件）
  simulate   跑 6 个内置场景
  doctor     跑自检套件
  report     把模拟结果渲染成 md/html/json
  serve      起只读看板（GET / 与 /healthz）
  version    版本
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional

from . import __version__
from .chain.issuer import issue_child, issue_root
from .chain.signing import KeyRing, derive_key
from .contract.models import Chain, Request
from .policy.evaluator import Evaluator
from .policy.rules import load_rules
from .report.render_html import render_html
from .report.render_json import render_json
from .report.render_md import render_md
from .report.render_text import render_text
from .runtime.pipeline import DelegationPipeline
from .runtime.simulate import SCENARIOS, run_simulation

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------------------
# 公共：加载与 KEYRING 构造
# ---------------------------------------------------------------------------

def default_preset() -> str:
    return os.path.join(_HERE, "configs", "presets", "standard.json")


def make_keyring(*principals: str) -> KeyRing:
    kr = KeyRing()
    for p in principals:
        kr.add(p, "k1", derive_key(p))
    return kr


def _load_chain(path: str) -> Chain:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "delegations" in data:
        return Chain.from_dict(data)
    return Chain(delegations=(__import__("delegatium").contract.models.Delegation.from_dict(data),))


def _print_decision(d) -> None:
    print("verdict=%s" % d.verdict)
    print("  chain_digest: %s" % (d.chain_digest or "-"))
    print("  rules: %s" % (", ".join(d.rule_ids) or "-"))
    for r in d.reasons[:6]:
        print("  reason: %s" % r)
    if d.approval_required:
        print("  approval: %s" % ", ".join(d.approval_required))


# ---------------------------------------------------------------------------
# 子命令
# ---------------------------------------------------------------------------

def cmd_check(args: argparse.Namespace) -> int:
    from .runtime.simulate import build_demo_chain
    kr = make_keyring("usr:alice", "agt:planner", "agt:executor", "agt:rogue")
    rules, _ = load_rules(args.preset or default_preset())
    ch = build_demo_chain(kr)
    req = Request(actor=args.actor or "agt:executor", kind=args.kind,
                  target=args.target or "", session=args.session or "cli")
    pipe = DelegationPipeline(Evaluator(rules), kr)
    dec = pipe.handle(req, chain=ch, now=args.now or
                      "2026-12-10T00:00:00Z")
    if args.json:
        print(json.dumps(dec.to_dict(), ensure_ascii=False, indent=2,
                         sort_keys=True))
    else:
        _print_decision(dec)
    return 0


def cmd_issue(args: argparse.Namespace) -> int:
    kr = make_keyring("usr:alice", "agt:planner", "agt:executor")
    root = issue_root(issuer="usr:alice", subject="agt:planner",
                      caps=["read:fs:/work/**", "write:db:orders"],
                      not_before="2026-12-01T00:00:00Z",
                      not_after="2026-12-31T00:00:00Z", max_depth=2,
                      budget=[("calls", "100")], keyring=kr)
    chain = Chain(delegations=(root,), root_principal="usr:alice")
    out = chain.to_dict()
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print("root delegation id=%s" % root.id)
        print("  issuer=%s subject=%s" % (root.issuer, root.subject))
        print("  caps=%s" % ", ".join(c.to_str() for c in root.caps))
        print("  digest=%s" % chain.digest())
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    from .chain.validator import validate_chain
    kr = make_keyring("usr:alice", "agt:planner", "agt:executor", "agt:rogue")
    ch = _load_chain(args.file)
    rep = validate_chain(ch, kr, now=args.now or
                         "2026-12-10T00:00:00Z")
    print("ok=%s depth=%d findings=%d" % (rep.ok, rep.depth,
                                          len(rep.findings)))
    for f in rep.findings:
        print("  [%s] %s: %s" % (f.verdict, f.rule_id, f.detail))
    return 0 if rep.ok else 1


def cmd_simulate(args: argparse.Namespace) -> int:
    kr = make_keyring("usr:alice", "agt:planner", "agt:executor", "agt:rogue")
    rules, _ = load_rules(args.preset or default_preset())
    pipe = DelegationPipeline(Evaluator(rules), kr)
    decs = run_simulation(pipe)
    for (sid, name, expected), d in zip(SCENARIOS, decs):
        mark = "OK" if d.verdict == expected else "MISMATCH"
        print("%s %-16s expect=%-5s got=%-5s %s"
              % (sid, name, expected, d.verdict, mark))
    print("ledger: %s" % ("ok" if pipe.verify()["ok"] else "BROKEN"))
    return 0 if all(d.verdict == e for (_s, _n, e), d in
                    zip(SCENARIOS, decs)) else 1


def cmd_doctor(args: argparse.Namespace) -> int:
    from .evals.registry import run_doctor
    rep = run_doctor()
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print("doctor: %d/%d passed, %d groups"
              % (rep["passed"], rep["total"], rep["groups"]))
        for r in rep["results"]:
            if not r["ok"]:
                print("  FAIL %s: %s" % (r["name"], r["detail"]))
    return 0 if rep["ok"] else 1


def cmd_report(args: argparse.Namespace) -> int:
    kr = make_keyring("usr:alice", "agt:planner", "agt:executor", "agt:rogue")
    rules, _ = load_rules(args.preset or default_preset())
    pipe = DelegationPipeline(Evaluator(rules), kr)
    decs = run_simulation(pipe)
    fmt = args.format or "text"
    out = {"text": render_text, "md": render_md, "html": render_html,
           "json": render_json}[fmt](decs)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
    else:
        print(out)
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .web.app import App, serve
    from .evals.registry import run_doctor
    kr = make_keyring("usr:alice", "agt:planner", "agt:executor", "agt:rogue")
    rules, _ = load_rules(args.preset or default_preset())
    pipe = DelegationPipeline(Evaluator(rules), kr)
    decs = run_simulation(pipe)
    app = App([d.to_dict() for d in decs],
              health_fn=lambda: {"ok": run_doctor()["ok"], "doctor":
                                 run_doctor()})
    print("serving on http://%s:%d (Ctrl+C to stop)" % (args.host, args.port))
    try:
        serve(app, host=args.host, port=args.port)
    except KeyboardInterrupt:
        pass
    return 0


def cmd_version(args: argparse.Namespace) -> int:
    print("delegatium %s" % __version__)
    return 0


# ---------------------------------------------------------------------------
# 参数解析
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="delegatium",
        description="Agent identity delegation-chain compiler")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("check", help="单条请求 → 决策")
    p.add_argument("--kind", default="read")
    p.add_argument("--target", default="fs:/work/reports/q4.csv")
    p.add_argument("--actor", default="agt:executor")
    p.add_argument("--session", default="cli")
    p.add_argument("--now", default="")
    p.add_argument("--preset", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("issue", help="签发一条委派链")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_issue)

    p = sub.add_parser("validate", help="校验链文件")
    p.add_argument("file")
    p.add_argument("--now", default="")
    p.set_defaults(fn=cmd_validate)

    p = sub.add_parser("simulate", help="6 个内置场景")
    p.add_argument("--preset", default="")
    p.set_defaults(fn=cmd_simulate)

    p = sub.add_parser("doctor", help="自检套件")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_doctor)

    p = sub.add_parser("report", help="渲染报告")
    p.add_argument("--format", choices=["text", "md", "html", "json"],
                   default="text")
    p.add_argument("--out", default="")
    p.add_argument("--preset", default="")
    p.set_defaults(fn=cmd_report)

    p = sub.add_parser("serve", help="只读看板")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--preset", default="")
    p.set_defaults(fn=cmd_serve)

    p = sub.add_parser("version", help="版本")
    p.set_defaults(fn=cmd_version)
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if not getattr(args, "cmd", None):
        ap.print_help()
        return 2
    try:
        return args.fn(args)
    except SystemExit as exc:
        raise
    except Exception as exc:  # noqa: BLE001
        print("error: %s" % exc, file=sys.stderr)
        return 1
