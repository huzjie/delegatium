# 预算账本

条目键值（calls / tokens / usd），逐段取 min。已用按 chain_digest 聚合，
只在 ALLOW 时扣减。超限 → BUDGET-EXCEEDED deny。
负数消耗直接 ValueError（额度会被越用越多）。
