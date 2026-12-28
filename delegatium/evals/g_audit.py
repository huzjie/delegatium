"""自检组：审计层（哈希链账本 / 对象库 / 关联）。"""

from __future__ import annotations

from ..audit.correlate import Correlator
from ..audit.hashchain import GENESIS, HashChainLedger
from ..audit.objstore import ObjectStore, ObjectTampered
from ..contract.models import Decision, Request
from .registry import CheckResult, group


@group("audit", "审计层检查")
def group_audit():
    res = []
    led = HashChainLedger()
    led.append(kind="authorize", subject="agt:e", digest="d1",
               verdict="allow", ts="t1")
    led.append(kind="authorize", subject="agt:e", digest="d2",
               verdict="deny", ts="t2")
    v = led.verify()
    res.append(CheckResult("audit/hashchain-valid", v["ok"],
                           "两条记录链完整"))

    # 改字段 → entry_hash 对不上
    bad = HashChainLedger()
    bad._entries = list(led.entries)
    first = bad._entries[0]
    from dataclasses import replace
    bad._entries[0] = replace(first, subject="agt:evil")
    v2 = bad.verify()
    res.append(CheckResult("audit/hashchain-tamper",
                           not v2["ok"] and any("entry_hash" in e
                                                for e in v2["errors"]),
                           "改字段 → 检测到篡改"))

    # 断链：prev_hash 接不上
    bad2 = HashChainLedger()
    bad2._entries = list(led.entries)
    bad2._entries[1] = replace(bad2._entries[1], prev_hash="0" * 64)
    v3 = bad2.verify()
    res.append(CheckResult("audit/hashchain-broken",
                           not v3["ok"] and any("prev_hash" in e
                                                for e in v3["errors"]),
                           "断链 → 检测到"))

    # 对象库：内容寻址 + 篡改检测
    st = ObjectStore()
    k = st.put({"a": 1})
    res.append(CheckResult("audit/objstore-roundtrip",
                           st.get_json(k) == {"a": 1}, "存/取一致"))
    st._mem[k] = b'{"a":2}'
    try:
        st.get(k)
        caught = False
    except ObjectTampered:
        caught = True
    res.append(CheckResult("audit/objstore-tamper", caught,
                           "读出校验 → 抛 ObjectTampered"))

    # 关联：多身份/多链 → 可疑
    cor = Correlator()
    cor.add(Request(actor="agt:a", kind="read", target="x", session="s"),
            Decision(verdict="allow", chain_digest="c1"))
    cor.add(Request(actor="agt:b", kind="read", target="x", session="s"),
            Decision(verdict="deny", chain_digest="c2"))
    s = cor.summary("s")
    res.append(CheckResult("audit/correlate-suspicious",
                           s is not None and s.suspicious(),
                           "多身份 → 会话可疑"))
    return res
