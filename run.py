# -*- coding: utf-8 -*-
"""启动《悬垂：内存远征》DANGLING RUN。

    python run.py            全屏
    python run.py --windowed 窗口
    python run.py --windowed --resolution 1080p
    python run.py --windowed --resolution 2k
    python run.py --shots    无头生成截图
    python run.py --editor   打开关卡编辑器
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _main():
    if "--editor" in sys.argv:
        from tools.level_editor import main as editor_main
        args = [a for a in sys.argv[1:] if a != "--editor"]
        raise SystemExit(editor_main(args))
    from memory_run.app import main
    main()


if __name__ == "__main__":
    _main()
