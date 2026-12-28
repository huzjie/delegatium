# 结论语义

| 值 | 含义 | is_blocking | 无人工批准时 |
|---|---|---|---|
| allow | 放行 | 否 | 放行 |
| ask | 需人工批准 | 否（等） | 阻断（fail-closed） |
| deny | 明确拒绝 | 是 | 阻断 |
| error | 求值异常 | 是 | 阻断 |

合并律 ERROR > DENY > ASK > ALLOW。
