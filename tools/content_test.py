# -*- coding: utf-8 -*-
"""自定义关卡格式与初始牌组的最小回归。"""
import copy
import os
import sys
import tempfile
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.content import ROOMS, RUN_ROOMS
from memory_run.content.level_schema import (
    ENEMY_NAMES, GATE_LOCK_LIMIT, KEEP_ENEMIES, enemy_radius, load_level_file,
    load_levels, new_level, node_hp, normalize_level, save_level,
    validate_level,
)
from memory_run.run.runstate import RunState
from memory_run.ui.battle_factory import create_battle


NEW_KINDS = ("RUNNER", "BRUTE", "MARKSMAN", "SHORT",
             "SPLITTER", "GATE", "LOH")


def check_v06_enemies():
    """v0.6 新敌人：内容表、编辑器槽位与 GATE 双锁配置。"""
    expected_hp = {
        "RUNNER": 20, "BRUTE": 96, "MARKSMAN": 48, "SHORT": 12,
        "SPLITTER": 96, "GATE": 96, "LOH": 320,
    }
    assert set(NEW_KINDS) <= set(KEEP_ENEMIES)
    assert len(KEEP_ENEMIES) == 14, KEEP_ENEMIES
    for kind in KEEP_ENEMIES:
        assert kind in ENEMY_NAMES, kind
        assert enemy_radius(kind) > 0, kind
    for kind, hp in expected_hp.items():
        assert node_hp(kind) == hp, (kind, node_hp(kind), hp)
    assert enemy_radius("LOH") > enemy_radius("SHORT")

    from tools.level_editor import LevelEditor
    ed = LevelEditor()
    rects = ed._enemy_rects()
    assert len(rects) == len(KEEP_ENEMIES)
    for i, (kind, rect) in enumerate(rects):
        assert 14 <= rect.x and rect.right <= 294 and rect.bottom <= 440
        for _other_kind, other in rects[i + 1:]:
            assert not rect.colliderect(other), (rect, other)
        assert ed._panel_click(rect.center)
        assert ed.kind == kind, (ed.kind, kind)

    # Shift+1-7 选择右列的新敌人，不破坏旧 1-7 快捷键。
    ed.handle(pygame.event.Event(
        pygame.KEYDOWN, {"key": pygame.K_1, "mod": pygame.KMOD_LSHIFT,
                         "unicode": "!"}))
    assert ed.kind == KEEP_ENEMIES[7]

    # 新敌人可放置并通过校验，GATE 自动获得 gate_id 和两条锁边。
    ed = LevelEditor()
    ed.new_level()
    root = ed.level["nodes"][0]
    placed = {}
    for i, kind in enumerate(NEW_KINDS):
        ed.kind = kind
        ed.count = 1
        ed.add_node((0.16 + i * 0.1, 0.36 + (i % 2) * 0.24))
        placed[kind] = ed.level["nodes"][-1]
    ed.edge_kind = "STRONG"
    for kind in NEW_KINDS:
        if kind == "SHORT":
            continue
        ed.add_edge(root, placed[kind])
    ed.add_edge(placed["RUNNER"], placed["GATE"])

    gate = placed["GATE"]
    assert gate["gate_id"] == gate["id"]
    assert gate["gate_locks"] == [root["id"], placed["RUNNER"]["id"]]
    assert not validate_level(ed.level), validate_level(ed.level)

    # 锁模式：取消一条锁后数据不完整，换一条补回即可保存。
    gate_edges = [i for i, e in enumerate(ed.edges)
                  if e[0] in (root["id"], placed["RUNNER"]["id"])
                  and e[1] == gate["id"] and e[2] == "STRONG"]
    assert len(gate_edges) == 2
    ed._toggle_gate_lock(gate_edges[0])
    assert len(gate["gate_locks"]) == 1
    assert validate_level(ed.level), "少一条锁应被校验拒绝"
    ed._toggle_gate_lock(gate_edges[0])
    assert len(gate["gate_locks"]) == GATE_LOCK_LIMIT
    assert not validate_level(ed.level), validate_level(ed.level)

    # 显式 gate_locks：保存/加载保留字段，锁边排前并真的被战斗采纳。
    level = new_level("unit_gate_content", "GATE CONTENT", "GATE 内容测试")
    level["nodes"].extend([
        {"id": "a", "kind": "MINION", "p": [0.2, 0.5],
         "name": "a", "hp": node_hp("MINION")},
        {"id": "b", "kind": "MINION", "p": [0.4, 0.5],
         "name": "b", "hp": node_hp("MINION")},
        {"id": "c", "kind": "MINION", "p": [0.6, 0.5],
         "name": "c", "hp": node_hp("MINION")},
        {"id": "g", "kind": "GATE", "p": [0.5, 0.7],
         "name": "g", "hp": node_hp("GATE"), "gate_id": "double_lock",
         "gate_locks": ["c", "b"]},
    ])
    level["edges"] = [
        ["scope", "a", "STRONG"],
        ["scope", "g", "STRONG"],
        ["b", "g", "STRONG"],
        ["c", "g", "STRONG"],
        ["a", "g", "STRONG"],
    ]
    assert not validate_level(level), validate_level(level)
    for bad_locks in (["b"], ["b", "b"], ["b", "c", "a"]):
        bad = copy.deepcopy(level)
        bad["nodes"][-1]["gate_locks"] = bad_locks
        assert validate_level(bad), "非法 gate_locks 应被拒绝: %r" % bad_locks
    stale = copy.deepcopy(level)
    stale["nodes"][-1]["gate_locks"] = ["c", "missing"]
    assert not validate_level(stale), "旧来源应在归一化时修复"
    repaired = normalize_level(stale)
    repaired_gate = next(n for n in repaired["nodes"]
                         if n["kind"] == "GATE")
    assert repaired_gate["gate_locks"] == ["c", "scope"]

    with tempfile.TemporaryDirectory() as folder:
        loaded = load_level_file(
            save_level(level, Path(folder) / "gate_content.json"))
    loaded_gate = next(n for n in loaded["nodes"] if n["kind"] == "GATE")
    assert loaded_gate["gate_id"] == "double_lock"
    assert loaded_gate["gate_locks"] == ["c", "b"]
    assert {tuple(e[:2]) for e in loaded["edges"][:2]} == {
        ("b", "g"), ("c", "g")}

    battle = create_battle(RunState(level=loaded, deck_keys=[]))
    gate_node = battle.by_id["g"]
    inv = {id(n): key for key, n in battle.by_id.items()}
    locked = {inv[id(e.src)] for e in battle.graph.incoming(gate_node, "STRONG")
              if getattr(e, "gate_lock", False)}
    assert locked == {"b", "c"}, locked
    assert battle.gate_lock_count(gate_node) == 2

    # 自定义关卡里 7 种新敌人都能生成，并且都能被清掉。
    spawn = new_level("unit_v06_spawn", "V06 SPAWN", "新敌人刷怪测试")
    root = spawn["nodes"][0]
    for i, kind in enumerate(NEW_KINDS):
        spawn["nodes"].append({
            "id": "new_" + kind.lower(), "kind": kind,
            "p": [0.15 + i * 0.1, 0.38 + (i % 2) * 0.22],
            "name": "%s.%02d" % (kind, i + 1), "hp": node_hp(kind),
        })
    spawn["edges"] = [
        ["scope", "new_runner", "STRONG"],
        ["scope", "new_brute", "STRONG"],
        ["scope", "new_marksman", "STRONG"],
        ["scope", "new_splitter", "STRONG"],
        ["scope", "new_loh", "STRONG"],
        ["scope", "new_gate", "STRONG"],
        ["new_runner", "new_gate", "STRONG"],
    ]
    assert not validate_level(spawn), validate_level(spawn)
    with tempfile.TemporaryDirectory() as folder:
        loaded_spawn = load_level_file(
            save_level(spawn, Path(folder) / "spawn.json"))
    battle = create_battle(RunState(level=loaded_spawn, deck_keys=[]))
    battle.state = "playing"
    battle.intro_t = 0.0
    kinds = {n.kind for n in battle.graph.nodes if n.alive}
    assert set(NEW_KINDS) <= kinds, kinds
    guard = 0
    while (any(n.alive and n.hostile for n in battle.graph.nodes)
           and guard < 100):
        for node in list(battle.graph.nodes):
            if node.alive and node.hostile:
                battle.apply_damage(node, 999999, source="content_test")
        guard += 1
    assert not any(n.alive and n.hostile for n in battle.graph.nodes)
    battle.check_clear()
    assert battle.state == "clear", battle.state


def check_showcase_and_defaults():
    """#165：示例关卡、节点默认字段与游戏内编辑器背包。"""
    levels = load_levels()
    codes = {lv.get("code") for lv in levels}
    assert "custom_01" in codes, "旧关卡必须继续可加载"
    showcase = next(lv for lv in levels if lv.get("code") == "enemy_showcase")
    kinds = {n["kind"] for n in showcase["nodes"] if n["kind"] != "ROOT"}
    assert set(NEW_KINDS) <= kinds, kinds
    assert not validate_level(showcase), validate_level(showcase)
    gate = next(n for n in showcase["nodes"] if n["kind"] == "GATE")
    assert gate["gate_id"] == "gate_showcase"
    assert gate["gate_locks"] == ["scope", "runner_1"]
    splitter = next(n for n in showcase["nodes"] if n["kind"] == "SPLITTER")
    assert splitter.get("split_gen") == 0
    loh = next(n for n in showcase["nodes"] if n["kind"] == "LOH")
    assert loh.get("pinned") is True

    # 示例关卡可以直接开战，并能走到清场状态。
    battle = create_battle(RunState(level=showcase, deck_keys=[]))
    battle.state = "playing"
    battle.intro_t = 0.0
    assert set(NEW_KINDS) <= {n.kind for n in battle.graph.nodes
                              if n.alive}
    guard = 0
    while (any(n.alive and n.hostile for n in battle.graph.nodes)
           and guard < 100):
        for node in list(battle.graph.nodes):
            if node.alive and node.hostile:
                battle.apply_damage(node, 999999, source="showcase_test")
        guard += 1
    assert not any(n.alive and n.hostile for n in battle.graph.nodes)
    battle.check_clear()
    assert battle.state == "clear", battle.state

    # 旧/手写关卡缺少状态字段时，归一化补默认值；非法类型应被校验拒绝。
    raw = new_level("unit_defaults_165", "DEFAULTS 165", "默认字段")
    raw["nodes"].extend([
        {"id": "split", "kind": "SPLITTER", "p": [0.3, 0.4],
         "name": "SPLITTER.01", "hp": node_hp("SPLITTER")},
        {"id": "loh_165", "kind": "LOH", "p": [0.6, 0.4],
         "name": "LOH.01", "hp": node_hp("LOH")},
    ])
    raw["edges"] = [["scope", "split", "STRONG"],
                    ["scope", "loh_165", "STRONG"]]
    assert not validate_level(raw), validate_level(raw)
    norm = normalize_level(raw)
    by_id = {n["id"]: n for n in norm["nodes"]}
    assert by_id["split"]["split_gen"] == 0
    assert by_id["loh_165"]["pinned"] is True
    assert not validate_level(norm), validate_level(norm)
    bad = copy.deepcopy(raw)
    bad["nodes"][1]["split_gen"] = -1
    assert validate_level(bad), "split_gen < 0 应拒绝"
    bad = copy.deepcopy(raw)
    bad["nodes"][2]["pinned"] = "yes"
    assert validate_level(bad), "非布尔 pinned 应拒绝"
    with tempfile.TemporaryDirectory() as folder:
        loaded = load_level_file(
            save_level(raw, Path(folder) / "defaults_165.json"))
    by_id = {n["id"]: n for n in loaded["nodes"]}
    assert by_id["split"]["split_gen"] == 0
    assert by_id["loh_165"]["pinned"] is True

    # 多波次中的新 kind 和 GATE 字段保存/读取后仍然保留。
    wave = new_level("unit_wave_165", "WAVE 165", "波次新敌人")
    wave["nodes"].append({
        "id": "base_runner", "kind": "RUNNER", "p": [0.3, 0.4],
        "name": "RUNNER.01", "hp": node_hp("RUNNER")})
    wave["edges"].append(["scope", "base_runner", "STRONG"])
    wave["extra_waves"] = [{
        "name": "WAVE 2",
        "wait": 0.2,
        "nodes": [
            {"id": "w_brute", "kind": "BRUTE", "p": [0.4, 0.3],
             "name": "BRUTE.01", "hp": node_hp("BRUTE")},
            {"id": "w_mark", "kind": "MARKSMAN", "p": [0.6, 0.3],
             "name": "MARKSMAN.01", "hp": node_hp("MARKSMAN")},
            {"id": "w_short", "kind": "SHORT", "p": [0.5, 0.4],
             "name": "SHORT.01", "hp": node_hp("SHORT")},
            {"id": "w_split", "kind": "SPLITTER", "p": [0.35, 0.5],
             "name": "SPLITTER.01", "hp": node_hp("SPLITTER")},
            {"id": "w_loh", "kind": "LOH", "p": [0.65, 0.5],
             "name": "LOH.01", "hp": node_hp("LOH")},
            {"id": "w_gate", "kind": "GATE", "p": [0.5, 0.6],
             "name": "GATE.01", "hp": node_hp("GATE")},
        ],
        "edges": [
            ["w_brute", "w_gate", "STRONG"],
            ["w_mark", "w_gate", "STRONG"],
        ],
    }]
    assert not validate_level(wave), validate_level(wave)
    with tempfile.TemporaryDirectory() as folder:
        loaded_wave = load_level_file(
            save_level(wave, Path(folder) / "wave_165.json"))
    wnodes = {n["id"]: n for n in loaded_wave["extra_waves"][0]["nodes"]}
    assert wnodes["w_split"]["split_gen"] == 0
    assert wnodes["w_loh"]["pinned"] is True
    assert wnodes["w_gate"]["gate_id"] == "w_gate"
    assert wnodes["w_gate"]["gate_locks"] == ["w_brute", "w_mark"]

    # 游戏内编辑器复制波次后会重映射节点 id，GATE 的旧锁边来源应自动修复。
    from memory_run.ui.level_editor_scene import LevelEditorScene
    copy_scene = LevelEditorScene(loaded_wave)
    copy_scene.wave_index = 1
    copy_scene._copy_wave()
    assert not validate_level(copy_scene.level), validate_level(
        copy_scene.level)
    with tempfile.TemporaryDirectory() as folder:
        copied_loaded = load_level_file(save_level(
            copy_scene.level, Path(folder) / "copy_165.json"))
    copied_wave = copied_loaded["extra_waves"][-1]
    copied_gate = next(n for n in copied_wave["nodes"]
                       if n["kind"] == "GATE")
    copied_ids = {n["id"] for n in copied_wave["nodes"]}
    assert len(copied_gate["gate_locks"]) == 2
    assert set(copied_gate["gate_locks"]) <= copied_ids
    for src in copied_gate["gate_locks"]:
        assert [src, copied_gate["id"], "STRONG"] in copied_wave["edges"]

    # 游戏内编辑器（#165 要求的背包/快捷栏）能选到全部 7 种新敌人并放置。
    scene = LevelEditorScene(new_level(
        "unit_scene_165", "SCENE 165", "游戏内编辑器"))
    rects = dict(scene._inventory_rects())
    assert set(NEW_KINDS) <= set(rects)
    assert len(rects) == len(KEEP_ENEMIES) == 14
    for i, kind in enumerate(NEW_KINDS):
        scene.hot_index = i % 9
        scene._inventory_click(rects[kind].center)
        assert scene.hotbar[scene.hot_index] == kind
        scene._place((0.25 + i * 0.08, 0.4))
        assert scene.level["nodes"][-1]["kind"] == kind
    assert not validate_level(scene.level), validate_level(scene.level)
    with tempfile.TemporaryDirectory() as folder:
        scene_path = save_level(
            scene.level, Path(folder) / "scene_165.json")
        scene_loaded = load_level_file(scene_path)
    scene_battle = create_battle(
        RunState(level=scene_loaded, deck_keys=[]))
    assert set(NEW_KINDS) <= {n.kind for n in scene_battle.graph.nodes
                              if n.alive}


def main():
    assert len(ROOMS) == len(RUN_ROOMS) and ROOMS, ROOMS
    assert {n["kind"] for n in ROOMS[0]["nodes"]} <= set(KEEP_ENEMIES) | {"ROOT"}
    assert not validate_level(ROOMS[0]), validate_level(ROOMS[0])

    bad = copy.deepcopy(ROOMS[0])
    bad["edges"].append(["scope", "missing", "STRONG"])
    assert validate_level(bad), "missing edge endpoint should fail"

    bad = copy.deepcopy(ROOMS[0])
    bad["nodes"][1]["p"] = [2.0, 0.5]
    assert validate_level(bad), "out-of-range p should fail"

    empty = new_level("unit_empty", "UNIT EMPTY", "单元空关")
    assert not validate_level(empty)
    assert empty["nodes"][0]["kind"] == "ROOT"

    level = load_levels()[0]
    r = RunState(level=level, deck_keys=["CUT", "CUT", "LOSSY"])
    assert [c.key for c in r.deck.cards] == ["CUT", "CUT", "LOSSY"]

    r0 = RunState(level=level, deck_keys=[])
    assert r0.deck.cards == []
    pygame.init()
    pygame.display.set_mode((1600, 900))
    b = create_battle(r0)
    assert b.room["code"] == level["code"]
    assert any(n.kind == "ROOT" for n in b.graph.nodes)
    boss = next(n for n in b.graph.nodes if n.kind == "GC_CORE")
    for edge in [e for e in b.graph.edges if e.dst is boss and e.alive]:
        b.cut_edge(edge)
    assert boss.alive, "boss must not be erased by cutting its in-edge"

    # 后续波次：第一波清空后应自动刷出 extra_waves[0]。
    wave_level = new_level("unit_wave", "UNIT WAVE", "单元波次")
    wave_level["nodes"].append(
        {"id": "base", "kind": "MINION", "p": [0.5, 0.5],
         "name": "BASE", "hp": 24})
    wave_level["edges"].append(["scope", "base", "STRONG"])
    wave_level["extra_waves"] = [{
        "wait": 0.2,
        "nodes": [{"id": "w2", "kind": "MINION", "p": [0.4, 0.5],
                   "name": "WAVE.02", "hp": 24}],
        "edges": [],
    }]
    assert not validate_level(wave_level), validate_level(wave_level)
    wr = RunState(level=wave_level, deck_keys=["CUT"])
    wb = create_battle(wr)
    wb.state = "playing"
    wb.intro_t = 0
    for n in list(wb.graph.nodes):
        if n.alive and n.hostile:
            wb.apply_damage(n, 99999, source="test")
    inp = {"mouse": (800, 400), "mvx": 0, "mvy": 0}
    for _ in range(120):
        wb.update(1 / 60, inp)
        if getattr(wb, "wave_index", 1) > 1:
            break
    assert wb.wave_index > 1, "extra wave did not spawn"
    assert any(n.name == "WAVE.02" for n in wb.graph.nodes)

    from tools.level_editor import LevelEditor
    ed = LevelEditor()
    ed.kind = "MINION"
    ed.count = 1
    ed.add_node((0.4, 0.4))
    new = ed.level["nodes"][-1]
    root = next(n for n in ed.level["nodes"] if n["kind"] == "ROOT")
    ed.edge_kind = "WEAK"
    ed.add_edge(root, new)
    assert not validate_level(ed.level), validate_level(ed.level)
    assert any(e[0] == root["id"] and e[1] == new["id"] and e[2] == "WEAK"
               for e in ed.level["edges"])
    check_v06_enemies()
    check_showcase_and_defaults()
    pygame.quit()
    print("CONTENT OK")


if __name__ == "__main__":
    main()
