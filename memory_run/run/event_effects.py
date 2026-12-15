# -*- coding: utf-8 -*-
"""事件 / 奖励的效果结算。

设计约束（Issue #142）：

- 只用已有字段，不引入新机制：生命上限、当前生命、移速、卡、升级、坏死格、收回卡
- 失败不扣资源；**HP 最低 1**
- 效果只在本层生效（数值类由调用方在出层时回滚，本模块不负责）
- 任何一条效果都无法把状态搞坏：越界值就地夹紧，未知类型报错但不改状态

效果格式（JSON 里的 ``gain`` / ``cost`` 都是这种列表）::

    {"type": "max_hp",      "delta": 10}
    {"type": "hp",          "delta": -4}
    {"type": "speed",       "delta": 8}
    {"type": "card",        "key": "CUT"}
    {"type": "card_random", "count": 1}
    {"type": "upgrade_card"}
    {"type": "repair_dead", "count": 2}
    {"type": "lose_card"}
    {"type": "necro",       "count": 1}

本模块不 import battle / ui / pygame，只依赖标准库。
"""
HP_FLOOR = 1.0
MAX_HP_FLOOR = 1.0
SPEED_FLOOR = 40.0
MAX_CARD_DRAW = 3

KNOWN_TYPES = (
    "max_hp", "hp", "speed", "card", "card_random",
    "upgrade_card", "repair_dead", "lose_card", "necro",
)


class EffectError(ValueError):
    """效果数据不合法。"""


def _clamp(value, low, high):
    return low if value < low else (high if value > high else value)


# ---------------------------------------------------------------- 单项效果
def _max_hp(run, delta):
    """上限 +N 时按旧上限补血（溢出浪费）；上限 -N 时夹紧当前生命。"""
    old_max = float(run.max_hp)
    run.max_hp = max(MAX_HP_FLOOR, old_max + delta)
    if delta > 0:
        run.hp = min(float(run.hp) + delta, old_max)
    else:
        run.hp = min(float(run.hp), run.max_hp)
    run.hp = _clamp(float(run.hp), HP_FLOOR, run.max_hp)
    return "生命上限 %+d（当前 %.0f/%.0f）" % (delta, run.hp, run.max_hp)


def _hp(run, delta):
    run.hp = _clamp(float(run.hp) + delta, HP_FLOOR, float(run.max_hp))
    return "生命 %+d（当前 %.0f/%.0f）" % (delta, run.hp, run.max_hp)


def _speed(run, delta):
    run.speed = max(SPEED_FLOOR, float(run.speed) + delta)
    return "移速 %+d（当前 %.0f）" % (delta, run.speed)


def _card(run, key):
    if not key:
        raise EffectError("card 缺少 key")
    run.deck.add(key)
    return "获得卡 %s" % key


def _card_random(run, count):
    count = max(1, min(MAX_CARD_DRAW, int(count or 1)))
    picked = run.make_card_rewards(count)
    for key in picked:
        run.deck.add(key)
    return "获得随机卡 %s" % "、".join(picked)


def _upgrade_card(run):
    """把一张未升级的卡升到 ++；没有可升的则不做事。"""
    candidates = [c for c in run.deck.cards if not c.up]
    if not candidates:
        return "没有可升级的卡"
    card = run.rng.choice(candidates)
    card.up = True
    return "升级 %s → %s" % (card.key, card.name)


def _repair_dead(run, count):
    """免费修坏死格；不足则浪费。"""
    count = max(1, int(count or 1))
    dead = sorted(run.deck.grid.dead)
    fixed = 0
    for cell in dead[:count]:
        run.deck.grid.dead.discard(cell)
        fixed += 1
    if fixed:
        for card in list(run.deck.vault):
            if run.deck.grid.auto_place(card):
                run.deck.vault.remove(card)
    return "修复坏死格 %d/%d" % (fixed, count)


def _lose_card(run, count=1):
    """随机收回 ``count`` 张拥有的牌；没有则不收，不足则收回现有的。"""
    count = max(1, int(count or 1))
    cards = list(run.deck.cards)
    if not cards:
        return "没有可收回的卡"
    picked = []
    pool = cards[:]
    while pool and len(picked) < count:
        card = run.rng.choice(pool)
        pool.remove(card)
        picked.append(card)
    for card in picked:
        run.deck.remove_card(card)
    return "收回卡 %s" % "、".join(c.key for c in picked)


def _necro(run, count):
    count = max(1, int(count or 1))
    added = run.add_dead_cells(count)
    return "增加坏死格 %d/%d" % (added, count)


_APPLY = {
    "max_hp": lambda run, eff: _max_hp(run, int(eff.get("delta", 0))),
    "hp": lambda run, eff: _hp(run, int(eff.get("delta", 0))),
    "speed": lambda run, eff: _speed(run, int(eff.get("delta", 0))),
    "card": lambda run, eff: _card(run, eff.get("key")),
    "card_random": lambda run, eff: _card_random(run, eff.get("count", 1)),
    "upgrade_card": lambda run, eff: _upgrade_card(run),
    "repair_dead": lambda run, eff: _repair_dead(run, eff.get("count", 1)),
    "lose_card": lambda run, eff: _lose_card(run, eff.get("count", 1)),
    "necro": lambda run, eff: _necro(run, eff.get("count", 1)),
}


# ---------------------------------------------------------------- 对外
def check_effects(effects):
    """只校验，不执行；返回错误列表。"""
    errors = []
    if effects is None:
        return errors
    if not isinstance(effects, list):
        return ["效果必须是数组"]
    for i, eff in enumerate(effects):
        if not isinstance(eff, dict):
            errors.append("effects[%d] 必须是对象" % i)
            continue
        kind = eff.get("type")
        if kind not in KNOWN_TYPES:
            errors.append("effects[%d] 未知类型: %r" % (i, kind))
            continue
        if kind in ("max_hp", "hp", "speed") and not isinstance(eff.get("delta"), int):
            errors.append("effects[%d] 缺少整数 delta" % i)
        if kind == "card" and not eff.get("key"):
            errors.append("effects[%d] 缺少 key" % i)
    return errors


def apply_effects(run, effects):
    """逐条执行；返回 (log, errors)。出错时已执行的部分不回滚。"""
    log, errors = [], check_effects(effects)
    if errors:
        return log, errors
    for eff in effects or []:
        try:
            log.append(_APPLY[eff["type"]](run, eff))
        except EffectError as exc:
            errors.append(str(exc))
        except Exception as exc:  # 单条效果失败不能把整局带崩
            errors.append("%s: %s" % (eff.get("type"), exc))
    return log, errors


def apply_option(run, option):
    """执行一个选项：先付代价，再拿收益。

    返回 ``{"ok": bool, "log": [...], "errors": [...]}``。
    代价执行失败时仍然继续（例如没有卡可收回），不阻断收益。
    """
    option = option or {}
    cost_log, cost_errors = apply_effects(run, option.get("cost") or [])
    gain_log, gain_errors = apply_effects(run, option.get("gain") or [])
    errors = cost_errors + gain_errors
    return {
        "ok": not errors,
        "log": cost_log + gain_log,
        "errors": errors,
    }
