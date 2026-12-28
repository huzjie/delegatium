# ADR 0003：四值结论（ALLOW / ASK / DENY / ERROR）

二值（allow/deny）表达不了两件事：
  1. **ASK**：敏感能力需要一次人工点头，但「点头前不是拒绝」——
     把 ASK 压成 DENY 等于把审批流程从系统里删掉。
  2. **ERROR**：策略文件写坏 / 求值器异常。把异常并进 DENY，
     运维只会看到「拒绝了一堆」，永远发现不了策略坏了。

合并律 ERROR > DENY > ASK > ALLOW；`is_fail_closed(ASK)` 为 true
（无人工批准时按阻断处理）。
