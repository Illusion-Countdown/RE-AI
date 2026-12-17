# -*- coding: utf-8 -*-
"""最终 Boss P2 Sweep 的内容层配置（C 侧）。

只保存可直接读取的数据与最小校验，不实现 Boss AI、伤害或渲染。
配置沿用 ``memory_run/core/final_contract.py`` 的节点 kind、槽位角色与
归一化 PLAY 坐标，供 A 的正式 Battle 与 B 的表现层读取。

所有数值均为占位，后续调优只改 JSON，不在内容层写战斗分支。
本模块只负责 P2，不依赖 P1 的加载器；两条内容 PR 可独立评审。
"""
from copy import deepcopy
import json
from numbers import Real
from pathlib import Path


P2_SWEEP_FILE = "p2_sweep.json"
FINAL_BOSS_DATA_DIR = Path(__file__).resolve().parent / "final_boss"

# 内部最终 Boss 节点 kind；不加入公开关卡编辑器的 KEEP_ENEMIES。
FINAL_BOSS_KIND = "RUNTIME_FINAL"
FINAL_MARK_KIND = "FINAL_MARK"

# 方位决定角色与 Buff，P1/P2/P3 共用，不能随意换位。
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

# 五个主动技能 + 独立的标记挂载，共六项；每一项都必须落成配置字段。
P2_SKILL_FIELDS = {
    "contact_combo": (
        "display_name", "type", "trigger_distance_design", "radius_design",
        "half_angle_rad", "windup_s", "combo_hits", "combo_gap_s",
        "round_interval_s", "damage_per_hit", "applies_stun",
    ),
    "stack_quake": (
        "display_name", "type", "trigger_range_design", "trigger_chance",
        "roll_interval_s", "cooldown_s", "max_radius_design", "expand_s",
        "hold_s", "fade_s", "damage", "stun_s", "recover_s",
    ),
    "jmp_dash": (
        "display_name", "type", "min_range_design", "max_range_design",
        "cooldown_s", "windup_s", "speed_design", "min_dash_time_s",
        "hit_radius_bonus_design", "damage", "knockback_design",
        "recover_s", "applies_stun",
    ),
    "row_scan": (
        "display_name", "type", "trigger_range_design", "cooldown_s",
        "windup_s", "half_angle_rad", "radius_design", "damage",
        "knockback_design", "recover_s", "applies_stun",
    ),
    "address_rush": (
        "display_name", "type", "trigger_min_distance_design", "cooldown_s",
        "fan_windup_s", "fan_count", "fan_half_angle_rad", "fan_speed_design",
        "fan_radius_design", "fan_damage", "fan_life_s", "fan_delay_s",
        "chase_speed_design", "catch_radius_bonus_design", "catch_damage",
        "catch_player_stun_s", "recover_s", "cut_stun_boss_s", "on_cut",
        "on_catch",
    ),
    "mark_attach": (
        "display_name", "max_active_links", "cooldown_s", "cast_s",
        "break_lockout_s", "lockout_scope", "low_hp_priority_ratio",
        "low_hp_priority_role", "otherwise_roles", "fallback_any_available",
        "on_player_link_cut",
    ),
}
P2_BUFF_ROLES = ("REFILL", "WRITE_PROTECT", "SHORT_SPAWN", "OVERCLOCK")
P2_AI_PRIORITY = (
    "address_rush", "jmp_dash", "row_scan", "mark_attach",
    "stack_quake", "contact_combo",
)


def _is_number(value):
    return isinstance(value, Real) and not isinstance(value, bool)


def _same_position(actual, expected):
    return (
        isinstance(actual, (list, tuple))
        and len(actual) == 2
        and all(_is_number(v) for v in actual)
        and all(abs(float(a) - float(b)) < 1e-9
                for a, b in zip(actual, expected))
    )


def _validate_marks(data, errors):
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
        # P2 标记仍是场地锚点：不可选、不可伤、不能被普通 GC 清掉。
        for key in ("selectable", "targetable", "damageable", "hostile",
                    "collectible", "linked"):
            if mark.get(key) is not False:
                errors.append("%s.%s 必须为 false" % (label, key))
        for key in ("immortal", "gc_exempt"):
            if mark.get(key) is not True:
                errors.append("%s.%s 必须为 true" % (label, key))
        if mark.get("dormant") is not False:
            errors.append("%s.dormant 必须为 false（P2 不再休眠）" % label)
    if seen_slots != set(FINAL_MARK_SLOTS):
        errors.append("标记槽位必须完整覆盖 %r" % sorted(FINAL_MARK_SLOTS))


def validate_p2_sweep(data):
    """返回 P2 Sweep 配置的错误列表；空列表表示可加载。"""
    errors = []
    if not isinstance(data, dict):
        return ["P2 配置必须是对象"]
    if data.get("schema") != 1:
        errors.append("schema 必须为 1")
    if data.get("id") != "final_boss_p2_sweep":
        errors.append("id 必须为 final_boss_p2_sweep")
    if data.get("phase") != "sweep":
        errors.append("phase 必须为 sweep")
    if data.get("value_status") != "placeholder":
        errors.append("value_status 必须为 placeholder")

    boss = data.get("boss")
    if not isinstance(boss, dict):
        errors.append("缺少 boss")
    else:
        if boss.get("id") != "runtime_final" or boss.get("kind") != FINAL_BOSS_KIND:
            errors.append("boss 必须是 runtime_final / %s" % FINAL_BOSS_KIND)
        if boss.get("appearance") != "entity":
            errors.append("P2 boss.appearance 必须为 entity")
        if not _same_position(boss.get("p"), FINAL_BOSS_POSITION):
            errors.append("boss 坐标应为 %r" % (FINAL_BOSS_POSITION,))
        for key in ("hostile", "selectable", "targetable", "damageable"):
            if boss.get(key) is not True:
                errors.append("P2 实体 boss.%s 必须为 true" % key)
        for key in ("hp", "radius_design"):
            if not _is_number(boss.get(key)) or float(boss[key]) <= 0:
                errors.append("boss.%s 必须为正数占位" % key)
        move = boss.get("move")
        if not isinstance(move, dict):
            errors.append("boss 缺少 move")
        else:
            for key in ("speed_design", "stop_distance_design", "margin_design"):
                if not _is_number(move.get(key)) or float(move[key]) <= 0:
                    errors.append("boss.move.%s 必须为正数占位" % key)

    _validate_marks(data, errors)
    if data.get("edges") != []:
        errors.append("P2 初始 edges 必须为空：Boss 尚未挂载任何标记")

    ai = data.get("ai")
    if not isinstance(ai, dict):
        errors.append("缺少 ai")
    else:
        if ai.get("natural_priority") != list(P2_AI_PRIORITY):
            errors.append("ai.natural_priority 与既定顺序不一致")
        if ai.get("fallback") != "chase":
            errors.append("ai.fallback 必须为 chase")

    skills = data.get("skills")
    expected_skills = set(P2_SKILL_FIELDS) - {"mark_attach"}
    if not isinstance(skills, dict) or set(skills) != expected_skills:
        errors.append("skills 必须正好包含 %r" % sorted(expected_skills))
    else:
        for key, fields in P2_SKILL_FIELDS.items():
            if key == "mark_attach":
                continue
            block = skills[key]
            if not isinstance(block, dict):
                errors.append("skills.%s 必须是对象" % key)
                continue
            missing = [field for field in fields if field not in block]
            if missing:
                errors.append("skills.%s 缺少字段: %s" % (key, ", ".join(missing)))

    attach = data.get("mark_attach")
    if not isinstance(attach, dict):
        errors.append("缺少 mark_attach")
    else:
        missing = [f for f in P2_SKILL_FIELDS["mark_attach"] if f not in attach]
        if missing:
            errors.append("mark_attach 缺少字段: " + ", ".join(missing))
        if attach.get("max_active_links") != 3:
            errors.append("P2 同时最多只能挂载 3 个标记（P3 才四连）")
        lockout = attach.get("break_lockout_s")
        if not _is_number(lockout) or float(lockout) <= 0:
            errors.append("mark_attach.break_lockout_s 必须为正数")
        if attach.get("lockout_scope") != "per_mark":
            errors.append("mark_attach.lockout_scope 必须为 per_mark")
        if attach.get("low_hp_priority_role") != "REFILL":
            errors.append("mark_attach.low_hp_priority_role 必须为 REFILL")
        roles = attach.get("otherwise_roles")
        if not isinstance(roles, list) or \
                set(roles) != {"WRITE_PROTECT", "SHORT_SPAWN", "OVERCLOCK"}:
            errors.append("mark_attach.otherwise_roles 必须为防御/召唤/攻击")
        for key in ("cooldown_s", "cast_s"):
            if not _is_number(attach.get(key)) or float(attach[key]) <= 0:
                errors.append("mark_attach.%s 必须为正数" % key)
        ratio = attach.get("low_hp_priority_ratio")
        if not _is_number(ratio) or not 0.0 < float(ratio) <= 1.0:
            errors.append("mark_attach.low_hp_priority_ratio 必须在 (0, 1] 内")

    buffs = data.get("buffs")
    if not isinstance(buffs, dict) or set(buffs) != set(P2_BUFF_ROLES):
        errors.append("buffs 必须正好包含四标记角色 %r" % (list(P2_BUFF_ROLES),))
    else:
        blocks_ok = True
        for role in P2_BUFF_ROLES:
            block = buffs[role]
            if not isinstance(block, dict) or block.get("status") != "placeholder":
                errors.append("buffs.%s 必须是 placeholder 配置" % role)
                blocks_ok = False
        if blocks_ok:
            refill = buffs["REFILL"]
            heal = refill.get("heal_per_second")
            if not _is_number(heal) or float(heal) <= 0:
                errors.append("REFILL.heal_per_second 必须为正数")
            if refill.get("heal_cap") != "boss_max_hp":
                errors.append("REFILL.heal_cap 暂定为 boss_max_hp")
            protect = buffs["WRITE_PROTECT"]
            taken = protect.get("damage_taken_multiplier")
            if not _is_number(taken) or not 0.0 < float(taken) <= 1.0:
                errors.append("WRITE_PROTECT.damage_taken_multiplier 必须在 (0, 1] 内")
            short = buffs["SHORT_SPAWN"]
            if short.get("summon_kind") != "SHORT":
                errors.append("SHORT_SPAWN.summon_kind 必须为 SHORT")
            for key in ("summon_count", "summon_interval_s",
                        "max_alive_per_link", "summon_hp"):
                value = short.get(key)
                if not _is_number(value) or float(value) <= 0:
                    errors.append("SHORT_SPAWN.%s 必须为正数" % key)
            if short.get("persistent_while_linked") is not True:
                errors.append("SHORT_SPAWN.persistent_while_linked 必须为 true")
            overclock = buffs["OVERCLOCK"]
            for key in ("damage_multiplier", "attack_rate_multiplier"):
                value = overclock.get(key)
                if not _is_number(value) or float(value) <= 1.0:
                    errors.append("OVERCLOCK.%s 必须大于 1 才是增益" % key)

    transitions = data.get("transitions")
    expected_transitions = {
        "enter": {
            "from_phase": "mark",
            "trigger": "p1_cleared",
            "boss_active": True,
        },
        "exit": {
            "trigger": "boss_hp_zero",
            "to_phase": "compact",
            "next_boss_hp_ratio": 0.30,
        },
    }
    if transitions != expected_transitions:
        errors.append("transitions 必须为 P1 清场进入、Boss HP 归零转 Compact 并回 30%")
    return errors


def load_p2_sweep_config():
    """读取一份全新的 P2 Sweep 配置；配置不合法时抛 ValueError。"""
    path = FINAL_BOSS_DATA_DIR / P2_SWEEP_FILE
    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    errors = validate_p2_sweep(data)
    if errors:
        raise ValueError("P2 Sweep 内容配置无效: " + "; ".join(errors))
    return deepcopy(data)
