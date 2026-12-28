"""契约层单测：规范化 / 摘要 / 结论合并 / 能力解析。"""
import unittest

from delegatium.contract.canonical import (
    canonical_digest,
    canonical_json,
    content_hash,
    short_id,
)
from delegatium.contract.verdict import (
    Verdict,
    combine,
    is_blocking,
    is_fail_closed,
    rank,
)
from delegatium.caps.algebra import covers, parse_capability


class TestCanonical(unittest.TestCase):
    def test_key_order_independent(self):
        self.assertEqual(canonical_json({"b": 1, "a": 2}),
                         canonical_json({"a": 2, "b": 1}))

    def test_digest_changes_with_content(self):
        self.assertNotEqual(canonical_digest({"a": 1}),
                            canonical_digest({"a": 2}))

    def test_compact_separators(self):
        self.assertEqual(canonical_json({"a": 1, "b": 2}),
                         '{"a":1,"b":2}')

    def test_nested_dict_sorted(self):
        self.assertEqual(canonical_json({"x": {"b": 1, "a": 2}}),
                         '{"x":{"a":2,"b":1}}')

    def test_content_hash_len(self):
        self.assertEqual(len(content_hash("abc")), 32)

    def test_short_id_len(self):
        self.assertEqual(len(short_id({"a": 1})), 12)


class TestVerdict(unittest.TestCase):
    def test_combine_order(self):
        self.assertEqual(combine([Verdict.ALLOW, Verdict.ASK]),
                         Verdict.ASK)
        self.assertEqual(combine([Verdict.ASK, Verdict.DENY]),
                         Verdict.DENY)
        self.assertEqual(combine([Verdict.DENY, Verdict.ERROR]),
                         Verdict.ERROR)

    def test_combine_empty_is_allow(self):
        self.assertEqual(combine([]), Verdict.ALLOW)

    def test_is_blocking(self):
        self.assertTrue(is_blocking(Verdict.DENY))
        self.assertTrue(is_blocking(Verdict.ERROR))
        self.assertFalse(is_blocking(Verdict.ASK))
        self.assertFalse(is_blocking(Verdict.ALLOW))

    def test_is_fail_closed(self):
        self.assertTrue(is_fail_closed(Verdict.ASK))
        self.assertTrue(is_fail_closed(Verdict.DENY))
        self.assertFalse(is_fail_closed(Verdict.ALLOW))

    def test_rank(self):
        self.assertLess(rank(Verdict.ALLOW), rank(Verdict.ASK))
        self.assertLess(rank(Verdict.ASK), rank(Verdict.DENY))
        self.assertLess(rank(Verdict.DENY), rank(Verdict.ERROR))


class TestParseCapability(unittest.TestCase):
    def test_two_orders_equivalent(self):
        a = parse_capability("read:fs:/work/**")
        b = parse_capability("fs:read:/work/**")
        self.assertEqual(a.kind, "read")
        self.assertEqual(a.target, "fs:/work/**")
        self.assertEqual(b.kind, "read")
        self.assertEqual(b.target, "fs:/work/**")

    def test_constraints_parsed(self):
        c = parse_capability("read:fs:/work/**?env=prod&region=cn")
        self.assertEqual(dict(c.constraints), {"env": "prod",
                                               "region": "cn"})

    def test_dict_form(self):
        c = parse_capability({"kind": "write", "target": "db:orders",
                              "constraints": {"row_limit": "100"}})
        self.assertEqual(c.kind, "write")
        self.assertEqual(dict(c.constraints), {"row_limit": "100"})

    def test_bad_kind_raises(self):
        with self.assertRaises(ValueError):
            parse_capability("bogus:whatever")

    def test_missing_constraint_eq_raises(self):
        with self.assertRaises(ValueError):
            parse_capability("read:fs:/work?env")

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            parse_capability("")


if __name__ == "__main__":
    unittest.main()
