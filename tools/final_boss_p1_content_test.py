# -*- coding: utf-8 -*-
"""P1 Mark 内容配置回归：固定布局、休眠标记、游标与回声配置。"""
import copy
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from memory_run.content.final_boss import (
    FINAL_BOSS_POSITION, FINAL_CURSOR_POSITION, FINAL_MARK_POSITIONS,
    load_p1_mark_encounter, validate_p1_mark,
)
from memory_run.core.final_contract import (
    FINAL_BOSS_KIND, FINAL_CURSOR_KIND, FINAL_ECHO_CAPS, FINAL_MARK_KIND,
    FINAL_MARK_LAYOUT, default_final_p1_config,
)


def main():
    data = load_p1_mark_encounter()
    assert not validate_p1_mark(data), validate_p1_mark(data)
    assert data["value_status"] == "placeholder"

    # C 侧内容与 #172 已合入的接口模板必须逐字段同源。
    contract = default_final_p1_config()
    assert data["boss"]["id"] == contract["boss"]["id"]
    assert data["boss"]["kind"] == contract["boss"]["kind"] == FINAL_BOSS_KIND
    assert tuple(data["boss"]["p"]) == FINAL_BOSS_POSITION == tuple(contract["boss"]["p"])
    assert data["echo_caps"] == contract["echo_caps"] == FINAL_ECHO_CAPS
    assert len(data["marks"]) == len(contract["marks"]) == 4
    for got, want in zip(data["marks"], contract["marks"]):
        for key in ("id", "kind", "slot", "role"):
            assert got[key] == want[key], (key, got, want)
        assert got["kind"] == FINAL_MARK_KIND
        assert tuple(got["p"]) == FINAL_MARK_POSITIONS[got["slot"]]
        assert tuple(got["p"]) == tuple(want["p"]) == FINAL_MARK_LAYOUT[got["slot"]]["p"]
        assert got["role"] == FINAL_MARK_LAYOUT[got["slot"]]["role"]
    assert data["cursor"]["id"] == contract["cursor"]["id"]
    assert data["cursor"]["kind"] == contract["cursor"]["kind"] == FINAL_CURSOR_KIND
    assert tuple(data["cursor"]["p"]) == FINAL_CURSOR_POSITION == tuple(contract["cursor"]["p"])

    # P1 流程：投影与四标记不可选不可伤，标记休眠不连边，唯一游标可被清理。
    assert data["boss"]["hostile"] is False
    assert data["boss"]["selectable"] is False and data["boss"]["damageable"] is False
    assert data["edges"] == []
    for mark in data["marks"]:
        assert mark["dormant"] is True and mark["linked"] is False
        for key in ("selectable", "targetable", "damageable", "hostile", "collectible"):
            assert mark[key] is False, (mark["id"], key)
        assert mark["immortal"] is True and mark["gc_exempt"] is True
    cursor = data["cursor"]
    assert cursor["hostile"] is True and cursor["selectable"] is True
    assert all(isinstance(cursor[key], (int, float)) and cursor[key] > 0
               for key in ("hp", "radius_design", "move_speed_design",
                           "attack_range_design", "attack_damage", "attack_interval_s"))

    # 债务回声：普通最多 2、精英最多 1、精英优先；干净回收不进池。
    echo = data["echo"]
    assert data["echo_caps"] == {"normal": 2, "elite": 1}
    assert echo["priority"] == ["elite", "normal"]
    assert echo["sources"] == ["unvisited", "damage_killed"]
    assert echo["exclude_cleared"] is True and echo["reuse_enemy_kind"] is True
    assert 0 < echo["hp_ratio"] <= 1 and 0 < echo["attack_scale"] <= 1
    assert echo["overflow_policy"] == "deferred_pressure"
    assert data["transitions"] == {"on_cleared": {"to_phase": "sweep"}}

    # 每次加载都是独立副本，运行时债务/阶段状态不会污染内容源。
    first = load_p1_mark_encounter()
    first["marks"].clear()
    assert len(load_p1_mark_encounter()["marks"]) == 4
    assert len(copy.deepcopy(data)["marks"]) == 4

    # 坏数据在加载边界被拒绝：漏标记、错角色、错坐标、预连边、缺回收入口。
    bad = copy.deepcopy(data)
    bad["marks"].pop()
    assert validate_p1_mark(bad)
    bad = copy.deepcopy(data)
    bad["marks"][0]["role"] = "OVERCLOCK"
    assert validate_p1_mark(bad)
    bad = copy.deepcopy(data)
    bad["marks"][1]["p"] = [0.50, 0.66]
    assert validate_p1_mark(bad)
    bad = copy.deepcopy(data)
    bad["marks"][0]["immortal"] = False
    assert validate_p1_mark(bad)
    bad = copy.deepcopy(data)
    bad["edges"] = [["runtime_final", "final_mark_top", "STRONG"]]
    assert validate_p1_mark(bad)
    bad = copy.deepcopy(data)
    bad["echo_caps"]["normal"] = 3
    assert validate_p1_mark(bad)
    bad = copy.deepcopy(data)
    bad["cursor"]["hostile"] = False
    assert validate_p1_mark(bad)

    print("FINAL BOSS P1 CONTENT OK")


if __name__ == "__main__":
    main()
