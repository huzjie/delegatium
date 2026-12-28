# ADR 0025：ASK 在策略表里是独立 verdict

预设里 R-APPROVAL（kind=approval → ask）与 R-SCOPE-WIDEN（kind=scope
→ deny）优先级分明。同一条 finding 可以同时命中多条规则，
combine 取最强（DENY 压过 ASK），所以「越权 + 需要批准」最终是 deny。
