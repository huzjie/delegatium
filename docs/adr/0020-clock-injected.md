# ADR 0020：时间从参数注入（now）

validator / authorize 全部接受 `now` 参数（ISO8601 字符串），
不读系统时钟。好处：可测试、可回放、审计时能复算
「当时判了什么」。
