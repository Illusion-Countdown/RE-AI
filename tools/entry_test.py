# -*- coding: utf-8 -*-
"""正式游戏入口：标题 → 第一层简报 → Git 地图；自定义关卡流程不受影响。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.content.map_schema import validate_map
from memory_run.ui.app import App
from memory_run.ui.entry import default_layer_map, load_entry_map


def _click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                              {"pos": pos, "button": 1})


def _key(key):
    return pygame.event.Event(pygame.KEYDOWN, {"key": key})


def main():
    # 1. 兜底骨架：25 commit / 30 path / 3 rung，schema 校验通过
    data = default_layer_map()
    assert not validate_map(data), validate_map(data)
    assert len(data["commits"]) == 25
    assert len(data["links"]) == 33
    types = [c["type"] for c in data["commits"]]
    assert types.count("battle") == 5, types.count("battle")
    assert types.count("event") == 6, types.count("event")
    assert types.count("shop") == 6, types.count("shop")
    assert types.count("reward") == 4, types.count("reward")
    assert types.count("boss") == 2, types.count("boss")
    assert types.count("guardian") == 1

    # 2. 入口地图：优先正式数据，没有就用占位骨架
    layer, placeholder = load_entry_map()
    assert not validate_map(layer), validate_map(layer)
    assert layer["id"] == "layer_runtime"
    assert layer["start"] == "c00" and layer["guardian"] == "g00"

    # 3. 标题：正式入口与自定义关卡是两个独立入口
    app = App(fullscreen=False, headless=True)
    app.state = "title"
    app.draw()
    assert "campaign" in app.ui and "start" in app.ui
    app.ev_title(_click(app.ui["campaign"].center))
    assert app.state == "entry", app.state
    app.draw()
    assert "enter" in app.ui and "back" in app.ui

    # 4. Esc 返回标题；再进一次，确认入口可反复打开
    app.ev_entry(_key(pygame.K_ESCAPE))
    assert app.state == "title"
    app.draw()
    app.ev_title(_click(app.ui["campaign"].center))
    assert app.state == "entry"

    # 5. 进入第一层：创建 RunState + MapState，HEAD 在起点
    assert app.start_campaign()
    assert app.state == "map", app.state
    assert app.map_state is not None
    assert app.run is not None and app.run.map is app.map_state
    assert app.map_state.head == "c00"
    assert sorted(app.map_state.reachable()) == ["a1", "b1", "c1"]
    assert app.map_state.gop == 3
    assert [c.key for c in app.run.deck.cards] == ["CUT", "SWEEP", "ECC"]
    app.draw()

    # 6. 占位节点可进入并回到地图，不会软锁
    assert app.map_enter_node("a1")
    assert app.map_state.head == "a1"
    assert app.state == "map"
    assert app.map_state.reachable(), "占位节点后仍应有可达节点"

    # 7. 自定义关卡流程不受影响：标题 → 选关 → 选卡
    app.state = "title"
    app.draw()
    app.ev_title(_click(app.ui["start"].center))
    assert app.state == "level", app.state
    app.draw()
    assert "start" in app.ui and "back" in app.ui
    app.ev_level(_click(app.ui["start"].center))
    assert app.state == "cards", app.state
    pygame.quit()

    print("ENTRY OK")


if __name__ == "__main__":
    main()
