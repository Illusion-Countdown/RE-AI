# -*- coding: utf-8 -*-
"""无头验证：三张手牌、单次回收、CUT 代价、LINK 分摊、WEAK 增伤。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.app import App
from memory_run.cards import CARD_DEFS
from memory_run.content import ROOMS, BOSS_RULES
from memory_run.core.cards import Deck
from memory_run.core.model import PARRY
from memory_run.battle.constants import DEFAULT_HP, WRITE_RANGE
from memory_run.ui.battle_factory import create_battle

# content consistency
zones = {
    "T1": 0, "T2": 0, "T3": 0, "T4": 0,
    "R01": 1, "R02": 1, "R03": 1, "B1": 1,
    "R04": 2, "R05": 2, "R06": 2, "B2": 2,
    "R07": 3, "R08": 3, "R09": 3, "B3": 3,
    "R10": 4, "R11": 4, "B4": 4,
    "R12": 5, "R13": 5, "B5": 5,
}
assert {r["code"]: r["zone"] for r in ROOMS} == zones
assert not any(r["id"] == "discount" for r in BOSS_RULES)
assert "ZOMBIE" not in DEFAULT_HP
assert not hasattr(Deck(), "register")
print("content consistency ok")

pygame.init()
app = App(fullscreen=False, headless=True)
app.new_run(False)
app.start_battle()
b = app.battle
b.state = "playing"
b.intro_t = 0

# 3-card hand, no overflow; C/Space rotate selection
assert len(b.hand.slots) == 3
assert b.hand.total() == 3
assert not hasattr(b.hand, "overflow")
assert b.selected == 1
assert b.aim and b.aim["card"] is b.hand.slots[1]
first = b.selected
b.cycle_card(1)
assert b.selected == (first + 1) % 3
assert b.aim["card"] is b.hand.slots[b.selected]
b.cycle_card(-1)
assert b.selected == first
print("hand rotation ok")

# 基础回收规则用非 DeepSeek 角色验证（DeepSeek 有额外回收）
b.run.girl_id = "claude"

# first use returns to pile; second use retires for this room
card = b.hand.slots[0]
b.hand.take_slot(0)
b.recycle_after_use(card)
assert card in b.pile, "first use should return card to pile"
b.pile.remove(card)
b.hand.slots[0] = card
b.hand.take_slot(0)
b.recycle_after_use(card)
assert card not in b.pile, "second use must not return card"
assert card in b.used, "second use should retire card"
assert b.card_uses[card.uid] == 2
print("single recycle ok")

# next room recalculates use counts and starts with 3 cards
b.shuffle_room()
assert b.hand.total() == 3
assert b.card_uses == {}
assert b.used == []
print("room reset ok")

# cut cost
cut = next(c for c in b.deck.cards if c.key == "CUT")
assert b.card_work(cut) == 1, b.card_work(cut)
print("cut cost ok")

# weak +35%
n = next(x for x in b.graph.hostiles() if x.alive)
b.do_weak(b.player_node, n)
b.update_status(0.01)
hp = n.hp
b.apply_damage(n, 10)
assert abs((hp - n.hp) - 13.5) < 0.2, hp - n.hp
print("weak amp ok", round(hp - n.hp, 2))

# link: player takes 85%, held edge not counted as refcount
b2 = app.battle
n2 = next(x for x in b2.graph.hostiles() if x.alive)
base_rc = b2.graph.refcount(n2)
b2.do_link(b2.player_node, n2)
assert b2.graph.refcount(n2) == base_rc, "player hold leaked into refcount"
hp0 = b2.hp
b2.damage_player(10)
assert abs((hp0 - b2.hp) - 8.5) < 0.2, hp0 - b2.hp
print("link share ok", round(hp0 - b2.hp, 2))

# ECC can repair a dead cell even if the card itself sits in the grid
b2.state = "playing"
b2.deck.grid.dead.add((0, 0))
from memory_run.cards import Card
ecc = Card("ECC")
b2.hand.slots[0] = ecc
before_dead = len(b2.deck.grid.dead)
assert b2.use_card(ecc, ("slot", 0)), b2.toast_msg
assert len(b2.deck.grid.dead) == before_dead - 1
print("ecc repair ok")

# using a card immediately draws one replacement while the pile has cards
b2.shuffle_room()
b2.hand.slots[0] = Card("COMPRESS")
before_pile = len(b2.pile)
assert b2.use_card(b2.hand.slots[0], ("slot", 0)), b2.toast_msg
assert b2.hand.total() == 3, "use should refill the hand"
assert len(b2.pile) == before_pile - 1, "use should draw exactly one card"
print("use draw ok")

# empty pile: no replacement draw
b2.shuffle_room()
b2.pile = []
empty = Card("COMPRESS")
b2.hand.slots[0] = empty
assert b2.use_card(empty, ("slot", 0)), b2.toast_msg
assert b2.hand.total() == 2, "empty pile must not draw"
assert empty in b2.used
print("empty pile no draw ok")

# the middle card is already aimed: click a target without selecting the card first
b2.hand.slots[1] = Card("TRUNC")
b2.selected = 1
b2.aim_selected()
b2.work_used = 0.0
target = next(n for n in b2.graph.hostiles()
              if n.alive and not n.data.get("boss"))
b2.on_mouse_down((target.x, target.y), 1)
assert target.data.get("cast_stripped") or target.stun > 0
print("default aim click ok")

# self-target card: left click anywhere releases it
b2.state = "playing"
b2.work_used = 0.0
b2.hand.slots[1] = Card("COMPRESS")
b2.selected = 1
b2.aim_selected()
assert b2.on_mouse_down((10, 10), 1), b2.toast_msg
assert b2.compress_t > 0
print("self card click anywhere ok")

# Shift now cycles to the previous card
b2.hand.slots = [Card("CUT"), Card("LINK"), Card("WEAK")]
b2.selected = 1
b2.aim_selected()
b2.on_key(pygame.K_LSHIFT)
assert b2.selected == 0
print("shift previous card ok")

# non-connection card can be released without a target
b2.state = "playing"
b2.work_used = 0.0
cut_empty = Card("CUT")
b2.hand.slots[1] = cut_empty
b2.selected = 1
b2.aim_selected()
before_cards = b2.stats["cards"]
b2.on_mouse_down((10, 10), 1)
b2.on_mouse_up((10, 10), 1)
assert b2.stats["cards"] == before_cards + 1
print("no-target release ok")

# connection card still needs a real object
b2.state = "playing"
b2.work_used = 0.0
link = Card("LINK")
b2.hand.slots[1] = link
b2.selected = 1
b2.aim_selected()
b2.on_mouse_down((10, 10), 1)
assert b2.hand.slots[1] is link
print("connection target required ok")

# WRITE has a shorter range: WRITE_RANGE + 40 misses, - 40 hits
b2.state = "playing"
shoot = next(n for n in b2.graph.hostiles()
             if n.alive and not n.data.get("boss"))
others = [n for n in b2.graph.hostiles() if n.alive and n is not shoot]
saved = [(n, n.x, n.y) for n in others]
for n in others:
    n.x, n.y = 5000, 5000
px, py = b2.player_node.x, b2.player_node.y
shoot.x, shoot.y = px + WRITE_RANGE + 40, py
b2.write_cd = 0
b2.mouse = (shoot.x, shoot.y)
hp = shoot.hp
b2.write_attack()
assert shoot.hp == hp, "WRITE should miss outside its range"
shoot.x = px + WRITE_RANGE - 40
b2.write_cd = 0
b2.mouse = (shoot.x, shoot.y)
b2.write_attack()
assert shoot.hp < hp, "WRITE should hit inside its range"
for n, x, y in saved:
    n.x, n.y = x, y
print("write range ok")

# CUT-triggered GC: depth-based shockwave damages player and corrupts grid
from memory_run.runstate import RunState
r3 = RunState(tutorial=False, seed=7, girl_id="deepseek")
r3.begin_room()
b3 = create_battle(r3)
b3.state = "playing"
hub = b3.by_id["hub"]
leaf = b3.by_id["m1"]
hub_count, hub_depth = b3.graph.subtree_stats(hub)
leaf_count, leaf_depth = b3.graph.subtree_stats(leaf)
assert (hub_count, hub_depth) == (3, 1)
assert (leaf_count, leaf_depth) == (0, 0)
before_clear = b3.shock_radius(hub, hub_count, hub_depth)
b3.graph.remove_node(leaf)
after_count, after_depth = b3.graph.subtree_stats(hub)
after_clear = b3.shock_radius(hub, after_count, after_depth)
assert after_clear < before_clear, "clearing children should shrink shockwave"
b3.player_node.x, b3.player_node.y = hub.x, hub.y
b3.hp = b3.max_hp = 100
hp0 = b3.hp
dead0 = len(b3.deck.grid.dead)
edge = next(e for e in b3.graph.edges
            if e.src is b3.root and e.dst is hub)
b3.cut_edge(edge)
assert b3.hp < hp0, "shockwave should damage nearby player"
assert len(b3.deck.grid.dead) > dead0, "shockwave hit should corrupt grid"
print("gc shockwave ok")

# melee attack edge: CUT parries and staggers; ignoring it damages the player
r4 = RunState(tutorial=False, seed=3, girl_id="deepseek")
r4.step = 6  # R03, contains a LUNGER
r4.begin_room()
b4 = create_battle(r4)
b4.state = "playing"
lunger = b4.by_id["l1"]
edge = b4.graph.add_edge(lunger, b4.player_node, PARRY, unique=False)
lunger.data.update({"attack_edge": edge, "attack_t": 0.4, "melee_dmg": 10})
hp0 = b4.hp
assert b4.cut_edge(edge), "CUT should parry a melee edge"
assert b4.hp == hp0, "parry must prevent damage"
assert lunger.stun > 0, "parry should stagger"
assert not edge.alive
lunger.stun = 0.0
edge2 = b4.graph.add_edge(lunger, b4.player_node, PARRY, unique=False)
lunger.data.update({"attack_edge": edge2, "attack_t": 0.01, "melee_dmg": 10})
b4.update_melee(lunger, 0.02)
assert b4.hp < hp0, "unparried melee edge should damage player"
print("melee parry ok")

print("MECHANICS OK")
pygame.quit()

# ---------------------------------------------------------------- 单场使用次数（DeepSeek 无额外回收）
from memory_run.core.cards import card_max_uses as _max_uses

# v0.6：#72 取消了 DeepSeek 的额外回收，所有角色统一按 CARD_USES 结算。
assert not hasattr(b, "reuse_extra"), "DeepSeek 额外回收机制应已移除"
assert (_max_uses(Card("CUT")), _max_uses(Card("CUT", up=True))) == (2, 3), "CUT 2 / CUT++ 3"
assert (_max_uses(Card("CLIP")), _max_uses(Card("CLIP", up=True))) == (2, 2), "CLIP 2 / CLIP++ 2"
assert _max_uses(Card("SWEEP")) == 2, "SWEEP 2"
assert _max_uses(Card("LOSSY")) == 1, "有损（LOSSY）1 次"

# DeepSeek 与其它角色一致：同一张牌第二次之后退役
for _gid in ("deepseek", "claude"):
    b.run.girl_id = _gid
    b.build_room()
    b.card_uses.clear()
    _cut = next(c for c in b.deck.cards if c.key == "CUT")
    assert b.recycle_after_use(_cut) == "returned", f"{_gid} 第一次应回收"
    assert b.recycle_after_use(_cut) == "retired", f"{_gid} 第二次应退役"
print("[ok] card uses / no DeepSeek reuse")

# ---------------------------------------------------------------- Claude 裂纹
from memory_run.core.cards import Card as _C

b.run.girl_id = "claude"
b.build_room()
assert b.fracture_used == 0
_t = [n for n in b.graph.nodes if n.hostile and n.alive][0]
_t.data["barrier"] = True
_t.data.pop("fracture", None)
for _ in range(2):
    b.fracture_hit(_t)
assert _t.data["fracture"] == 2 and b.fracture_used == 0, "两层不崩解"
b.fracture_hit(_t)
assert _t.data["fracture"] == 3, "第三层满"
assert b.fracture_used == 1, "崩解计数"
assert _t.data["barrier"] is False, "崩解应拆屏障"
assert _t.data["vuln_t"] > 0, "崩解应给易伤"

# 易伤与裂纹增伤
_hp0 = _t.hp
b.apply_damage(_t, 100.0)
_got = _hp0 - _t.hp
assert 140 < _got < 180, f"三层裂纹+易伤伤害异常: {_got}"

# 每房上限 2 次
_t2 = [n for n in b.graph.nodes if n.hostile and n.alive and n is not _t][0]
for _ in range(3):
    b.fracture_hit(_t2)
assert b.fracture_used == 2, "每房最多 2 次"
_t3 = [n for n in b.graph.nodes if n.hostile and n.alive and n not in (_t, _t2)][0]
for _ in range(3):
    b.fracture_hit(_t3)
assert b.fracture_used == 2, "超过上限不再崩解"

# 其他角色没有裂纹
b.run.girl_id = "deepseek"
_t4 = [n for n in b.graph.nodes if n.hostile and n.alive][0]
_before = _t4.data.get("fracture", 0)
b.fracture_hit(_t4)
assert _t4.data.get("fracture", 0) == _before, "其他角色不应叠裂纹"
print("[ok] Claude fracture")
