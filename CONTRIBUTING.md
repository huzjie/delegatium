# CONTRIBUTING

- 改动先跑 `python -m unittest discover -s tests -q` 与 `python scripts/verify_all.py --fast`
- 规则/预设改动必须过 `check_presets` 与 `check_schema`
- 加能力或条件键时同步补语料与单测
- 改文档里的数字后跑 `python scripts/bump_claims.py`
