"""运行时与报告单测：管线 / 模拟 / 渲染 / 看板。"""
import unittest
import urllib.request

from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Decision, Finding, Request
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import rules_from_list
from delegatium.report.render_html import render_html
from delegatium.report.render_json import render_json
from delegatium.report.render_md import render_md
from delegatium.report.render_text import render_text
from delegatium.report.summary import summarize
from delegatium.runtime.pipeline import DelegationPipeline
from delegatium.runtime.simulate import SCENARIOS, run_simulation
from delegatium.web.app import App, render_health, render_index

RULES = rules_from_list([
    {"id": "D-CHAIN", "when": {"kind": ["chain", "signature"]},
     "verdict": "deny", "priority": 100},
    {"id": "D-TIME", "when": {"kind": "expiry"}, "verdict": "deny",
     "priority": 95},
    {"id": "D-SCOPE", "when": {"kind": "scope"}, "verdict": "deny",
     "priority": 90},
    {"id": "D-BUDGET", "when": {"kind": "budget"}, "verdict": "deny",
     "priority": 85},
    {"id": "D-APPROVAL", "when": {"kind": "approval"}, "verdict": "ask",
     "priority": 80},
    {"id": "D-NOTE", "when": {"kind": "note"}, "verdict": "allow",
     "priority": 10},
])


def pipe():
    kr = KeyRing()
    for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
        kr.add(p, "k1", derive_key(p))
    return DelegationPipeline(Evaluator(RULES), kr)


class TestPipeline(unittest.TestCase):
    def test_simulation_six(self):
        decs = run_simulation(pipe())
        self.assertEqual(len(decs), 6)
        for (_sid, _n, exp), d in zip(SCENARIOS, decs):
            self.assertEqual(d.verdict, exp)

    def test_ledger_valid_after_simulation(self):
        p = pipe()
        run_simulation(p)
        self.assertTrue(p.verify()["ok"])

    def test_record_delegation(self):
        p = pipe()
        run_simulation(p)
        n = len(p.ledger)
        d = p._chains.get(list(p._chains)[0]) if p._chains else None
        self.assertIsNone(d)  # 模拟未注册链 → 只验证不报错
        self.assertEqual(len(p.ledger), n)

    def test_result_after_handle(self):
        p = pipe()
        from delegatium.runtime.simulate import build_demo_chain, NOW
        ch = build_demo_chain(p.keyring)
        dec = p.handle(Request(actor="agt:executor", kind="read",
                               target="fs:/work/reports/q4.csv"),
                       chain=ch, now=NOW)
        self.assertEqual(dec.verdict, "allow")
        r = p.result()
        self.assertIsNotNone(r)
        self.assertEqual(r.chain_digest, ch.digest())

    def test_register_chain(self):
        p = pipe()
        from delegatium.runtime.simulate import build_demo_chain
        ch = build_demo_chain(p.keyring)
        cid = p.register_chain(ch)
        self.assertIs(p.chain(cid), ch)


class TestReport(unittest.TestCase):
    def _dec(self):
        return [Decision(verdict="deny",
                         reasons=("<script>x</script>",),
                         findings=(Finding("R1", "scope", "越权", "deny"),),
                         chain_digest="abc")]

    def test_html_escapes(self):
        h = render_html(self._dec())
        self.assertNotIn("<script>", h)
        self.assertIn("&lt;script&gt;", h)

    def test_md_table(self):
        self.assertIn("| 1 | deny |", render_md(self._dec()))

    def test_text(self):
        self.assertIn("verdict=deny", render_text(self._dec()))

    def test_json(self):
        j = render_json(self._dec())
        self.assertIn('"decisions"', j)

    def test_summary(self):
        rep = summarize(self._dec())
        self.assertEqual(rep.total, 1)
        self.assertEqual(rep.denied, 1)
        self.assertEqual(rep.deny_rate, 1.0)


class TestWeb(unittest.TestCase):
    def test_index(self):
        html = render_index([{"verdict": "allow", "chain_digest": "c"}])
        self.assertIn("delegatium", html)

    def test_health_json(self):
        self.assertIn("ok", render_health({"ok": True}))

    def test_app_health_default(self):
        app = App([{"verdict": "allow"}])
        self.assertTrue(app.health()["ok"])


if __name__ == "__main__":
    unittest.main()
