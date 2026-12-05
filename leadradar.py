#!/usr/bin/env python3
"""B2B 获客雷达 · 便捷入口。

等价于 `python -m leadlib.cli`。直接运行本脚本即可：
    python leadradar.py --help
"""
import sys

from leadlib.cli import main

if __name__ == "__main__":
    sys.exit(main())
