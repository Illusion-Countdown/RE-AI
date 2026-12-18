# -*- coding: utf-8 -*-
"""运行时层区 BOSS：引用风暴 · 溢出者（REFSTORM）基础回归。"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.const import W, H
from memory_run.run.runstate import RunState
from memory_run.ui.battle_factory import create_battle


def make_battle():
    level = {
        "code": "refstorm_unit", "title": "REFSTORM", "cn": "引用风暴测试",
        "zone": 0, "danger": 1, "boss": True,
        "nodes": [
            {"id": "scope", "kind": "ROOT", "p": [0.5, 0.08], "name": "SCOPE"},
            {"id": "refstorm", "kind": "REFSTORM", "p": [0.5, 0.52],
             "name": "REFSTORM.01"},
        ],
        "edges": [("scope", "refstorm", "STRONG")],
    }
    run = RunState(level=level, deck_keys=[])
    b = create_battle(run)
    b.state = "playing"
    b.intro_t = 0.0
    return b, next(n for n in b.graph.nodes if n.kind == "REFSTORM")


def test_refstorm_layers_and_exposure():
    b, boss = make_battle()
    assert boss.immortal and not boss.collectible
    assert boss.data.get("boss") == "refstorm"
    assert b.refstorm_layers(boss) == 3
    anchors = b.refstorm_anchors(boss)
    assert len(anchors) == 2
    assert all(not a.hostile and not a.targetable and a.immortal
               for a in anchors)
    hp = boss.hp
    b.apply_damage(boss, 10, source="test")
    assert abs((hp - boss.hp) - 6.4) < 1e-6, boss.hp

    anchor_edges = [e for e in b.graph.incoming(boss, "STRONG")
                    if e.src.data.get("ref_anchor")]
    assert len(anchor_edges) == 2
    assert b.cut_edge(anchor_edges[0])
    assert b.refstorm_layers(boss) == 2
    assert len(b.refstorm_anchors(boss)) == 1
    assert b.cut_edge(anchor_edges[1])
    root_edge = next(e for e in b.graph.incoming(boss, "STRONG")
                     if e.src is b.root)
    assert b.cut_edge(root_edge)
    assert b.refstorm_layers(boss) == 0
    assert boss.data.get("ref_exposed_t", 0.0) == 4.0
    hp = boss.hp
    b.apply_damage(boss, 10, source="test")
    assert abs((hp - boss.hp) - 15.0) < 1e-6, boss.hp

    b.update_refstorm(boss, 4.1)
    assert b.refstorm_layers(boss) == 2
    assert boss.data.get("ref_exposed_t", 0.0) == 0.0


def test_refstorm_overflow_phase2_and_kill_cleanup():
    b, boss = make_battle()
    b.refstorm_spawn_anchor(boss)
    assert b.refstorm_layers(boss) == 4
    boss.data["ref_overflow_t"] = 0.01
    before = len(b.projectiles)
    b.update_refstorm(boss, 0.1)
    assert len(b.projectiles) - before == 11, "full layers fire 12-way storm"
    boss.hp = boss.max_hp * 0.49
    b.update_refstorm(boss, 0.01)
    assert boss.data.get("ref_phase2") is True
    b.kill_node(boss, source="test")
    assert not any(a.alive for a in b.refstorm_anchors(boss))


def main():
    test_refstorm_layers_and_exposure()
    test_refstorm_overflow_phase2_and_kill_cleanup()
    print("REFSTORM OK")


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((W, H))
    main()
    pygame.quit()
