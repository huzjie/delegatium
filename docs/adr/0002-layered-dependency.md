# ADR 0002：分层单向依赖

10 层单向：contract(0) → caps(1) → chain/policy(2) → authorize/audit(3)
→ runtime(4) → report/web(5) → cli(6)。evals 旁路层不得被生产代码 import。

`tools/check_layers.py` 用 AST 扫 import，扫到 0 条 import 直接 FAIL ——
沉默的检查器比没有检查器更糟。
