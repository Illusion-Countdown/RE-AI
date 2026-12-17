# -*- coding: utf-8 -*-
"""DeepSeek「深度思考」被动结算与战斗测试（#181）。"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.const import W, H
from memory_run import events
from memory_run.battle.constants import PLAY, ws
from memory_run.core.cards import Card
from memory_run.core.model import Node, STRONG
from memory_run.run.runstate import RunState
from memory_run.ui.battle_factory import create_battle
from memory_run.ui import deepseek_art


def make_battle(girl_id="deepseek"):
    level = {
        "code": "deepseek_unit", "title": "DEEPSEEK UNIT", "cn": "深测测试",
        "zone": 0, "danger": 1, "boss": False,
        "nodes": [{"id": "scope", "kind": "ROOT", "p": [0.5, 0.08],
                   "name": "SCOPE"}],
        "edges": [],
    }
    run = RunState(level=level, deck_keys=[], girl_id=girl_id)
    battle = create_battle(run)
    battle.state = "playing"
    battle.intro_t = 0.0
    return run, battle


def add_enemy(b, x=None, y=None, hp=100.0, kind="MINION"):
    x = b.player_node.x + ws(80) if x is None else x
    y = b.player_node.y if y is None else y
    n = Node(kind, x, y, "DS." + kind, hp=hp)
    n.hostile = True
    n.targetable = True
    b.graph.add_node(n)
    root = b.root
    if root is not None:
        b.graph.add_edge(root, n, STRONG, unique=False)
    return n


def test_timer_and_isolation():
    _, b = make_battle()
    ready_events = []
    b.bus.subscribe(events.BATTLE_DEEPSEEK_READY,
                    lambda p: ready_events.append(p))
    assert b.deepseek_ready is False
    b.update_status(4.9)
    assert b.deepseek_ready is False
    b.update_status(0.2)
    assert b.deepseek_ready is True
    assert len(ready_events) == 1
    assert b.deepseek_t == 0.0

    _, claude = make_battle("claude")
    claude.update_status(6.0)
    assert claude.deepseek_ready is False
    assert claude.deepseek_t == 5.0


def test_kill_shortens_and_dedup():
    _, b = make_battle()
    b.deepseek_t = 5.0
    n1 = add_enemy(b, hp=10.0)
    b.apply_damage(n1, 999.0, source="test")
    assert b.deepseek_t == 4.0, b.deepseek_t
    # 同一敌人只计一次
    b.deepseek_note_kill(n1)
    assert b.deepseek_t == 4.0
    n2 = add_enemy(b, hp=10.0)
    b.apply_damage(n2, 999.0, source="test")
    assert b.deepseek_t == 3.0
    # 准备中击杀 → 立即准备好
    b.deepseek_t = 1.0
    n3 = add_enemy(b, hp=10.0)
    ready_events = []
    b.bus.subscribe(events.BATTLE_DEEPSEEK_READY,
                    lambda p: ready_events.append(p))
    b.apply_damage(n3, 999.0, source="test")
    assert b.deepseek_ready is True
    assert len(ready_events) == 1
    # 准备好后击杀不累计下一次
    b.deepseek_t = 0.0
    n4 = add_enemy(b, hp=10.0)
    b.apply_damage(n4, 999.0, source="test")
    assert b.deepseek_t == 0.0 and b.deepseek_ready is True


def test_chain_gc_counts():
    _, b = make_battle()
    b.deepseek_t = 5.0
    a = add_enemy(b, hp=100.0)
    child = Node("MINION", a.x + ws(40), a.y, "GC.CHILD", hp=30.0)
    child.hostile = True
    child.targetable = True
    child.collectible = True
    b.graph.add_node(child)
    b.graph.add_edge(a, child, STRONG, unique=False)
    b.apply_damage(a, 999.0, source="test")
    assert not a.alive and not child.alive, (a.alive, child.alive)
    # 击杀 A + 引用回收 child，各缩短 1 秒
    assert b.deepseek_t == 3.0, b.deepseek_t


def test_reduced_damage_followup():
    _, b = make_battle()
    b.deepseek_ready = True
    b.deepseek_t = 0.0
    n = add_enemy(b, hp=200.0)
    n.data["weak_mark"] = True
    b.mouse = (n.x, n.y)
    b.write_cd = 0.0
    before = n.hp
    dmg = 16.0 * b.damage_mult() * 1.35
    b.write_attack()
    assert abs((before - n.hp) - (dmg + 24.0 * 1.35)) < 0.02, n.hp
    assert b.deepseek_ready is False


def test_write_followup():
    _, b = make_battle()
    ready_events, strike_events = [], []
    b.bus.subscribe(events.BATTLE_DEEPSEEK_STRIKE,
                    lambda p: strike_events.append(p))
    b.deepseek_ready = True
    b.deepseek_t = 0.0
    b.time = 12.0
    n = add_enemy(b, hp=200.0)
    b.mouse = (n.x, n.y)
    b.write_cd = 0.0
    before = n.hp
    expected = 16.0 * b.damage_mult() + 24.0
    b.write_attack()
    assert abs((before - n.hp) - expected) < 0.01, (before, n.hp, expected)
    assert b.deepseek_ready is False
    assert b.deepseek_t == 5.0
    assert isinstance(b.deepseek_last_strike, float)
    assert b.deepseek_last_strike == b.time
    assert b.deepseek_last_strike_info["target"] is n
    assert deepseek_art.whale_state(b) == deepseek_art.WHALE_CHASE
    assert strike_events and strike_events[0]["damage"] == 24.0
    assert strike_events[0]["target"] is n
    assert strike_events[0]["t"] == b.time

    # 原伤害致死：不补刀，保留追击
    b.deepseek_ready = True
    b.deepseek_t = 0.0
    low = add_enemy(b, x=b.player_node.x + ws(50), y=b.player_node.y, hp=5.0)
    b.mouse = (low.x, low.y)
    b.write_cd = 0.0
    last = b.deepseek_last_strike
    last_info = b.deepseek_last_strike_info
    b.write_attack()
    assert not low.alive
    assert b.deepseek_ready is True
    assert b.deepseek_last_strike is last
    assert b.deepseek_last_strike_info is last_info


def test_area_first_survivor():
    _, b = make_battle()
    b.deepseek_ready = True
    b.deepseek_t = 0.0
    target = (b.player_node.x + ws(200), b.player_node.y + ws(100))
    low = add_enemy(b, x=target[0], y=target[1], hp=10.0)
    high = add_enemy(b, x=target[0], y=target[1], hp=200.0)
    card = Card("LOSSY")
    idx = b.hand.add(card)
    assert idx is not None
    assert b.use_card(card, ("slot", idx), target=target)
    assert not low.alive
    # 第一只被原伤害消灭，追击只给第二只：200 - 80 - 24 = 96
    assert abs(high.hp - 96.0) < 0.01, high.hp
    assert b.deepseek_ready is False
    assert b.deepseek_last_strike_info["target"] is high


def test_immune_and_no_effective_damage():
    _, b = make_battle()
    b.deepseek_ready = True
    b.deepseek_t = 0.0
    boss = Node("GC_CORE", b.player_node.x + ws(200),
                b.player_node.y, "BOSS", hp=500)
    boss.data["boss"] = "gc"
    boss.hostile = True
    boss.immortal = True
    b.graph.add_node(boss)
    pylon = Node("PYLON", b.player_node.x + ws(260),
                 b.player_node.y, "PYLON", hp=100)
    pylon.hostile = True
    b.graph.add_node(pylon)
    b.root and b.graph.add_edge(b.root, boss, STRONG, unique=False)
    b.root and b.graph.add_edge(b.root, pylon, STRONG, unique=False)
    b.deepseek_begin_action()
    b.apply_damage(boss, 16.0, source="write")
    b.deepseek_end_action()
    assert b.deepseek_ready is True
    assert b.deepseek_last_strike is None
    assert b.deepseek_last_strike_info is None


def test_deferred_damage_cards():
    # CORRODE：施放时已就绪，第一次有效跳只触发一次追击
    _, b = make_battle()
    b.deepseek_ready = True
    b.deepseek_t = 0.0
    b.time = 12.0
    target = (b.player_node.x + ws(200), b.player_node.y + ws(100))
    low = add_enemy(b, x=target[0], y=target[1], hp=10.0)
    high = add_enemy(b, x=target[0], y=target[1], hp=200.0)
    card = Card("CORRODE")
    idx = b.hand.add(card)
    assert idx is not None
    assert b.use_card(card, ("slot", idx), target=target)
    assert b.deepseek_ready is True
    for _ in range(8):
        b.update_zones(0.5)
    assert not low.alive
    assert abs(high.hp - 96.0) < 0.01, high.hp
    assert b.deepseek_ready is False
    assert b.deepseek_last_strike_info["target"] is high

    # OVERDUE：爆炸时触发一次
    _, b2 = make_battle()
    b2.deepseek_ready = True
    b2.deepseek_t = 0.0
    b2.time = 12.0
    target2 = (b2.player_node.x + ws(200), b2.player_node.y + ws(100))
    low2 = add_enemy(b2, x=target2[0], y=target2[1], hp=10.0)
    high2 = add_enemy(b2, x=target2[0], y=target2[1], hp=200.0)
    card2 = Card("OVERDUE")
    idx2 = b2.hand.add(card2)
    assert idx2 is not None
    assert b2.use_card(card2, ("slot", idx2), target=high2)
    b2.update_delayed(5.1)
    assert not low2.alive
    assert abs(high2.hp - 56.0) < 0.01, high2.hp
    assert b2.deepseek_ready is False
    assert b2.deepseek_last_strike_info["target"] is high2


def main():
    test_timer_and_isolation()
    test_kill_shortens_and_dedup()
    test_chain_gc_counts()
    test_reduced_damage_followup()
    test_write_followup()
    test_area_first_survivor()
    test_immune_and_no_effective_damage()
    test_deferred_damage_cards()
    print("DEEPSEEK PASSIVE OK")


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((W, H))
    main()
    pygame.quit()
