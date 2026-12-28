# ADR 0010：默认 deny（fail-closed）

策略表没有任何规则命中时，走 default_verdict = deny。
默认 allow 的话，规则文件被截断/清空/漏写都会变成「全放行」——
最惨的事故。

只把 ask/deny/error 送进 combine；allow 是「通过」信号不是结论；
没有任何 allow 命中时回落 default_verdict。
