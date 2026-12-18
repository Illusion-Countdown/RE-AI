# -*- coding: utf-8 -*-
"""第一批运行时层敌人修复的 A 逻辑测试。"""
import math
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.const import W, H, PLAY
from memory_run.battle.constants import (
    BRUTE_CHARGE_DURATION, BRUTE_CHARGE_SPEED, SHORT_MOVE_SPEED, wf, ws,
)
from memory_run.run.runstate import RunState
from memory_run.ui.battle_factory import create_battle


def make_battle(enemies, edges, code="enemy_batch01"):
    nodes = [{"id": "scope", "kind": "ROOT", "p": [0.5, 0.08],
              "name": "SCOPE"}]
    nodes.extend(enemies)
    level = {"code": code, "title": code, "cn": code, "zone": 0,
             "danger": 1, "boss": False, "nodes": nodes, "edges": edges}
    run = RunState(level=level, deck_keys=[])
    battle = create_battle(run)
    battle.state = "playing"
    battle.intro_t = 0.0
    return battle


def find(b, kind):
    return next(n for n in b.graph.nodes if n.alive and n.kind == kind)


def test_short_no_refs_and_speed():
    b = make_battle(
        [{"id": "short", "kind": "SHORT", "p": [0.5, 0.2],
          "name": "SHORT.01"}],
        [("scope", "short", "STRONG")],
    )
    n = find(b, "SHORT")
    assert not b.graph.incoming(n, "STRONG"), "SHORT must have no refs"
    assert n.immortal and not n.collectible
    x0, y0 = n.x, n.y
    b.update_short(n, 0.1)
    moved = math.hypot(n.x - x0, n.y - y0)
    assert abs(moved - wf(SHORT_MOVE_SPEED) * 0.1) < 0.1, moved


def test_gate_locks_follow_player_connections():
    b = make_battle(
        [{"id": "gate", "kind": "GATE", "p": [0.5, 0.5],
          "name": "GATE.01"}],
        [("scope", "gate", "STRONG")],
    )
    g = find(b, "GATE")
    assert len(b.graph.incoming(g, "STRONG")) == 1, \
        "A must not synthesize the second/GATE lock edge"
    assert b.gate_lock_count(g) == 1
    hp = g.hp
    b.apply_damage(g, 10, source="test")
    assert abs((hp - g.hp) - 7.0) < 0.01

    manual = make_battle(
        [{"id": "gate", "kind": "GATE", "p": [0.5, 0.5],
          "name": "GATE.01", "gate_locks": []}],
        [("scope", "gate", "STRONG"), ("scope", "gate", "STRONG")],
    )
    g2 = find(manual, "GATE")
    assert manual.gate_lock_count(g2) == 0
    hp = g2.hp
    manual.apply_damage(g2, 10, source="test")
    assert abs((hp - g2.hp) - 10.0) < 0.01


def test_run_brute_random_timing_and_dash_length():
    b = make_battle(
        [{"id": "r1", "kind": "RUNNER", "p": [0.35, 0.6], "name": "R1"},
         {"id": "r2", "kind": "RUNNER", "p": [0.65, 0.6], "name": "R2"},
         {"id": "b1", "kind": "BRUTE", "p": [0.35, 0.4], "name": "B1"},
         {"id": "b2", "kind": "BRUTE", "p": [0.65, 0.4], "name": "B2"}],
        [("scope", "r1", "STRONG"), ("scope", "r2", "STRONG"),
         ("scope", "b1", "STRONG"), ("scope", "b2", "STRONG")],
    )
    r1, r2 = find(b, "RUNNER"), [n for n in b.graph.nodes
                                  if n.alive and n.kind == "RUNNER"][1]
    b1, b2 = find(b, "BRUTE"), [n for n in b.graph.nodes
                                if n.alive and n.kind == "BRUTE"][1]
    assert len({r1.data["dash_windup_time"], r2.data["dash_windup_time"]}) == 2
    assert len({r1.data["dash_cd_time"], r2.data["dash_cd_time"]}) == 2
    assert len({b1.data["charge_windup_time"], b2.data["charge_windup_time"]}) == 2
    assert len({b1.data["charge_cd_time"], b2.data["charge_cd_time"]}) == 2

    b1.data["charge_windup"] = 0.01
    b1.data["charge_aim_x"] = b.player_node.x
    b1.data["charge_aim_y"] = b.player_node.y
    b.update_brute(b1, 0.02)
    assert abs(b1.data["charge_t"] - BRUTE_CHARGE_DURATION) < 1e-6
    assert abs(math.hypot(b1.data["charge_vx"], b1.data["charge_vy"])
               - wf(BRUTE_CHARGE_SPEED)) < 0.01
    assert BRUTE_CHARGE_SPEED * BRUTE_CHARGE_DURATION > 300.0 * 0.55


def test_same_kind_separation():
    b = make_battle(
        [{"id": "r1", "kind": "RUNNER", "p": [0.5, 0.5], "name": "R1"},
         {"id": "r2", "kind": "RUNNER", "p": [0.5, 0.5], "name": "R2"}],
        [("scope", "r1", "STRONG"), ("scope", "r2", "STRONG")],
    )
    n, other = [x for x in b.graph.nodes if x.alive and x.kind == "RUNNER"]
    n.x = other.x = PLAY.centerx
    n.y = other.y = PLAY.centery
    b._separate_same_kind(n)
    b._separate_same_kind(other)
    assert math.hypot(n.x - other.x, n.y - other.y) > (n.r + other.r) * 0.9


def main():
    test_short_no_refs_and_speed()
    test_gate_locks_follow_player_connections()
    test_run_brute_random_timing_and_dash_length()
    test_same_kind_separation()
    print("ENEMY BATCH01 OK")


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((W, H))
    main()
    pygame.quit()
