# -*- coding: utf-8 -*-
"""Git 地图运行时：移动、merge、revert、快照、存档与 App 接线回归。"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from memory_run.content.level_schema import load_levels
from memory_run.run.mapsave import (
    SaveError, capture_run, load_map_state, load_session, restore_run,
    save_session,
)
from memory_run.run.mapstate import (
    GOP_START, MERGE_COST, MapState, MapStateError, REVERT_COST,
)
from memory_run.run.runstate import RunState
from tools.map_test import layer_runtime


def main():
    data = layer_runtime()

    payload = {"hp": 100, "shards": 0, "log": []}
    state = MapState(data, gop=GOP_START,
                     payload_provider=lambda: payload,
                     payload_restorer=lambda value: payload.update(value))

    assert state.head == "c00"
    assert state.gop == GOP_START
    assert state.cleared == {"c00"}
    assert state.snapshots["c00"]["gop"] == GOP_START
    assert state.reachable() == ["a1", "b1", "c1"]
    assert "a1" in state.visible() and "b1" in state.visible()
    # 视野 N=3：起点在 L3，沿 L3 看到 c1 / c2 / c3
    assert "c1" in state.visible()
    assert "c2" in state.visible()
    assert "c3" in state.visible()

    # 基础移动 + 提交
    assert state.arrive("b1")
    payload["hp"] = 90
    assert state.complete()
    assert state.cleared == {"c00", "b1"}
    assert state.snapshots["b1"]["payload"]["hp"] == 90
    assert state.reachable() == ["b2"]

    assert state.arrive("b2")
    payload["hp"] = 80
    assert state.complete()
    assert state.gop == GOP_START

    # merge：b2 -> a3（相邻 lane、下一 rank、同段、视野内）
    assert state.can_merge("a3")[0], state.can_merge("a3")
    assert state.merge("a3")
    assert state.gop == GOP_START - MERGE_COST
    assert any(link["from"] == "b2" and link["to"] == "a3"
               for link in state.created_links)
    assert "a3" in state.reachable()

    # 非法 merge：Boss / 已通关 / 已有连接；不扣 GOP
    before = state.gop
    assert not state.can_merge("d4")[0]
    assert not state.merge("d4")
    assert state.gop == before
    assert not state.merge("a3")
    assert state.gop == before

    # revert 回 start：撤销通关、奖励、连接与 GOP
    assert state.revert("c00")
    assert state.head == "c00"
    assert state.cleared == {"c00"}
    assert state.created_links == []
    assert state.gop == GOP_START - REVERT_COST
    assert payload["hp"] == 100
    assert state.snapshots["c00"]["gop"] == state.gop
    assert not state.can_revert("c00")[0], "GOP 不足时不应再回滚"
    assert not state.revert("c00")

    # 回滚点之后可以重新选路
    assert state.arrive("a1")
    payload["hp"] = 70
    assert state.complete()
    assert state.snapshots["a1"]["payload"]["hp"] == 70
    assert state.cleared == {"c00", "a1"}

    # 快照持久化
    dumped = state.to_dict()
    rebuilt = MapState.from_dict(dumped)
    assert rebuilt.head == state.head
    assert rebuilt.cleared == state.cleared
    assert rebuilt.gop == state.gop
    assert rebuilt.snapshots["a1"]["payload"]["hp"] == 70

    # 会话存档
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "run.json"
        save_session(state, seed=123, layer_index=0,
                     run={"fields": {"hp": 70}}, path=path)
        session = load_session(path)
        assert session["version"] == 1
        assert session["seed"] == 123
        assert session["run"]["fields"]["hp"] == 70
        restored = load_map_state(session)
        assert restored.head == state.head
        assert restored.gop == state.gop

        path.write_text("{not json", encoding="utf-8")
        try:
            load_session(path)
        except SaveError:
            pass
        else:
            raise AssertionError("损坏存档应该抛 SaveError")

    # RunState 快照
    level = load_levels()[0]
    run = RunState(level=level, deck_keys=["CUT", "CUT", "LOSSY"])
    run.hp = 73
    run.shards = 11
    run.deck.grid.dead.add((0, 0))
    snapshot = capture_run(run)

    run.hp = 1
    run.shards = 0
    run.deck.grid.dead.clear()
    run.deck.cards.clear()
    restore_run(run, snapshot)

    assert run.hp == 73 and run.shards == 11
    assert [card.key for card in run.deck.cards] == ["CUT", "CUT", "LOSSY"]
    assert (0, 0) in run.deck.grid.dead
    assert run.level["code"] == level["code"]

    # 非法地图直接拒绝
    bad = dict(data)
    bad["commits"] = []
    try:
        MapState(bad)
    except MapStateError:
        pass
    else:
        raise AssertionError("非法地图应该抛 MapStateError")

    # App 最小接入：进入地图、战斗节点、提交、自动存档、占位绘制、回滚
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    import pygame
    from memory_run.run import mapsave
    from memory_run.ui.app import App

    with tempfile.TemporaryDirectory() as folder:
        mapsave.SAVE_PATH = Path(folder) / "run.json"
        app = App(fullscreen=False, headless=True)
        app.run = RunState(level=level, deck_keys=["CUT"])
        assert app.start_map(data)
        assert app.state == "map"
        assert app.run.map is app.map_state
        assert app.map_enter_node("b1")
        assert app.state == "battle"
        app.battle.result = {"cleared": True}
        app.on_battle_finished()
        assert app.state == "map"
        assert app.map_state.head == "b1"
        assert "b1" in app.map_state.cleared
        assert mapsave.SAVE_PATH.exists()
        app.draw()
        assert app.map_revert("c00")
        assert app.map_state.head == "c00"
        pygame.quit()

    # 读档：成功恢复地图与 RunState；损坏存档回标题不崩
    with tempfile.TemporaryDirectory() as folder:
        mapsave.SAVE_PATH = Path(folder) / "run.json"
        app = App(fullscreen=False, headless=True)
        app.run = RunState(level=level, deck_keys=["CUT"])
        assert app.start_map(data)
        assert app.map_enter_node("b1")
        app.battle.result = {"cleared": True}
        app.on_battle_finished()
        assert app.save_map_session()

        app2 = App(fullscreen=False, headless=True)
        assert app2.load_map_session()
        assert app2.state == "map"
        assert app2.map_state.cleared == {"c00", "b1"}
        assert app2.run.hp == app.run.hp
        assert [card.key for card in app2.run.deck.cards] == ["CUT"]
        pygame.quit()

        mapsave.SAVE_PATH.write_text("{bad", encoding="utf-8")
        app3 = App(fullscreen=False, headless=True)
        assert not app3.load_map_session()
        assert app3.state == "title"
        assert app3.notice
        pygame.quit()

    print("MAP RUNTIME OK")


if __name__ == "__main__":
    main()
