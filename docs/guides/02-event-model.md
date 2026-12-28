# 请求模型（Request）

Request 字段：actor / kind / target / args / chain_id / session /
budget_cost / tags。

actor 是 principal id（`usr:` / `svc:` / `agt:` 前缀）。
kind 是动词（read/write/execute/delete/send/invoke/approve/admin）。
target 是资源（`fs:/work/...`、`db:orders`、`tool:shell`、`http://...`）。
