"""策略层单测：已加载预设 / 条件求值 / 默认 deny / 规则错误。"""
import os
import unittest

from delegatium.contract.errors import PolicyError
from delegatium.policy.evaluator import Evaluator, build_context
from delegatium.policy.rules import load_rules, rules_from_list

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESET = os.path.join(ROOT, "configs", "presets", "standard.json")


class TestPolicyRules(unittest.TestCase):
    def test_load_standard(self):
        rules, digest = load_rules(PRESET)
        self.assertGreaterEqual(len(rules), 5)
        self.assertEqual(len(digest), 16)

    def test_duplicate_id_rejected(self):
        with self.assertRaises(PolicyError):
            rules_from_list([
                {"id": "A", "when": {"kind": "note"}, "verdict": "allow"},
                {"id": "A", "when": {"kind": "note"}, "verdict": "deny"}])

    def test_unknown_condition_rejected(self):
        with self.assertRaises(PolicyError):
            rules_from_list([
                {"id": "A", "when": {"signel_family": "x"},
                 "verdict": "deny"}])

    def test_bad_verdict_rejected(self):
        with self.assertRaises(PolicyError):
            rules_from_list([
                {"id": "A", "when": {"kind": "note"}, "verdict": "nope"}])

    def test_empty_rules_rejected(self):
        with self.assertRaises(PolicyError):
            rules_from_list([])

    def test_priority_sorted_desc(self):
        rules = rules_from_list([
            {"id": "LOW", "when": {"kind": "note"}, "verdict": "allow",
             "priority": 1},
            {"id": "HIGH", "when": {"kind": "note"}, "verdict": "deny",
             "priority": 100}])
        ev = Evaluator(rules)
        self.assertEqual(ev.rules[0].id, "HIGH")


class TestConditions(unittest.TestCase):
    def _ev(self, rules):
        return Evaluator(rules_from_list(rules))

    def test_kind_list(self):
        ev = self._ev([{"id": "R", "when": {"kind": ["scope", "chain"]},
                        "verdict": "deny"}])
        ctx = build_context(kind="scope")
        self.assertTrue(ev.evaluate(ctx))

    def test_min_weight(self):
        ev = self._ev([{"id": "R", "when": {"min_weight": 0.8},
                        "verdict": "deny"}])
        self.assertTrue(ev.evaluate(build_context(weight=0.9)))
        self.assertFalse(ev.evaluate(build_context(weight=0.5)))

    def test_target_glob(self):
        ev = self._ev([{"id": "R", "when": {"target": "fs:/work/**"},
                        "verdict": "deny"}])
        self.assertTrue(ev.evaluate(build_context(target="fs:/work/a/b")))
        self.assertFalse(ev.evaluate(build_context(target="fs:/other/a")))

    def test_capability_kind(self):
        ev = self._ev([{"id": "R", "when": {"capability_kind": "write"},
                        "verdict": "ask"}])
        self.assertTrue(ev.evaluate(build_context(capability_kind="write")))
        self.assertFalse(ev.evaluate(build_context(capability_kind="read")))

    def test_depth_ge(self):
        ev = self._ev([{"id": "R", "when": {"depth": 3},
                        "verdict": "deny"}])
        self.assertTrue(ev.evaluate(build_context(depth=3)))
        self.assertFalse(ev.evaluate(build_context(depth=2)))

    def test_tag(self):
        ev = self._ev([{"id": "R", "when": {"tag": "urgent"},
                        "verdict": "deny"}])
        self.assertTrue(ev.evaluate(build_context(tags=["urgent", "x"])))
        self.assertFalse(ev.evaluate(build_context(tags=["other"])))

    def test_chain_has(self):
        ev = self._ev([{"id": "R", "when": {"chain_has": "write:db:orders"},
                        "verdict": "deny"}])
        self.assertTrue(ev.evaluate(
            build_context(chain_caps=["write:db:orders"])))
        self.assertFalse(ev.evaluate(build_context(chain_caps=["read:db:x"])))

    def test_and_all_conditions(self):
        ev = self._ev([{"id": "R",
                        "when": {"kind": "scope", "min_weight": 0.9},
                        "verdict": "deny"}])
        self.assertTrue(ev.evaluate(build_context(kind="scope", weight=1.0)))
        self.assertFalse(ev.evaluate(build_context(kind="scope", weight=0.1)))
        self.assertFalse(ev.evaluate(build_context(kind="note", weight=1.0)))

    def test_default_verdict(self):
        ev = self._ev([{"id": "R", "when": {"kind": "never"},
                        "verdict": "allow"}])
        verdict, hits = ev.decide(build_context(kind="scope"))
        self.assertEqual(verdict, "deny")
        self.assertEqual(hits, [])

    def test_consistency_ok(self):
        rules, _ = load_rules(PRESET)
        self.assertEqual(Evaluator(rules).check_consistency(), [])


if __name__ == "__main__":
    unittest.main()
