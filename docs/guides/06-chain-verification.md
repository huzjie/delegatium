# 链验证六关

1. 结构：有序、链首无父、逐段 parent/issuer 链接正确、无重放
2. 签名：每段 HMAC-SHA256 校验（keyring 里 issuer 的任意密钥）
3. 能力：子 ⊆ 父
4. 深度：子 max_depth ≤ 父 depth_left-1
5. 预算：子预算逐条 ≤ 父
6. 有效期：子窗口 ⊆ 父窗口（可注入 now）
