# -*- coding: utf-8 -*-
"""编辑器 2K 坐标映射回归（#91 C）。

校验「归一化坐标 ↔ 屏幕逻辑坐标」的映射符合 2K 契约
（`docs/2K_MIGRATION.md`：逻辑基准 2560×1440，PLAY 为 2560×1216），
并确认 `tools/level_editor.py` 与 `ui/level_editor_scene.py` 两处映射一致，
避免工具版和游戏内编辑器各画一套坐标。

不创建窗口：映射方法只依赖 `PLAY` 和 `node["p"]`，用 `object.__new__`
跳过 `__init__`，所以可以在无头 CI 里跑。
"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402,F401  只为让 pygame.Rect 可用

from memory_run.const import H, PLAY, W  # noqa: E402
from memory_run.ui.level_editor_scene import LevelEditorScene  # noqa: E402
from tools.level_editor import LevelEditor  # noqa: E402

# 覆盖四角、中心、边界附近和正好 1.0（会被夹到 right/bottom - 1）。
SAMPLES = (0.0, 0.02, 0.25, 0.5, 0.75, 0.98, 1.0)

EPS = 1e-3


def _samples():
    for px in SAMPLES:
        for py in SAMPLES:
            yield px, py


def _expected(px, py):
    return (int(PLAY.x + px * PLAY.w), int(PLAY.y + py * PLAY.h))


def _close(a, b, eps=EPS):
    return abs(a[0] - b[0]) <= eps and abs(a[1] - b[1]) <= eps


def check_canvas():
    assert (W, H) == (2560, 1440), "逻辑基准必须是 2560×1440，当前 %r" % ((W, H),)
    assert (PLAY.x, PLAY.y) == (0, 0), PLAY
    assert PLAY.w == W, "PLAY 必须铺满宽度：%r" % (PLAY,)
    assert PLAY.h == 1216, "PLAY 高度应为 1440-224：%r" % (PLAY,)


def check_mapping():
    tool = object.__new__(LevelEditor)
    scene = object.__new__(LevelEditorScene)

    for px, py in _samples():
        want = _expected(px, py)
        node = {"p": (px, py)}

        got_tool = tool._screen_center(node)
        got_scene = scene._screen_pos(node)

        assert got_tool == want, "工具版映射错: p=%r -> %r，应为 %r" % (
            (px, py), got_tool, want)
        assert got_scene == want, "游戏内编辑器映射错: p=%r -> %r，应为 %r" % (
            (px, py), got_scene, want)


def check_round_trip():
    """屏幕坐标反算回归一化坐标，误差只允许来自 int 截断（< 1px）。"""
    tool = object.__new__(LevelEditor)
    scene = object.__new__(LevelEditorScene)

    for px, py in _samples():
        point = _expected(px, py)
        back_tool = tool._canvas_pos(point)
        back_scene = scene._world_p(point)

        # 1.0 会被夹到 right-1 / bottom-1，允许 1px 对应的误差。
        assert _close(back_tool, (px, py), 1.0 / PLAY.w + EPS), \
            "工具版往返错: %r -> %r" % ((px, py), back_tool)
        assert _close(back_scene, back_tool, EPS), \
            "两个编辑器反算不一致: %r vs %r" % (back_scene, back_tool)


def check_clamp():
    """越界点击必须夹回 0..1，不能变成负数或 >1 的坐标。"""
    tool = object.__new__(LevelEditor)
    scene = object.__new__(LevelEditorScene)

    to_norm = ((tool._canvas_pos, "工具版"), (scene._world_p, "游戏内编辑器"))
    for pos in ((-500, -500), (PLAY.right + 500, PLAY.bottom + 500)):
        for fn, name in to_norm:
            px, py = fn(pos)
            assert 0.0 <= px <= 1.0 and 0.0 <= py <= 1.0, \
                "%s 没夹住越界坐标: %r -> %r" % (name, pos, (px, py))

    assert _close(tool._canvas_pos((PLAY.right + 500, PLAY.bottom + 500)),
                  (1.0, 1.0)), "右下越界应夹到 (1, 1)"


def check_card_text():
    """卡牌文案里的半径必须和 2K 换算一致，不能残留 1920 基准数字。"""
    from memory_run.content import card_defs

    assert card_defs.world_px(150) == 200, card_defs.world_px(150)
    assert card_defs.world_px(180) == 240, card_defs.world_px(180)

    sweep = card_defs.CARD_DEFS["SWEEP"]["desc"]
    lossy = card_defs.CARD_DEFS["LOSSY"]["desc"]
    assert "200" in sweep, sweep
    assert "240" in lossy, lossy


def main():
    check_canvas()
    print("[ok] 逻辑基准 2560×1440，PLAY 2560×1216")

    check_mapping()
    print("[ok] 归一化 ↔ 屏幕映射与工具版/游戏内编辑器一致")

    check_round_trip()
    print("[ok] 屏幕 → 归一化往返误差 < 1px")

    check_clamp()
    print("[ok] 越界点击夹回 0..1")

    check_card_text()
    print("[ok] 卡牌半径文案按 2K 换算（150→200，180→240）")

    print("LEVEL EDITOR 2K OK")


if __name__ == "__main__":
    main()
