# 测试与门禁

单测：`python -m unittest discover -s tests -q`
门禁：`python scripts/verify_all.py --fast`（10 道）
全部：`python scripts/verify_all.py`（含单测与 24 示例）

门禁清单：check_deps / check_layers / check_presets / check_schema /
check_corpus / check_docs / check_claims / check_pipeline / check_cli /
healthcheck。
