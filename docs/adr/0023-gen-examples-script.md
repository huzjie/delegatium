# ADR 0023：示例由脚本生成

scripts/gen_examples.py 统一生成 24 个示例（每个自带 sys.path 垫片，
可单独运行）。改示例只改生成器，避免手写 24 份互相漂移。
