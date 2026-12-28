# ADR 0011：每个 finding 都要过一遍策略表

规则按 `kind=scope` / `kind=signature` 命中具体发现，
不是按笼统的 `kind=request`。所以求值器对 st.findings 里每一条
（包括 allow 的 note）都构造一次上下文去查规则表。

最早写成只构造一次 kind=request 的上下文 → 所有 deny 规则都不命中 →
只剩「默认 deny」兜底，看着结论对，其实是错的路径（规则永远不触发）。
