# -*- coding: utf-8 -*-
"""自定义关卡格式与初始牌组的最小回归。"""
import copy
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.content import ROOMS, RUN_ROOMS
from memory_run.content.level_schema import (
    KEEP_ENEMIES, load_levels, new_level, validate_level,
)
from memory_run.run.runstate import RunState
from memory_run.ui.battle_factory import create_battle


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
    pygame.quit()
    print("CONTENT OK")


if __name__ == "__main__":
    main()
