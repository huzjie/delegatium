"""审计层单测：哈希链账本 / 对象库 / 关联。"""
import json
import os
import tempfile
import unittest
from dataclasses import replace

from delegatium.audit.correlate import Correlator
from delegatium.audit.hashchain import (
    GENESIS,
    HashChainLedger,
    compute_entry_hash,
    verify_ledger,
)
from delegatium.audit.objstore import ObjectStore, ObjectTampered
from delegatium.contract.models import Decision, Request


class TestHashChain(unittest.TestCase):
    def _ledger(self):
        led = HashChainLedger()
        led.append(kind="authorize", subject="agt:e", digest="d1",
                   verdict="allow", ts="t1")
        led.append(kind="authorize", subject="agt:e", digest="d2",
                   verdict="deny", ts="t2")
        led.append(kind="delegate", subject="agt:e", digest="d3",
                   verdict="allow", ts="t3")
        return led

    def test_genesis_first(self):
        led = self._ledger()
        self.assertEqual(led.entries[0].prev_hash, GENESIS)
        self.assertEqual(led.entries[0].seq, 1)

    def test_valid(self):
        self.assertTrue(self._ledger().verify()["ok"])

    def test_head_is_last_hash(self):
        led = self._ledger()
        self.assertEqual(led.head(), led.entries[-1].entry_hash)
        self.assertEqual(len(led.head()), 64)

    def test_tamper_field(self):
        led = self._ledger()
        led._entries[0] = replace(led._entries[0], subject="agt:evil")
        v = led.verify()
        self.assertFalse(v["ok"])
        self.assertTrue(any("entry_hash" in e for e in v["errors"]))

    def test_tamper_seq(self):
        led = self._ledger()
        led._entries[1] = replace(led._entries[1], seq=99)
        v = led.verify()
        self.assertFalse(v["ok"])
        self.assertTrue(any("seq" in e for e in v["errors"]))

    def test_tamper_prev_hash(self):
        led = self._ledger()
        led._entries[1] = replace(led._entries[1], prev_hash="0" * 64)
        v = led.verify()
        self.assertFalse(v["ok"])
        self.assertTrue(any("prev_hash" in e for e in v["errors"]))

    def test_deleted_entry(self):
        led = self._ledger()
        led._entries.pop(1)
        v = led.verify()
        self.assertFalse(v["ok"])

    def test_compute_entry_hash_deterministic(self):
        a = compute_entry_hash(1, "t", "k", "s", "d", "allow", GENESIS)
        b = compute_entry_hash(1, "t", "k", "s", "d", "allow", GENESIS)
        self.assertEqual(a, b)
        self.assertNotEqual(
            a, compute_entry_hash(1, "t", "k", "s", "d", "deny", GENESIS))

    def test_jsonl_persist(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "ledger.jsonl")
            led = HashChainLedger(p)
            led.append(kind="authorize", subject="agt:e", digest="d1",
                       verdict="allow", ts="t1")
            led2 = HashChainLedger(p)
            self.assertEqual(len(led2), 1)
            self.assertTrue(led2.verify()["ok"])

    def test_verify_ledger_helper(self):
        led = self._ledger()
        self.assertTrue(verify_ledger(led.entries)["ok"])

    def test_load_jsonl_roundtrip(self):
        led = self._ledger()
        text = led.to_jsonl()
        led2 = HashChainLedger()
        led2.load_jsonl(text)
        self.assertEqual(len(led2), 3)
        self.assertEqual(led2.head(), led.head())


class TestObjectStore(unittest.TestCase):
    def test_put_get(self):
        st = ObjectStore()
        k = st.put({"a": 1})
        self.assertEqual(st.get_json(k), {"a": 1})

    def test_content_addressing(self):
        st = ObjectStore()
        k1 = st.put({"a": 1})
        k2 = st.put({"a": 1})
        self.assertEqual(k1, k2)

    def test_different_content_different_key(self):
        st = ObjectStore()
        self.assertNotEqual(st.put({"a": 1}), st.put({"a": 2}))

    def test_tamper_detected(self):
        st = ObjectStore()
        k = st.put({"a": 1})
        st._mem[k] = b'{"a": 2}'
        with self.assertRaises(ObjectTampered):
            st.get(k)

    def test_missing_returns_none(self):
        st = ObjectStore()
        self.assertIsNone(st.get("0" * 16))

    def test_persist(self):
        with tempfile.TemporaryDirectory() as d:
            st = ObjectStore(d)
            k = st.put({"x": 1})
            st2 = ObjectStore(d)
            self.assertTrue(st2.has(k))
            self.assertEqual(st2.get_json(k), {"x": 1})


class TestCorrelator(unittest.TestCase):
    def test_single_allow(self):
        c = Correlator()
        c.add(Request(actor="agt:e", kind="read", target="x", session="s"),
              Decision(verdict="allow", chain_digest="c1"))
        s = c.summary("s")
        self.assertEqual(s.total, 1)
        self.assertEqual(s.allowed, 1)
        self.assertFalse(s.suspicious())

    def test_many_denied_suspicious(self):
        c = Correlator()
        for i in range(3):
            c.add(Request(actor="agt:e", kind="read", target="x",
                          session="s"),
                  Decision(verdict="deny", chain_digest="c1",
                           reasons=("bad",)))
        s = c.summary("s")
        self.assertEqual(s.denied, 3)
        self.assertTrue(s.suspicious())

    def test_multiple_actors_suspicious(self):
        c = Correlator()
        c.add(Request(actor="agt:a", kind="read", target="x", session="s"),
              Decision(verdict="allow", chain_digest="c1"))
        c.add(Request(actor="agt:b", kind="read", target="x", session="s"),
              Decision(verdict="allow", chain_digest="c1"))
        self.assertTrue(c.summary("s").suspicious())

    def test_multiple_chains_suspicious(self):
        c = Correlator()
        c.add(Request(actor="agt:a", kind="read", target="x", session="s"),
              Decision(verdict="allow", chain_digest="c1"))
        c.add(Request(actor="agt:a", kind="read", target="x", session="s"),
              Decision(verdict="allow", chain_digest="c2"))
        self.assertTrue(c.summary("s").suspicious())

    def test_unknown_session(self):
        self.assertIsNone(Correlator().summary("nope"))


if __name__ == "__main__":
    unittest.main()
