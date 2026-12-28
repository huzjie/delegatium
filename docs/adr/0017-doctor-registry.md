# ADR 0017：doctor 注册表用目录扫描

pkgutil 扫 evals/g_*.py，收集带 __SP_GROUP__ 的函数。
零组直接 ok=False —— 靠 import 顺序手写注册表的话，
`python -m delegatium doctor` 可能零组全绿其实什么都没查。
