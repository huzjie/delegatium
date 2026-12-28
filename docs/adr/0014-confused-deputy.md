# ADR 0014：混淆代理检测

三条可判定特征（只看链本身，不需要额外状态）：
  1. 请求 actor 不在链上任何一段的 subject 里
  2. leaf.subject ≠ actor（拿了别人的链）
  3. 同一主体同时出现在 issuer 与 subject（角色反转）

链被多个 actor 复用看不出来 → 交给 Correlator 按 chain_digest 聚合。
