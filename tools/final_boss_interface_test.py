# -*- coding: utf-8 -*-
"""最终BOSS P1 接口契约与数据模型测试（Issue #172）。"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.const import W, H
from memory_run.core.final_contract import (
    FINAL_BOSS_KIND, FINAL_MARK_KIND, FINAL_CURSOR_KIND,
    FINAL_MARK_SLOTS, FINAL_MARK_ROLES, FINAL_MARK_LAYOUT,
    FINAL_MARK_MAX_HP, FINAL_ECHO_CAPS,
    FINAL_PHASE_MARK, FINAL_PHASE_SWEEP, FINAL_PHASE_COMPACT,
    FINAL_P1_PROJECTION, FINAL_P1_CLEARED,
    FinalBossState, FinalDebt, FinalDebtRecord, FinalMarkState,
    default_final_mark_states, default_final_p1_config,
)
from memory_run.run.runstate import RunState
from memory_run.ui.battle_factory import create_battle


def test_constants():
    assert FINAL_BOSS_KIND == "RUNTIME_FINAL"
    assert FINAL_MARK_KIND == "FINAL_MARK"
    assert FINAL_CURSOR_KIND == "FINAL_CURSOR"
    assert FINAL_MARK_SLOTS == ("top", "bottom", "left", "right")
    assert len(FINAL_MARK_ROLES) == 4
    assert set(FINAL_MARK_ROLES) == set(FINAL_MARK_LAYOUT[slot]["role"]
                                           for slot in FINAL_MARK_SLOTS)
    assert FINAL_MARK_MAX_HP == {
        "REFILL": 400.0, "WRITE_PROTECT": 200.0,
        "SHORT_SPAWN": 200.0, "OVERCLOCK": 200.0,
    }
    assert FINAL_ECHO_CAPS == {"normal": 2, "elite": 1}
    assert (FINAL_PHASE_MARK, FINAL_PHASE_SWEEP, FINAL_PHASE_COMPACT) == (
        "mark", "sweep", "compact")


def test_default_layout():
    marks = default_final_mark_states()
    assert set(marks) == set(FINAL_MARK_SLOTS)
    for slot, mark in marks.items():
        assert isinstance(mark, FinalMarkState)
        assert mark.role == FINAL_MARK_LAYOUT[slot]["role"]
        assert mark.hp == mark.max_hp == FINAL_MARK_MAX_HP[mark.role]
        assert mark.linked is False and mark.protected is False
        assert mark.alive is True
    cfg = default_final_p1_config()
    assert cfg["boss"]["kind"] == FINAL_BOSS_KIND
    assert len(cfg["marks"]) == 4
    assert {m["slot"] for m in cfg["marks"]} == set(FINAL_MARK_SLOTS)
    assert cfg["cursor"]["kind"] == FINAL_CURSOR_KIND
    assert cfg["echo_caps"] == FINAL_ECHO_CAPS


def test_states():
    state = FinalBossState()
    assert state.active is False
    assert state.phase == FINAL_PHASE_MARK
    assert state.marks == {}
    assert state.echo_ids == []
    marks = default_final_mark_states()
    state.active = True
    state.p1_state = FINAL_P1_PROJECTION
    state.marks = marks
    state.echo_ids = ["echo1"]
    data = state.to_dict()
    assert data["marks"]["top"]["role"] == "REFILL"
    assert data["marks"]["top"]["max_hp"] == 400.0
    assert data["p1_state"] == "projection"
    state.p1_state = FINAL_P1_CLEARED
    assert state.to_dict()["p1_state"] == "cleared"


def test_final_debt():
    debt = FinalDebt()
    n1 = debt.record_unvisited("n1", "MINION", elite=False, battle_id="b1")
    n2 = debt.record_unvisited("n2", "MINION", elite=False, battle_id="b1")
    n3 = debt.record_unvisited("n3", "MINION", elite=False, battle_id="b2")
    e1 = debt.record_unvisited("e1", "WARD", elite=True, battle_id="b2")
    e2 = debt.record_damage_killed("e2", "SPLITTER", elite=True, battle_id="b3")
    d1 = debt.record_damage_killed("d1", "SHORT", elite=False, battle_id="b3")
    assert all(isinstance(r, FinalDebtRecord) for r in (n1, n2, n3, e1, e2, d1))
    assert n1.source == "unvisited" and n1.visited is False
    assert d1.source == "damage_killed" and d1.visited is True
    # 幂等：同一 node/source 不重复记录
    assert debt.record_damage_killed("d1", "SHORT") is d1
    assert len(debt.records) == 6

    # 精英优先，普通最多 2，精英最多 1
    candidates = debt.echo_candidates()
    assert len(candidates) == 3
    assert candidates[0].elite is True
    assert [c.node_id for c in candidates] == ["e1", "n1", "n2"]
    assert len([c for c in candidates if c.elite]) <= 1

    # 清除后不再进入候选
    assert debt.mark_cleared("n1") == 1
    assert debt.mark_cleared("n1") == 0
    assert "n1" not in [c.node_id for c in debt.echo_candidates()]
    assert debt.unresolved_count() == 5  # n2,n3,e1,e2,d1
    assert debt.snapshot()[0]["node_id"] == "n1"


def test_run_and_battle_mount():
    level = {
        "code": "final_interface_test", "title": "INTERFACE", "cn": "接口测试",
        "zone": 0, "danger": 1, "boss": False,
        "nodes": [{"id": "scope", "kind": "ROOT", "p": [0.5, 0.08],
                   "name": "SCOPE"}],
        "edges": [],
    }
    run = RunState(level=level, deck_keys=[])
    assert isinstance(run.final_debt, FinalDebt)
    battle = create_battle(run)
    assert isinstance(battle.final_state, FinalBossState)
    assert battle.final_state.active is False
    assert battle.final_state.phase == FINAL_PHASE_MARK


def main():
    test_constants()
    test_default_layout()
    test_states()
    test_final_debt()
    test_run_and_battle_mount()
    print("FINAL BOSS P1 INTERFACE OK")


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((W, H))
    main()
    pygame.quit()
