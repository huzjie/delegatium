"""授权层单测：四值结论 / 混淆代理 / 预算账本。"""
import unittest

from delegatium.authorize.budget import BudgetLedger
from delegatium.authorize.confused import detect_confused_deputy
from delegatium.authorize.decision import Authorizer, authorize
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.revocation import RevocationList
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Chain, Request
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import rules_from_list

NOW = "2026-12-10T00:00:00Z"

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


def ring():
    kr = KeyRing()
    for p in ("usr:alice", "agt:p", "agt:e", "agt:rogue"):
        kr.add(p, "k1", derive_key(p))
    return kr


def chain(kr):
    r = issue_root(
        issuer="usr:alice", subject="agt:p",
        caps=["read:fs:/work/**", "write:db:orders", "read:db:orders"],
        not_before="2026-12-01T00:00:00Z",
        not_after="2026-12-31T00:00:00Z", max_depth=2,
        budget=[("calls", "100")], require_approval=["write:db"],
        keyring=kr)
    c = issue_child(parent=r, subject="agt:e",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0,
                    budget=[("calls", "20")], keyring=kr)
    return Chain(delegations=(r, c), root_principal="usr:alice")


class TestAuthorize(unittest.TestCase):
    def test_allow(self):
        kr = ring()
        d = authorize(Request(actor="agt:e", kind="read",
                              target="fs:/work/reports/q4.csv"),
                      chain(kr), Evaluator(RULES), kr, now=NOW)
        self.assertEqual(d.verdict, "allow")

    def test_scope_deny(self):
        kr = ring()
        d = authorize(Request(actor="agt:e", kind="write",
                              target="db:orders"),
                      chain(kr), Evaluator(RULES), kr, now=NOW)
        self.assertEqual(d.verdict, "deny")

    def test_expired_deny(self):
        kr = ring()
        d = authorize(Request(actor="agt:e", kind="read",
                              target="fs:/work/reports/a.csv"),
                      chain(kr), Evaluator(RULES), kr,
                      now="2026-12-20T00:00:00Z")
        self.assertEqual(d.verdict, "deny")

    def test_approval_ask(self):
        kr = ring()
        ch = chain(kr)
        leaf = issue_child(parent=ch.delegations[0], subject="agt:e",
                           caps=["write:db:orders"],
                           not_before="2026-12-01T00:00:00Z",
                           not_after="2026-12-15T00:00:00Z", max_depth=0,
                           budget=[("calls", "5")], keyring=kr)
        ch2 = Chain(delegations=(ch.delegations[0], leaf),
                    root_principal="usr:alice")
        d = authorize(Request(actor="agt:e", kind="write",
                              target="db:orders"), ch2, Evaluator(RULES),
                      kr, now=NOW)
        self.assertEqual(d.verdict, "ask")
        self.assertTrue(d.approval_required)

    def test_revoked_deny(self):
        kr = ring()
        ch = chain(kr)
        rl = RevocationList()
        rl.revoke(ch.delegations[0].id, "compromised", NOW)
        d = authorize(Request(actor="agt:e", kind="read",
                              target="fs:/work/reports/a.csv"),
                      ch, Evaluator(RULES), kr, now=NOW, revoked=rl)
        self.assertEqual(d.verdict, "deny")

    def test_budget_exceeded(self):
        kr = ring()
        d = authorize(Request(actor="agt:e", kind="read",
                              target="fs:/work/reports/a.csv",
                              budget_cost=[("calls", "50")]),
                      chain(kr), Evaluator(RULES), kr, now=NOW)
        self.assertEqual(d.verdict, "deny")

    def test_no_chain_deny(self):
        kr = ring()
        d = authorize(Request(actor="agt:e", kind="read",
                              target="fs:/work/reports/a.csv"),
                      None, Evaluator(RULES), kr, now=NOW)
        self.assertEqual(d.verdict, "deny")


class TestAuthorizerFacade(unittest.TestCase):
    def test_register_and_authorize_by_id(self):
        kr = ring()
        ev = Evaluator(RULES)
        authz = Authorizer(ev, kr)
        ch = chain(kr)
        cid = authz.add_chain(ch)
        d = authz.authorize(Request(actor="agt:e", kind="read",
                                    target="fs:/work/reports/a.csv",
                                    chain_id=cid), now=NOW)
        self.assertEqual(d.verdict, "allow")

    def test_budget_accumulates(self):
        kr = ring()
        authz = Authorizer(Evaluator(RULES), kr)
        ch = chain(kr)
        cid = authz.add_chain(ch)
        # 链上最小预算（逐段取 min）是 20：10+10=20 仍允许，第三次超限
        for _ in range(2):
            d = authz.authorize(Request(actor="agt:e", kind="read",
                                        target="fs:/work/reports/a.csv",
                                        chain_id=cid,
                                        budget_cost=[("calls", "10")]),
                                now=NOW)
            self.assertEqual(d.verdict, "allow")
        self.assertEqual(authz.budget_used(cid)["calls"], 20.0)
        d = authz.authorize(Request(actor="agt:e", kind="read",
                                    target="fs:/work/reports/a.csv",
                                    chain_id=cid,
                                    budget_cost=[("calls", "10")]),
                            now=NOW)
        self.assertEqual(d.verdict, "deny")


class TestConfusedDeputy(unittest.TestCase):
    def test_actor_not_on_chain(self):
        kr = ring()
        rep = detect_confused_deputy(
            Request(actor="agt:rogue", kind="read", target="x"), chain(kr))
        self.assertTrue(rep.is_suspicious())
        self.assertTrue(rep.reasons)

    def test_clean_actor(self):
        kr = ring()
        rep = detect_confused_deputy(
            Request(actor="agt:e", kind="read", target="x"), chain(kr))
        self.assertFalse(rep.is_suspicious())

    def test_none_chain(self):
        rep = detect_confused_deputy(Request(actor="agt:e", kind="read"),
                                     None)
        self.assertEqual(rep.suspicious, 0.0)


class TestBudgetLedger(unittest.TestCase):
    def test_consume_and_remaining(self):
        b = BudgetLedger()
        b.consume("c1", "calls", 30)
        rem = b.remaining("c1", [("calls", "100")])
        self.assertEqual(rem["calls"], 70.0)

    def test_negative_rejected(self):
        b = BudgetLedger()
        with self.assertRaises(ValueError):
            b.consume("c1", "calls", -1)

    def test_snapshot_roundtrip(self):
        b = BudgetLedger()
        b.consume("c1", "tokens", 5)
        snap = b.snapshot()
        b2 = BudgetLedger()
        b2.load(snap)
        self.assertEqual(b2.used("c1")["tokens"], 5.0)


if __name__ == "__main__":
    unittest.main()
