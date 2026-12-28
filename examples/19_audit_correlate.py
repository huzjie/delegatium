#!/usr/bin/env python3
"""示例 19：会话关联（多身份 / 多链 → 可疑）

跑法：python examples/19_audit_correlate.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.audit.correlate import Correlator
from delegatium.contract.models import Decision, Request

c = Correlator()
c.add(Request(actor="agt:executor", kind="read", target="x", session="s1"),
      Decision(verdict="allow", chain_digest="c1"))
c.add(Request(actor="agt:executor", kind="write", target="x", session="s1"),
      Decision(verdict="deny", chain_digest="c1", reasons=("越权",)))
print(c.summary("s1").to_dict())
