# ADR 0019：文档口径门禁

docs/claims.json 记录实测值（tests/presets/schemas/corpora/examples/
adrs/doctor_items/doctor_groups/py_modules），check_claims 比对，
不一致即 FAIL。加东西后跑 scripts/bump_claims.py。
README 里写的数字必须与实测一一对应，别沿用中途快照。
