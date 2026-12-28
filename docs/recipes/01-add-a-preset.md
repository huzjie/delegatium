# 加一份策略预设

1. 在 `configs/presets/` 下新建 `<name>.json`（version/name/description/rules）
2. 每条规则必须有 id / when / verdict / priority
3. `python tools/check_presets.py` 必须 PASS
4. `python tools/check_schema.py` 必须 PASS
5. 若 README 写了预设数，跑 `python scripts/bump_claims.py` 更新 claims
