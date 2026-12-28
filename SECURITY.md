# SECURITY

- 密钥由 keyring 注入，不落盘；`derive_key` 只用于演示与测试
- 看板默认只读：没有写接口，任何 POST → 405
- 哈希链账本 + 内容寻址对象库：读出即校验，篡改抛 ObjectTampered
- 报告 HTML 全字段 html.escape
- 发现漏洞请通过 issue 私密渠道报告
