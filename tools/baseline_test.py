# -*- coding: utf-8 -*-
"""v0.6 回归基线（#72 之后）：起始牌组、单场次数、工作内存、回血、波次、GC_CORE 二阶段。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.cards import Card
from memory_run.content import ROOMS, RUN_ROOMS, TUTORIAL_COUNT
from memory_run.content.card_defs import CARD_DEFS
from memory_run.core.cards import Deck, card_max_uses
from memory_run.battle.constants import DEFAULT_HP
from memory_run.runstate import RunState
from memory_run.ui.battle_factory import create_battle

# ---------------------------------------------------------------- 1. 起始牌组
d = Deck()
d.start()
assert [c.key for c in d.cards] == ["CUT", "CLIP", "SWEEP", "LINK"], \
    [c.key for c in d.cards]
assert all(c.anchor for c in d.cards), "4 张起始牌必须全部有锚点"
assert not d.vault, "起始牌不应掉进仓库"
print("[ok] start deck CUT/CLIP/SWEEP/LINK all anchored")

# ---------------------------------------------------------------- 2. 单场次数
assert (card_max_uses(Card("CUT")), card_max_uses(Card("CUT", up=True))) == (2, 3)
assert (card_max_uses(Card("CLIP")), card_max_uses(Card("CLIP", up=True))) == (2, 2)
assert card_max_uses(Card("SWEEP")) == 2, "扫地 2 次"
assert card_max_uses(Card("LOSSY")) == 1, "有损 1 次"
assert card_max_uses(Card("LINK")) == 2, "其他牌 2 次"
print("[ok] card uses 2/3, 2/2, 2, 1")

# ---------------------------------------------------------------- 3. 工作内存与数值
assert CARD_DEFS["CUT"]["work"] == 1, "CUT 工作内存 1"
assert CARD_DEFS["CLIP"]["work"] == 2, "CLIP 工作内存 2"
assert CARD_DEFS["SWEEP"]["work"] == 2, "SWEEP 工作内存 2"
assert DEFAULT_HP["WARD"] == 100, DEFAULT_HP["WARD"]
assert DEFAULT_HP["SENTINEL"] == 24, DEFAULT_HP["SENTINEL"]
print("[ok] work cost / WARD 100 / SENTINEL 24")

# ---------------------------------------------------------------- 4. 波次配置
by_code = {r["code"]: r for r in ROOMS}
for code in ("R01", "R02", "R03"):
    waves = by_code[code].get("extra_waves") or []
    assert len(waves) == 1, f"{code} 应有且只有 1 个第二波，实际 {len(waves)}"
b1_waves = by_code["B1"].get("extra_waves") or []
assert len(b1_waves) == 1, "B1 应有 1 个第二波"
assert any(n["kind"] == "GC_CORE" for n in b1_waves[0]["nodes"]), \
    "B1 第二波必须是 GC_CORE"
assert by_code["B1"]["boss"] and b1_waves[0].get("boss"), "B1 两波都是 Boss 房"
print("[ok] R01-R03 extra wave, B1 guard -> GC_CORE")

# ---------------------------------------------------------------- 5. 回血规则
codes = [x["code"] for x in RUN_ROOMS]

r = RunState(seed=1, girl_id="claude")
r.step = TUTORIAL_COUNT + codes.index("R01")
r.begin_room()
r.hp = r.max_hp - 40
r.advance()
assert r.hp == r.max_hp - 30, f"普通关应 +10 HP，实际 {r.hp}"

r2 = RunState(seed=1, girl_id="claude")
r2.step = TUTORIAL_COUNT + codes.index("B1")
r2.begin_room()
r2.hp = 10
r2.advance()
assert r2.hp == r2.max_hp, f"Boss 关应回满，实际 {r2.hp}"
print("[ok] normal +10 HP / boss full heal")

# ---------------------------------------------------------------- 6. GC_CORE 二阶段
pygame.init()
pygame.display.set_mode((1600, 900))
r3 = RunState(seed=5, girl_id="claude")
r3.step = TUTORIAL_COUNT + codes.index("B1")
r3.begin_room()
b = create_battle(r3)
b.state = "playing"
b.intro_t = 0
assert not b.by_id.get("core"), "B1 第一波不应有核心"
b.spawn_extra_wave()
core = b.by_id["core"]
pylons = [n for n in b.graph.nodes if n.kind == "PYLON" and n.alive]
assert len(pylons) == 2, f"一阶段应 2 塔，实际 {len(pylons)}"

hp0 = core.hp
b.apply_damage(core, 500, source="test")
assert core.hp == hp0, "有塔时核心必须无敌"

for p in pylons:
    b.apply_damage(p, 99999, source="test")
b.update_boss(core, 0.01)
assert not [n for n in b.graph.nodes if n.kind == "PYLON" and n.alive], "塔架应已拆完"

core.hp = core.max_hp * 0.4
b.update_boss(core, 0.01)
pylons2 = [n for n in b.graph.nodes if n.kind == "PYLON" and n.alive]
assert len(pylons2) == 3, f"二阶段应生成 3 塔，实际 {len(pylons2)}"
assert core.data.get("phase2") and core.data.get("invuln"), "二阶段核心应免疫"

for p in pylons2:
    b.apply_damage(p, 99999, source="test")
core.hp = core.max_hp * 0.2
b.update_boss(core, 0.01)
all_pylons = [n for n in b.graph.nodes if n.kind == "PYLON"]
assert len(all_pylons) == 5, f"半血只应生成一次 3 塔，累计 {len(all_pylons)}"
assert not [n for n in all_pylons if n.alive], "二阶段塔应已被拆完"
assert not core.data.get("invuln"), "无塔后核心应暴露"
print("[ok] GC_CORE 2 pylons -> 3 pylons, invuln while up, only once")

# ---------------------------------------------------------------- 7. 波间不重置
r4 = RunState(seed=5, girl_id="claude")
r4.begin_room()
b2 = create_battle(r4)
b2.state = "playing"
hand_before = list(b2.hand.slots)
b2.card_uses["probe"] = 1
b2.spawn_extra_wave()
assert b2.hand.slots == hand_before, "换波不应重置手牌"
assert b2.card_uses.get("probe") == 1, "换波不应清空单场次数"
assert b2.wave_index == 2, b2.wave_index
print("[ok] hand and card uses survive wave change")

print("BASELINE OK")
