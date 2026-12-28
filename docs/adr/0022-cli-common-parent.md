# ADR 0022：CLI 公共选项用父解析器

全局选项（--json / --preset）写在子命令之后要被认，必须用
parents=[common] 或把选项挂到子 parser 上。否则 argparse
报 unrecognized arguments。
