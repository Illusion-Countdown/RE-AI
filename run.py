# -*- coding: utf-8 -*-
"""启动《悬垂：内存远征》DANGLING RUN。

    python run.py                                  无边框全屏（2560×1440 逻辑，2K 屏 1:1）
    python run.py --windowed                       窗口 2560×1440
    python run.py --windowed --resolution 1080p    1080p 窗口（0.75 等比缩放）
    python run.py --shots                          无头生成截图
    python run.py --editor                         打开关卡编辑器
"""
import os
import sys

# Windows 高 DPI：必须在 pygame/SDL 初始化前声明按显示器 DPI 感知。
# 否则在 150% 缩放（如 2560×1600 屏幕）下，SDL 只报告 1707×1067 逻辑像素，
# 2560×1440 画布会被缩小渲染再被 Windows 拉伸，无法得到原生 2K。
if sys.platform == "win32":
    os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")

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
