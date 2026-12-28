# 哈希链账本与对象库

每次 handle 之后：
  ledger.append(kind="authorize", digest=decision.digest, ...)
  store.put(decision.to_dict())
`pipe.verify()` 返回 ok/entries/head/errors。
