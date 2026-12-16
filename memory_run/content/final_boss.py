# -*- coding: utf-8 -*-
"""最终 Boss 的内容层配置（C 侧）。

这里只保存可直接读取的数据与最小校验，不实现 Boss AI、伤害或渲染。
配置采用与 ``memory_run/core/final_contract.py`` 相同的节点 kind、槽位角色
和归一化 PLAY 坐标；runtime 接入后由 A 的 Battle 消费。

所有数值均为占位，后续调优只改 JSON，不在内容层写战斗分支。
"""
from copy import deepcopy
import json
from numbers import Real
from pathlib import Path


FINAL_BOSS_DATA_DIR = Path(__file__).resolve().parent / "final_boss"

P1_MARK_FILE = "p1_mark.json"

# 内部最终 Boss 节点 kind；不加入公开关卡编辑器的 KEEP_ENEMIES。
FINAL_BOSS_KIND = "RUNTIME_FINAL"
FINAL_MARK_KIND = "FINAL_MARK"
FINAL_CURSOR_KIND = "FINAL_CURSOR"

# 方位决定角色与 Buff，P1/P2/P3 共用，不能按行随意换位。
FINAL_MARK_SLOTS = {
    "top": "REFILL",
    "bottom": "WRITE_PROTECT",
    "left": "SHORT_SPAWN",
    "right": "OVERCLOCK",
}
FINAL_MARK_POSITIONS = {
    "top": (0.50, 0.34),
    "bottom": (0.50, 0.72),
    "left": (0.18, 0.53),
    "right": (0.82, 0.53),
}
FINAL_BOSS_POSITION = (0.50, 0.53)
FINAL_CURSOR_POSITION = (0.50, 0.82)


def _is_number(value):
    return isinstance(value, Real) and not isinstance(value, bool)


def _is_unit_position(value):
    return (
        isinstance(value, (list, tuple))
        and len(value) == 2
        and all(_is_number(v) and 0.0 <= float(v) <= 1.0 for v in value)
    )


def _same_position(actual, expected):
    return (
        isinstance(actual, (list, tuple))
        and len(actual) == 2
        and all(abs(float(a) - float(b)) < 1e-9
                for a, b in zip(actual, expected))
    )


def _validate_marks(data, errors, *, dormant):
    marks = data.get("marks")
    if not isinstance(marks, list) or len(marks) != len(FINAL_MARK_SLOTS):
        errors.append("marks 必须正好有 4 个固定标记")
        return
    seen_slots = set()
    seen_ids = set()
    for index, mark in enumerate(marks):
        label = "marks[%d]" % index
        if not isinstance(mark, dict):
            errors.append(label + " 必须是对象")
            continue
        slot = mark.get("slot")
        if slot not in FINAL_MARK_SLOTS:
            errors.append("%s 的 slot 非法: %r" % (label, slot))
            continue
        if slot in seen_slots:
            errors.append("标记槽位重复: %s" % slot)
        seen_slots.add(slot)
        expected_role = FINAL_MARK_SLOTS[slot]
        if mark.get("role") != expected_role:
            errors.append("%s 的 role 应为 %s，实际为 %r"
                          % (label, expected_role, mark.get("role")))
        if mark.get("id") in seen_ids:
            errors.append("标记 id 重复: %r" % mark.get("id"))
        seen_ids.add(mark.get("id"))
        if mark.get("kind") != FINAL_MARK_KIND:
            errors.append("%s 的 kind 应为 %s" % (label, FINAL_MARK_KIND))
        if not _same_position(mark.get("p"), FINAL_MARK_POSITIONS[slot]):
            errors.append("%s 的固定坐标应为 %r，实际为 %r"
                          % (label, FINAL_MARK_POSITIONS[slot], mark.get("p")))
        if not str(mark.get("name", "")).strip():
            errors.append(label + " 缺少 name")
        # P1/P2 的标记都是场地锚点：不可选、不可伤、不能被普通 GC 清掉。
        for key in ("selectable", "targetable", "damageable", "hostile",
                    "collectible", "linked"):
            if mark.get(key) is not False:
                errors.append("%s.%s 必须为 false" % (label, key))
        for key in ("immortal", "gc_exempt"):
            if mark.get(key) is not True:
                errors.append("%s.%s 必须为 true" % (label, key))
        if mark.get("dormant") is not dormant:
            errors.append("%s.dormant 应为 %r" % (label, dormant))
    if seen_slots != set(FINAL_MARK_SLOTS):
        errors.append("标记槽位必须完整覆盖 %r" % sorted(FINAL_MARK_SLOTS))


def validate_p1_mark(data):
    """返回 P1 Mark 遭遇数据的错误列表；空列表表示可加载。"""
    errors = []
    if not isinstance(data, dict):
        return ["遭遇数据必须是对象"]
    if data.get("schema") != 1:
        errors.append("schema 必须为 1")
    if data.get("id") != "final_boss_p1_mark":
        errors.append("id 必须为 final_boss_p1_mark")
    if data.get("phase") != "mark":
        errors.append("phase 必须为 mark")
    if data.get("value_status") != "placeholder":
        errors.append("value_status 必须为 placeholder")

    boss = data.get("boss")
    if not isinstance(boss, dict):
        errors.append("缺少 boss")
    else:
        if boss.get("id") != "runtime_final" or boss.get("kind") != FINAL_BOSS_KIND:
            errors.append("boss 必须是 runtime_final / %s" % FINAL_BOSS_KIND)
        if not _same_position(boss.get("p"), FINAL_BOSS_POSITION):
            errors.append("boss 坐标应为 %r" % (FINAL_BOSS_POSITION,))
        for key in ("selectable", "targetable", "damageable", "hostile"):
            if boss.get(key) is not False:
                errors.append("P1 投影 boss.%s 必须为 false" % key)
        if boss.get("appearance") != "projection":
            errors.append("P1 boss.appearance 必须为 projection")

    _validate_marks(data, errors, dormant=True)

    cursor = data.get("cursor")
    if not isinstance(cursor, dict):
        errors.append("缺少 cursor")
    else:
        if cursor.get("id") != "final_cursor" or cursor.get("kind") != FINAL_CURSOR_KIND:
            errors.append("cursor 必须是 final_cursor / %s" % FINAL_CURSOR_KIND)
        if not _same_position(cursor.get("p"), FINAL_CURSOR_POSITION):
            errors.append("cursor 坐标应为 %r" % (FINAL_CURSOR_POSITION,))
        for key in ("hp", "radius_design", "move_speed_design",
                    "attack_range_design", "attack_damage", "attack_interval_s"):
            if not _is_number(cursor.get(key)) or float(cursor[key]) <= 0:
                errors.append("cursor.%s 必须为正数占位" % key)
        for key in ("hostile", "targetable", "selectable"):
            if cursor.get(key) is not True:
                errors.append("cursor.%s 必须为 true" % key)

    if data.get("edges") != []:
        errors.append("P1 初始 edges 必须为空：标记不连 ROOT，也不预连 Boss")
    if data.get("echo_caps") != {"normal": 2, "elite": 1}:
        errors.append("echo_caps 必须为普通 2 / 精英 1")
    echo = data.get("echo")
    if not isinstance(echo, dict):
        errors.append("缺少 echo 配置")
    else:
        if echo.get("priority") != ["elite", "normal"]:
            errors.append("echo.priority 必须先精英后普通")
        if echo.get("sources") != ["unvisited", "damage_killed"]:
            errors.append("echo.sources 必须只含 unvisited / damage_killed")
        if echo.get("exclude_cleared") is not True or echo.get("reuse_enemy_kind") is not True:
            errors.append("回声必须排除已清理债务并沿用原敌人 kind")
        for key in ("hp_ratio", "attack_scale"):
            if not _is_number(echo.get(key)) or not 0.0 < float(echo[key]) <= 1.0:
                errors.append("echo.%s 必须在 (0, 1] 内" % key)
        if echo.get("overflow_policy") != "deferred_pressure":
            errors.append("echo.overflow_policy 暂定为 deferred_pressure")
    if data.get("transitions") != {"on_cleared": {"to_phase": "sweep"}}:
        errors.append("transitions 暂定为 P1 清场 → sweep")
    return errors


def _load_json(filename):
    path = FINAL_BOSS_DATA_DIR / filename
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def load_p1_mark_encounter():
    """读取一份全新的 P1 Mark 遭遇配置；配置不合法时抛 ValueError。"""
    data = _load_json(P1_MARK_FILE)
    errors = validate_p1_mark(data)
    if errors:
        raise ValueError("P1 Mark 内容配置无效: " + "; ".join(errors))
    return deepcopy(data)
