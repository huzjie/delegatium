#!/usr/bin/env python3
"""示例 12：未知条件键 → PolicyError（不静默）

跑法：python examples/12_policy_unknown_key.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.contract.errors import PolicyError
from delegatium.policy.rules import rules_from_list

try:
    rules_from_list([{"id": "R", "when": {"signel_family": "x"},
                      "verdict": "deny"}])
    print("BUG: typo accepted (rule would never match)")
except PolicyError as exc:
    print("rejected:", exc)
