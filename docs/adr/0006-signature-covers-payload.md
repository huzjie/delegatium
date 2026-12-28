# ADR 0006：签名覆盖整个 payload（不含 signature 自身）

签名不能覆盖自己。payload = 除 signature 外的所有字段（含 meta），
对 canonical_json(payload) 做 HMAC-SHA256。

canonical_json 固定 sort_keys + 紧凑分隔符 + 不转义中文 ——
否则同一份对象两种键顺序两个摘要，会把「同一凭证」判成「被改过」。
