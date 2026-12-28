# ADR 0013：人工批准契约沿链传递

父委派的 require_approval 是「敏感能力契约」：子委派必须原样传递，
不能悄悄去掉。验证器检查子.require_approval ⊇ 父.require_approval
（丢了 → APPROVAL-DROPPED deny）。

命中时结论是 ASK 不是 DENY：系统在等一个明确的人工决定。
