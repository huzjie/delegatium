# 灰度上线（audit-only → strict）

1. 先用 `configs/presets/audit-only.json`：全部 allow、只记录
2. 跑几天看账本里 deny/ask 的分布（report 的 summary）
3. 切 standard → 观察误报
4. 切 strict / prod-lockdown 作生产默认
5. 每步都用同一批语料回归（corpora/*.jsonl）
