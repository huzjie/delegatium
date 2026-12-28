"""能力代数单测：覆盖 / 求交 / 衰减 / 约束。"""
import unittest

from delegatium.caps.algebra import (
    attenuate,
    cap_set_covers,
    covers,
    intersect,
    parse_capability,
    tighten,
)
from delegatium.caps.attenuate import (
    clamp_budget,
    clamp_depth,
    merge_budget,
)
from delegatium.contract.models import Delegation


class TestCovers(unittest.TestCase):
    def test_star_one_segment(self):
        self.assertFalse(covers(parse_capability("read:fs:/work/*"),
                                parse_capability("read:fs:/work/sub/a.csv")))
        self.assertTrue(covers(parse_capability("read:fs:/work/*"),
                               parse_capability("read:fs:/work/a.csv")))

    def test_double_star_multi_segment(self):
        self.assertTrue(covers(parse_capability("read:fs:/work/**"),
                               parse_capability("read:fs:/work/a/b/c.csv")))

    def test_glob_star_does_not_cross(self):
        self.assertFalse(covers(parse_capability("read:fs:**"),
                                parse_capability("read:fs:/a/b")))

    def test_read_does_not_cover_write(self):
        self.assertFalse(covers(parse_capability("read:db:orders"),
                                parse_capability("write:db:orders")))

    def test_admin_covers_any(self):
        self.assertTrue(covers(parse_capability("admin:db:orders"),
                               parse_capability("read:db:orders")))

    def test_constraint_stricter_covered(self):
        self.assertTrue(covers(
            parse_capability("write:db:orders"),
            parse_capability("write:db:orders?row_limit=100")))

    def test_constraint_looser_not_covered(self):
        self.assertFalse(covers(
            parse_capability("write:db:orders?row_limit=100"),
            parse_capability("write:db:orders")))


class TestIntersect(unittest.TestCase):
    def test_narrow_target(self):
        c = intersect(parse_capability("read:fs:/work/**"),
                      parse_capability("read:fs:/work/reports/*"))
        self.assertIsNotNone(c)
        self.assertEqual(c.target, "fs:/work/reports/*")

    def test_no_intersection(self):
        self.assertIsNone(intersect(parse_capability("read:db:orders"),
                                    parse_capability("write:db:orders")))

    def test_conflicting_constraints(self):
        self.assertIsNone(intersect(parse_capability("read:db:orders?env=a"),
                                    parse_capability("read:db:orders?env=b")))

    def test_union_constraints(self):
        c = intersect(parse_capability("read:db:orders?env=prod"),
                      parse_capability("read:db:orders?region=cn"))
        self.assertEqual(dict(c.constraints),
                         {"env": "prod", "region": "cn"})


class TestAttenuate(unittest.TestCase):
    def test_attenuate_narrow(self):
        p = parse_capability("read:fs:/work/**")
        w = parse_capability("read:fs:/work/reports/*")
        out = attenuate(p, w)
        self.assertEqual(out.target, "fs:/work/reports/*")

    def test_attenuate_rejects_widen(self):
        with self.assertRaises(ValueError):
            attenuate(parse_capability("read:fs:/work/reports/*"),
                      parse_capability("read:fs:/work/**"))

    def test_tighten_keeps_covered_only(self):
        out = tighten(
            [parse_capability("read:fs:/work/a.csv"),
             parse_capability("read:fs:/other/b.csv")],
            [parse_capability("read:fs:/work/**")])
        self.assertEqual([c.target for c in out], ["fs:/work/a.csv"])

    def test_cap_set_covers_reports_widen(self):
        bad = cap_set_covers(
            [parse_capability("read:fs:/work/**")],
            [parse_capability("write:fs:/work/a.csv")])
        self.assertEqual(len(bad), 1)


class TestAttenuateNumbers(unittest.TestCase):
    def _d(self, **kw):
        base = dict(id="x", issuer="a", subject="b")
        base.update(kw)
        return Delegation(**base)

    def test_clamp_depth_root(self):
        self.assertEqual(clamp_depth(None, 3), 3)

    def test_clamp_depth_child(self):
        p = self._d(depth_left=3, max_depth=3)
        self.assertEqual(clamp_depth(p, 5), 2)

    def test_clamp_depth_exhausted(self):
        p = self._d(depth_left=0, max_depth=0)
        with self.assertRaises(Exception):
            clamp_depth(p, 1)

    def test_clamp_budget(self):
        p = self._d(budget=(("calls", "100"),))
        out = dict(clamp_budget(p, [("calls", "50")]))
        self.assertEqual(out["calls"], "50")

    def test_merge_budget_min(self):
        out = dict(merge_budget([("calls", "100")], [("calls", "50")]))
        self.assertEqual(out["calls"], "50")


if __name__ == "__main__":
    unittest.main()
