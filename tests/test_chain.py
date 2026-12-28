"""委派链单测：签发 / 验签 / 验证 / 衰减 / 撤销。"""
import unittest

from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.revocation import RevocationList
from delegatium.chain.signing import KeyRing, derive_key, sign_payload
from delegatium.chain.validator import validate_chain
from delegatium.contract.errors import (
    CapabilityError,
    ChainError,
    ScopeError,
    SignatureError,
    TimeError,
)
from delegatium.contract.models import Chain, Delegation

NOW = "2026-12-10T00:00:00Z"


def ring():
    kr = KeyRing()
    for p in ("usr:alice", "agt:p", "agt:e", "agt:x"):
        kr.add(p, "k1", derive_key(p))
    return kr


def root(kr):
    return issue_root(
        issuer="usr:alice", subject="agt:p",
        caps=["read:fs:/work/**", "write:db:orders"],
        not_before="2026-12-01T00:00:00Z",
        not_after="2026-12-31T00:00:00Z", max_depth=2,
        budget=[("calls", "100")], keyring=kr)


class TestIssue(unittest.TestCase):
    def test_root_signed(self):
        d = root(ring())
        self.assertEqual(len(d.signature), 64)
        self.assertEqual(d.depth_left, 2)
        self.assertEqual(d.parent, "")

    def test_child_signed_and_linked(self):
        kr = ring()
        r = root(kr)
        c = issue_child(parent=r, subject="agt:e",
                        caps=["read:fs:/work/reports/*"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=0,
                        keyring=kr)
        self.assertEqual(c.parent, r.id)
        self.assertEqual(c.issuer, r.subject)
        self.assertEqual(c.max_depth, 0)

    def test_child_widen_rejected(self):
        kr = ring()
        with self.assertRaises(ScopeError):
            issue_child(parent=root(kr), subject="agt:e",
                        caps=["delete:db:orders"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=0,
                        keyring=kr)

    def test_child_time_expand_rejected(self):
        kr = ring()
        with self.assertRaises(TimeError):
            issue_child(parent=root(kr), subject="agt:e",
                        caps=["read:fs:/work/a.csv"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2027-01-15T00:00:00Z", max_depth=0,
                        keyring=kr)

    def test_child_time_before_parent_rejected(self):
        kr = ring()
        with self.assertRaises(TimeError):
            issue_child(parent=root(kr), subject="agt:e",
                        caps=["read:fs:/work/a.csv"],
                        not_before="2026-11-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=0,
                        keyring=kr)

    def test_depth_clamped_by_parent(self):
        kr = ring()
        c = issue_child(parent=root(kr), subject="agt:e",
                        caps=["read:fs:/work/a.csv"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=99,
                        keyring=kr)
        self.assertEqual(c.max_depth, 1)

    def test_depth_exhausted_rejected(self):
        kr = ring()
        r = root(kr)
        c = issue_child(parent=r, subject="agt:e",
                        caps=["read:fs:/work/a.csv"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=0,
                        keyring=kr)
        with self.assertRaises(CapabilityError):
            issue_child(parent=c, subject="agt:x",
                        caps=["read:fs:/work/a.csv"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-10T00:00:00Z", max_depth=0,
                        keyring=kr)

    def test_budget_clamped(self):
        kr = ring()
        c = issue_child(parent=root(kr), subject="agt:e",
                        caps=["read:fs:/work/a.csv"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=0,
                        budget=[("calls", "500")], keyring=kr)
        self.assertEqual(dict(c.budget)["calls"], "100")

    def test_missing_key_raises(self):
        kr = KeyRing()
        kr.add("usr:nobody", "k1", "s")
        with self.assertRaises(ChainError):
            issue_root(issuer="usr:alice", subject="agt:p",
                       caps=["read:fs:/work/**"],
                       not_before="2026-12-01T00:00:00Z",
                       not_after="2026-12-15T00:00:00Z", keyring=kr)


class TestValidate(unittest.TestCase):
    def _chain(self, kr):
        return Chain(delegations=(root(kr),), root_principal="usr:alice")

    def test_valid_chain(self):
        kr = ring()
        rep = validate_chain(self._chain(kr), kr, now=NOW)
        self.assertTrue(rep.ok)

    def test_tampered_field(self):
        kr = ring()
        r = root(kr)
        bad = Delegation(
            id=r.id, issuer=r.issuer, subject=r.subject, caps=r.caps,
            not_before=r.not_before, not_after=r.not_after,
            max_depth=r.max_depth, depth_left=r.depth_left,
            budget=r.budget, require_approval=r.require_approval,
            parent=r.parent, signature=r.signature,
            meta=dict(r.meta, tampered=True))
        rep = validate_chain(Chain(delegations=(bad,),
                                   root_principal="usr:alice"), kr, now=NOW)
        self.assertFalse(rep.ok)
        self.assertTrue(any(f.kind == "signature" for f in rep.findings))

    def test_wrong_signature(self):
        kr = ring()
        r = root(kr)
        bad = Delegation(
            id=r.id, issuer=r.issuer, subject=r.subject, caps=r.caps,
            not_before=r.not_before, not_after=r.not_after,
            max_depth=r.max_depth, depth_left=r.depth_left, budget=r.budget,
            require_approval=r.require_approval, parent=r.parent,
            signature="f" * 64, meta=dict(r.meta))
        rep = validate_chain(Chain(delegations=(bad,),
                                   root_principal="usr:alice"), kr, now=NOW)
        self.assertFalse(rep.ok)

    def test_empty_chain(self):
        kr = ring()
        rep = validate_chain(Chain(), kr, now=NOW)
        self.assertFalse(rep.ok)

    def test_expired(self):
        kr = ring()
        rep = validate_chain(self._chain(kr), kr, now="2027-01-01T00:00:00Z")
        self.assertFalse(rep.ok)
        self.assertTrue(any(f.kind == "expiry" for f in rep.findings))

    def test_not_yet_valid(self):
        kr = ring()
        rep = validate_chain(self._chain(kr), kr, now="2026-11-01T00:00:00Z")
        self.assertFalse(rep.ok)

    def test_broken_link(self):
        kr = ring()
        r = root(kr)
        c = issue_child(parent=r, subject="agt:e",
                        caps=["read:fs:/work/a.csv"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=0,
                        keyring=kr)
        ch = Chain(delegations=(r, c), root_principal="usr:alice")
        # 把链首删掉 → 第 2 段没有父链
        rep = validate_chain(Chain(delegations=(c,),
                                   root_principal="usr:alice"), kr, now=NOW)
        self.assertFalse(rep.ok)

    def test_replay_detected(self):
        kr = ring()
        r = root(kr)
        rep = validate_chain(Chain(delegations=(r, r),
                                   root_principal="usr:alice"), kr, now=NOW)
        self.assertFalse(rep.ok)
        self.assertTrue(any(f.kind == "chain" for f in rep.findings))

    def test_revoked(self):
        kr = ring()
        r = root(kr)
        rl = RevocationList()
        rl.revoke(r.id, "compromised", NOW)
        self.assertTrue(rl.revoked_in_chain(
            Chain(delegations=(r,), root_principal="usr:alice")))


class TestSigning(unittest.TestCase):
    def test_hmac_matches(self):
        sig = sign_payload({"a": 1}, "secret")
        self.assertEqual(len(sig), 64)
        self.assertEqual(sig, sign_payload({"a": 1}, "secret"))
        self.assertNotEqual(sig, sign_payload({"a": 1}, "other"))

    def test_keyring_rotate(self):
        kr = KeyRing()
        kr.add("p", "k1", "s1")
        kr.rotate("p", "k2", "s2")
        self.assertEqual(kr.current("p")[0], "k2")
        self.assertEqual(kr.secret_for("p", "k1"), "s1")
        self.assertEqual(len(kr.keys("p")), 2)


if __name__ == "__main__":
    unittest.main()
