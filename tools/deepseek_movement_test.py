# -*- coding: utf-8 -*-
"""DeepSeek 跟班战斗层移动逻辑测试：跟随距离、游动、加速追赶与状态隔离。"""
import math
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.const import W, H
from memory_run.battle.constants import (
    PLAY, DEEPSEEK_WHALE_FOLLOW_DIST, DEEPSEEK_WHALE_WANDER_RADIUS,
    DEEPSEEK_WHALE_MAX_SPEED, wf,
)
from memory_run.run.runstate import RunState
from memory_run.ui.battle_factory import create_battle

DT = 1.0 / 60.0


def make_battle(girl_id="deepseek"):
    level = {
        "code": "whale_move_unit", "title": "WHALE MOVE", "cn": "跟班移动测试",
        "zone": 0, "danger": 1, "boss": False,
        "nodes": [{"id": "scope", "kind": "ROOT", "p": [0.5, 0.08],
                   "name": "SCOPE"}],
        "edges": [],
    }
    run = RunState(level=level, deck_keys=[], girl_id=girl_id)
    battle = create_battle(run)
    battle.state = "playing"
    battle.intro_t = 0.0
    return battle


def test_init_and_idle_wander():
    b = make_battle()
    assert b.deepseek_whale_x is not None
    assert b.deepseek_whale_y is not None
    px = b.player_node.x
    base_x = px + b.deepseek_whale_side * DEEPSEEK_WHALE_FOLLOW_DIST
    assert abs(b.deepseek_whale_x - base_x) < 2.0
    start_x, start_y = b.deepseek_whale_x, b.deepseek_whale_y
    max_step = 0.0
    for _ in range(180):
        b.player_node.x = px
        before = (b.deepseek_whale_x, b.deepseek_whale_y)
        b.update_deepseek_whale(DT)
        max_step = max(max_step, math.hypot(
            b.deepseek_whale_x - before[0], b.deepseek_whale_y - before[1]))
    assert math.hypot(b.deepseek_whale_x - start_x,
                      b.deepseek_whale_y - start_y) > 1.0, "idle whale did not drift"
    assert max_step <= DEEPSEEK_WHALE_MAX_SPEED * DT + 1e-6
    # 始终在跟随点附近的小范围游动
    assert abs(b.deepseek_whale_x - base_x) <= DEEPSEEK_WHALE_WANDER_RADIUS * 2.5
    assert abs(b.deepseek_whale_y - b.player_node.y) < 90.0


def test_move_and_catch_up():
    b = make_battle()
    px = PLAY.centerx - wf(220.0)
    py = PLAY.centery
    b.player_node.x = px
    b.player_node.y = py
    b.deepseek_whale_x = px + DEEPSEEK_WHALE_FOLLOW_DIST
    b.deepseek_whale_y = py - wf(6.0)
    b.deepseek_whale_vx = 0.0
    b.deepseek_whale_vy = 0.0
    speed = b.speed
    max_step = 0.0
    for _ in range(90):
        b.player_node.x += speed * DT
        before = (b.deepseek_whale_x, b.deepseek_whale_y)
        b.update_deepseek_whale(DT)
        max_step = max(max_step, math.hypot(
            b.deepseek_whale_x - before[0], b.deepseek_whale_y - before[1]))
    assert max_step <= DEEPSEEK_WHALE_MAX_SPEED * DT + 1e-6, max_step
    # 跟班有速度，不是瞬移到玩家旁边
    assert abs(b.deepseek_whale_vx) > 1.0
    target_x = b.player_node.x + b.deepseek_whale_side * DEEPSEEK_WHALE_FOLLOW_DIST
    assert abs(target_x - b.deepseek_whale_x) > 1.0
    # 玩家停下后加速追上
    for _ in range(240):
        b.update_deepseek_whale(DT)
    assert abs(target_x - b.deepseek_whale_x) <= DEEPSEEK_WHALE_WANDER_RADIUS * 2.0


def test_edge_side_switch():
    b = make_battle()
    b.player_node.x = PLAY.right - wf(50.0)
    b.update_deepseek_whale(DT)
    assert b.deepseek_whale_side == -1
    assert b.deepseek_whale_x < b.player_node.x
    b.player_node.x = PLAY.x + wf(50.0)
    b.update_deepseek_whale(DT)
    assert b.deepseek_whale_side == 1
    assert b.deepseek_whale_x > b.player_node.x


def test_chase_detection_and_other_character():
    b = make_battle()
    b.time = 10.0
    b.deepseek_last_strike = {"t": 10.0}
    assert b.deepseek_whale_is_chasing() is True
    b.deepseek_last_strike = 9.0
    assert b.deepseek_whale_is_chasing() is False
    b.deepseek_last_strike = 10.0
    assert b.deepseek_whale_is_chasing() is True
    other = make_battle("claude")
    assert other.deepseek_whale_x is None
    other.update_deepseek_whale(DT)
    assert other.deepseek_whale_x is None


def main():
    test_init_and_idle_wander()
    test_move_and_catch_up()
    test_edge_side_switch()
    test_chase_detection_and_other_character()
    print("DEEPSEEK MOVEMENT OK")


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((W, H))
    main()
    pygame.quit()
