#!/usr/bin/env python3
"""示例 17：哈希链账本（完整 → 篡改 → 断链）

跑法：python examples/17_audit_hashchain.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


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
