#!/usr/bin/env python3
"""示例 18：内容寻址对象库（读出即校验）

跑法：python examples/18_audit_objstore.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.audit.objstore import ObjectStore, ObjectTampered

st = ObjectStore()
k = st.put({"decision": "allow", "digest": "abc"})
print("key:", k, "roundtrip:", st.get_json(k))
st._mem[k] = b'{"decision":"deny"}'
try:
    st.get(k)
except ObjectTampered as exc:
    print("tamper detected:", exc)
