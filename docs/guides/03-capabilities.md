# 能力模型

能力是三元组 (kind, target, constraints)，两种写法都接受：
`read:fs:/work/**` 与 `fs:read:/work/**`。

约束 `?env=prod&region=cn`：约束更严的子能力仍被父覆盖；
约束放松（父有限制子没有）则不再覆盖。
