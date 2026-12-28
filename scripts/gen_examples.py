#!/usr/bin/env python3
"""生成 examples/*.py（每个示例自带 sys.path 垫片，可单独运行）。"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "examples")

HDR = '''#!/usr/bin/env python3
"""示例 {num}：{title}

跑法：python examples/{file}
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

'''

EXAMPLES = []

EXAMPLES.append(("01_capability_parse.py", "能力解析（两种写法 + 约束）", '''
from delegatium.caps.algebra import parse_capability

for raw in ["read:fs:/work/**", "fs:read:/work/**",
            "write:db:orders?env=prod", "invoke:tool:shell"]:
    c = parse_capability(raw)
    print("%-32s -> kind=%-9s target=%-18s constraints=%s"
          % (raw, c.kind, c.target, dict(c.constraints)))
'''))

EXAMPLES.append(("02_capability_cover.py", "覆盖判定（* 不跨段，** 跨段）", '''
from delegatium.caps.algebra import covers, parse_capability

pairs = [
    ("read:fs:/work/**", "read:fs:/work/a/b/c.csv", True),
    ("read:fs:/work/*", "read:fs:/work/a.csv", True),
    ("read:fs:/work/*", "read:fs:/work/sub/a.csv", False),
    ("write:db:orders", "read:db:orders", False),
    ("admin:db:orders", "read:db:orders", True),
    ("write:db:orders", "write:db:orders?row_limit=100", True),
]
for p, c, expect in pairs:
    got = covers(parse_capability(p), parse_capability(c))
    print("%-22s covers %-34s = %-5s (expect %s) %s"
          % (p, c, got, expect, "OK" if got == expect else "FAIL"))
'''))

EXAMPLES.append(("03_capability_intersect.py", "能力求交（更窄一方胜出）", '''
from delegatium.caps.algebra import intersect, parse_capability

a = parse_capability("read:fs:/work/**")
b = parse_capability("read:fs:/work/reports/*")
c = intersect(a, b)
print("intersect:", c.to_str() if c else None)

d = intersect(parse_capability("read:db:orders?env=a"),
              parse_capability("read:db:orders?env=b"))
print("conflicting constraints ->", d)
'''))

EXAMPLES.append(("04_capability_attenuate.py", "衰减（只能收紧，不能放大）", '''
from delegatium.caps.algebra import attenuate, parse_capability

parent = parse_capability("read:fs:/work/**")
narrow = attenuate(parent, parse_capability("read:fs:/work/reports/*"))
print("attenuate ->", narrow.to_str())

try:
    attenuate(narrow, parse_capability("read:fs:/work/**"))
    print("BUG: widen accepted")
except ValueError as exc:
    print("widen rejected:", exc)
'''))

EXAMPLES.append(("05_issuer_root.py", "签发根委派（人 → 规划 agent）", '''
from delegatium.chain.issuer import issue_root
from delegatium.chain.signing import KeyRing, derive_key

kr = KeyRing()
kr.add("usr:alice", "k1", derive_key("usr:alice"))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**", "write:db:orders"],
                  not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "100")], keyring=kr)
print("id      :", root.id)
print("issuer  :", root.issuer, "->", root.subject)
print("caps    :", [c.to_str() for c in root.caps])
print("signature[:16]:", root.signature[:16])
'''))

EXAMPLES.append(("06_issuer_child.py", "签发子委派（深度/预算自动收紧）", '''
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key

kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor"):
    kr.add(p, "k1", derive_key(p))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "100")], keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=5,
                    budget=[("calls", "500")], keyring=kr)
print("child max_depth =", child.max_depth, "(requested 5, parent depth_left 2)")
print("child budget    =", dict(child.budget), "(requested 500, clamped 100)")
'''))

EXAMPLES.append(("07_child_scope_rejected.py", "子委派放大能力 → ScopeError", '''
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.errors import ScopeError

kr = KeyRing()
kr.add("usr:alice", "k1", derive_key("usr:alice"))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2, keyring=kr)
try:
    issue_child(parent=root, subject="agt:executor",
                caps=["write:db:orders"], not_before="2026-12-01T00:00:00Z",
                not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=kr)
    print("BUG: widen accepted")
except ScopeError as exc:
    print("rejected:", exc)
'''))

EXAMPLES.append(("08_validate_chain.py", "链验证（六关：结构/签名/衰减/有效期）", '''
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.chain.validator import validate_chain
from delegatium.contract.models import Chain

kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor"):
    kr.add(p, "k1", derive_key(p))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2, keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=kr)
ch = Chain(delegations=(root, child), root_principal="usr:alice")

for now in ("2026-12-10T00:00:00Z", "2026-12-20T00:00:00Z"):
    rep = validate_chain(ch, kr, now=now)
    print("now=%s ok=%s problems=%s" % (now, rep.ok, rep.problems()))
'''))

EXAMPLES.append(("09_tamper_detected.py", "篡改凭证字段 → 签名校验失败", '''
from delegatium.chain.issuer import issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.chain.validator import validate_chain
from delegatium.contract.models import Chain, Delegation

kr = KeyRing()
kr.add("usr:alice", "k1", derive_key("usr:alice"))
r = issue_root(issuer="usr:alice", subject="agt:planner",
               caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
               not_after="2026-12-31T00:00:00Z", max_depth=1, keyring=kr)
bad = Delegation(id=r.id, issuer=r.issuer, subject=r.subject, caps=r.caps,
                 not_before=r.not_before, not_after=r.not_after,
                 max_depth=r.max_depth, depth_left=r.depth_left,
                 budget=r.budget, require_approval=r.require_approval,
                 parent=r.parent, signature=r.signature,
                 meta=dict(r.meta, tampered=True))
rep = validate_chain(Chain(delegations=(bad,), root_principal="usr:alice"),
                     kr, now="2026-12-10T00:00:00Z")
print("ok:", rep.ok)
for f in rep.findings:
    print("  [%s] %s" % (f.kind, f.detail))
'''))

EXAMPLES.append(("10_revocation.py", "撤销（整条链失效）", '''
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.revocation import RevocationList
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Chain

kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor"):
    kr.add(p, "k1", derive_key(p))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2, keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=kr)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
rl = RevocationList()
rl.revoke(child.id, "credential leaked", "2026-12-10T00:00:00Z")
hits = rl.revoked_in_chain(ch)
print("revoked entries:", [(e.delegation_id, e.reason) for e in hits])
print("chain is now unusable:", bool(hits))
'''))

EXAMPLES.append(("11_policy_rules.py", "声明式策略规则（JSON 数据）", '''
from delegatium.policy.evaluator import Evaluator, build_context
from delegatium.policy.rules import rules_from_list

rules = rules_from_list([
    {"id": "R-SCOPE", "when": {"kind": "scope"}, "verdict": "deny",
     "priority": 90, "reason": "越权"},
    {"id": "R-APPROVAL", "when": {"kind": "approval"}, "verdict": "ask",
     "priority": 80, "reason": "需批准"},
    {"id": "R-NOTE", "when": {"kind": "note"}, "verdict": "allow",
     "priority": 10, "reason": "通过"},
])
ev = Evaluator(rules)
for kind in ("scope", "approval", "note", "other"):
    verdict, hits = ev.decide(build_context(kind=kind))
    print("kind=%-9s verdict=%-5s rules=%s"
          % (kind, verdict, [h.rule_id for h in hits]))
'''))

EXAMPLES.append(("12_policy_unknown_key.py", "未知条件键 → PolicyError（不静默）", '''
from delegatium.contract.errors import PolicyError
from delegatium.policy.rules import rules_from_list

try:
    rules_from_list([{"id": "R", "when": {"signel_family": "x"},
                      "verdict": "deny"}])
    print("BUG: typo accepted (rule would never match)")
except PolicyError as exc:
    print("rejected:", exc)
'''))

AUTH_HEAD = '''
import os

from delegatium.authorize.decision import authorize
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Chain, Request
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES, _ = load_rules(os.path.join(ROOT, "configs", "presets", "standard.json"))
KR = KeyRing()
for _p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
    KR.add(_p, "k1", derive_key(_p))
'''

EXAMPLES.append(("13_authorize_allow.py", "正常授权 → allow", AUTH_HEAD + '''
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "100")], keyring=KR)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0,
                    budget=[("calls", "20")], keyring=KR)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
d = authorize(Request(actor="agt:executor", kind="read",
                      target="fs:/work/reports/q4.csv"),
              ch, Evaluator(RULES), KR, now="2026-12-10T00:00:00Z")
print("verdict:", d.verdict)
print("reasons:", d.reasons[:2])
'''))

EXAMPLES.append(("14_authorize_scope_deny.py", "越权请求 → deny", AUTH_HEAD + '''
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "100")], keyring=KR)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0,
                    budget=[("calls", "20")], keyring=KR)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
d = authorize(Request(actor="agt:executor", kind="write",
                      target="db:orders"),
              ch, Evaluator(RULES), KR, now="2026-12-10T00:00:00Z")
print("verdict:", d.verdict)
print("rule_ids:", d.rule_ids)
print("reason:", d.reasons[0])
'''))

EXAMPLES.append(("15_authorize_approval_ask.py", "敏感能力 → ask（人工批准）", AUTH_HEAD + '''
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["write:db:orders"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  require_approval=["write:db"], keyring=KR)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["write:db:orders"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=KR)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
d = authorize(Request(actor="agt:executor", kind="write",
                      target="db:orders"),
              ch, Evaluator(RULES), KR, now="2026-12-10T00:00:00Z")
print("verdict:", d.verdict)
print("approval_required:", d.approval_required)
'''))

EXAMPLES.append(("16_confused_deputy.py", "混淆代理检测（actor 不在链上）", '''
from delegatium.authorize.confused import detect_confused_deputy
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Chain, Request

kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
    kr.add(p, "k1", derive_key(p))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2, keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=kr)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
for actor in ("agt:executor", "agt:rogue"):
    rep = detect_confused_deputy(Request(actor=actor, kind="read",
                                         target="x"), ch)
    print("%-12s suspicious=%.2f %s"
          % (actor, rep.suspicious, rep.reasons[:1]))
'''))

EXAMPLES.append(("17_audit_hashchain.py", "哈希链账本（完整 → 篡改 → 断链）", '''
from dataclasses import replace

from delegatium.audit.hashchain import HashChainLedger

led = HashChainLedger()
led.append(kind="authorize", subject="agt:e", digest="d1", verdict="allow",
           ts="t1")
led.append(kind="authorize", subject="agt:e", digest="d2", verdict="deny",
           ts="t2")
print("valid:", led.verify()["ok"], "head:", led.head()[:16])

led._entries[0] = replace(led._entries[0], subject="agt:evil")
v = led.verify()
print("after tamper:", v["ok"], v["errors"][0][:40])
'''))

EXAMPLES.append(("18_audit_objstore.py", "内容寻址对象库（读出即校验）", '''
from delegatium.audit.objstore import ObjectStore, ObjectTampered

st = ObjectStore()
k = st.put({"decision": "allow", "digest": "abc"})
print("key:", k, "roundtrip:", st.get_json(k))
st._mem[k] = b'{"decision":"deny"}'
try:
    st.get(k)
except ObjectTampered as exc:
    print("tamper detected:", exc)
'''))

EXAMPLES.append(("19_audit_correlate.py", "会话关联（多身份 / 多链 → 可疑）", '''
from delegatium.audit.correlate import Correlator
from delegatium.contract.models import Decision, Request

c = Correlator()
c.add(Request(actor="agt:executor", kind="read", target="x", session="s1"),
      Decision(verdict="allow", chain_digest="c1"))
c.add(Request(actor="agt:executor", kind="write", target="x", session="s1"),
      Decision(verdict="deny", chain_digest="c1", reasons=("越权",)))
print(c.summary("s1").to_dict())
'''))

EXAMPLES.append(("20_pipeline_run.py", "管线：授权 + 记账 + 对象库", '''
import os

from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Request
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules
from delegatium.runtime.pipeline import DelegationPipeline
from delegatium.runtime.simulate import NOW, build_demo_chain

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
    kr.add(p, "k1", derive_key(p))
rules, _ = load_rules(os.path.join(ROOT, "configs", "presets", "standard.json"))
pipe = DelegationPipeline(Evaluator(rules), kr)
ch = build_demo_chain(kr)
dec = pipe.handle(Request(actor="agt:executor", kind="read",
                          target="fs:/work/reports/q4.csv",
                          session="s1"), chain=ch, now=NOW)
res = pipe.result()
print("verdict:", dec.verdict)
print("ledger entries:", len(pipe.ledger), "ledger ok:", pipe.verify()["ok"])
print("object key:", res.object_key, "chain:", res.chain_digest)
'''))

EXAMPLES.append(("21_simulate_all.py", "6 个内置场景一次跑完", '''
import os

from delegatium.chain.signing import KeyRing, derive_key
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules
from delegatium.runtime.pipeline import DelegationPipeline
from delegatium.runtime.simulate import SCENARIOS, run_simulation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
    kr.add(p, "k1", derive_key(p))
rules, _ = load_rules(os.path.join(ROOT, "configs", "presets", "standard.json"))
pipe = DelegationPipeline(Evaluator(rules), kr)
for (sid, name, exp), d in zip(SCENARIOS, run_simulation(pipe)):
    print("%s %-16s expect=%-5s got=%-5s %s"
          % (sid, name, exp, d.verdict,
             "OK" if d.verdict == exp else "MISMATCH"))
'''))

EXAMPLES.append(("22_report_render.py", "四种格式渲染（text/md/json/html）", '''
from delegatium.contract.models import Decision, Finding
from delegatium.report.render_html import render_html
from delegatium.report.render_json import render_json
from delegatium.report.render_md import render_md
from delegatium.report.render_text import render_text

ds = [Decision(verdict="deny", reasons=("越权",),
               findings=(Finding("R-SCOPE", "scope", "越权", "deny"),),
               chain_digest="abc123")]
print("--- text ---\\n" + render_text(ds))
print("--- md ---\\n" + render_md(ds))
print("--- json head ---\\n" + render_json(ds)[:80])
print("--- html head ---\\n" + render_html(ds)[:80])
'''))

EXAMPLES.append(("23_web_render.py", "只读看板（HTML + health JSON）", '''
from delegatium.web.app import App, render_health

app = App([{"verdict": "allow", "chain_digest": "c1",
            "rule_ids": ["R-NOTE"]}], health_fn=lambda: {"ok": True})
print("index head:", app.index_html()[:60])
print("health:", render_health({"ok": True,
                              "doctor": {"passed": 36, "total": 36}}))
'''))

EXAMPLES.append(("24_full_run.py", "端到端：签发 → 验证 → 授权 → 记账 → 报告", '''
import os

from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Chain, Request
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules
from delegatium.report.render_md import render_md
from delegatium.runtime.pipeline import DelegationPipeline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor"):
    kr.add(p, "k1", derive_key(p))
rules, _ = load_rules(os.path.join(ROOT, "configs", "presets", "standard.json"))
pipe = DelegationPipeline(Evaluator(rules), kr)

root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**", "write:db:orders"],
                  not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "10")], require_approval=["write:db"],
                  keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0,
                    budget=[("calls", "5")], keyring=kr)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
pipe.register_chain(ch)

decisions = []
for kind, target in (("read", "fs:/work/reports/q4.csv"),
                     ("write", "db:orders"),
                     ("read", "fs:/work/other/x.csv")):
    d = pipe.handle(Request(actor="agt:executor", kind=kind, target=target,
                            session="demo"), chain=ch,
                    now="2026-12-10T00:00:00Z")
    decisions.append(d)
print(render_md(decisions))
print("ledger ok:", pipe.verify()["ok"], "objects:", len(pipe.store))
'''))


def main():
    os.makedirs(EX, exist_ok=True)
    for fn, title, body in EXAMPLES:
        code = HDR.format(num=fn[:2], title=title, file=fn) + body
        with open(os.path.join(EX, fn), "w", encoding="utf-8",
                  newline="\n") as f:
            f.write(code)
    print("generated %d examples" % len(EXAMPLES))


if __name__ == "__main__":
    main()
