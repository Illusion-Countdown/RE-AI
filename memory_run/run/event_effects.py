# -*- coding: utf-8 -*-
"""运行层事件 / 奖励的效果结算。

只依赖标准库，不 import battle / ui / pygame。

效果（JSON 的 ``cost`` / ``gain`` 都是效果列表）::

    {"type": "max_hp",      "delta": 5}
    {"type": "hp",          "delta": -4}
    {"type": "speed",       "delta": -4}
    {"type": "shards",      "delta": 3}
    {"type": "card",        "key": "ECC"}
    {"type": "card_random", "count": 1}
    {"type": "repair_dead", "count": 2}
    {"type": "lose_card",   "count": 1}
    {"type": "remove_card", "key": "ECC", "count": 1}
    {"type": "necro",       "count": 1}

规则：

- 一次选项/奖励是**原子**结算：先校验数据与可支付性，再冻结状态、按「先全部代价，后全部收益」
  执行；任何一步报错都把状态恢复到结算前，不会出现“扣了代价没给收益”。
- ``hp`` / ``max_hp`` 最低 1，回血不超过上限；``speed`` 最低 40；``shards`` 不允许扣成负数。
- ``lose_card`` 随机收回若干张拥有的牌（没有牌时不做任何事）；``remove_card`` 是内容层明确要求的
  “交出指定牌”，牌不够时整个选项不可执行。
- 数值类效果按旧规范由调用方在出层时决定是否回滚；本模块只负责本次结算。
"""
import copy

HP_FLOOR = 1.0
MAX_HP_FLOOR = 1.0
SPEED_FLOOR = 40.0
MAX_CARD_DRAW = 3

KNOWN_TYPES = (
    "max_hp", "hp", "speed", "shards", "card", "card_random",
    "repair_dead", "lose_card", "remove_card", "necro",
)

_SIGNED_INT_TYPES = ("max_hp", "hp", "speed", "shards")
_COUNT_TYPES = ("card_random", "repair_dead", "lose_card", "necro", "remove_card")
_CARD_TYPES = ("card", "remove_card")


class EffectError(ValueError):
    """效果数据不合法或当前状态无法支付。"""


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _clamp(value, low, high):
    return low if value < low else (high if value > high else value)


# ---------------------------------------------------------------- 单项效果
def _max_hp(run, delta):
    """上限 +N 时按旧上限补当前生命；上限 -N 时把当前生命夹到新上限。"""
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


def _shards(run, delta):
    current = int(getattr(run, "shards", 0))
    value = current + delta
    if value < 0:
        raise EffectError("碎片不足（需要 %d，当前 %d）" % (-delta, current))
    run.shards = value
    return "碎片 %+d（当前 %d）" % (delta, value)


def _card(run, key):
    key = key or ""
    try:
        run.deck.add(key)
    except Exception as exc:
        raise EffectError("无法获得卡牌 %s: %s" % (key or "?", exc))
    return "获得「%s」×1" % key


def _card_random(run, count):
    count = max(1, min(MAX_CARD_DRAW, int(count or 1)))
    picked = run.make_card_rewards(count)
    for key in picked:
        run.deck.add(key)
    return "随机获得 %s" % "、".join(picked)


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
    """随机收回拥有的牌；没有牌时不产生变化。"""
    count = max(1, int(count or 1))
    cards = list(run.deck.cards)
    if not cards:
        return "没有可收回的牌"
    take = min(count, len(cards))
    picked = run.rng.sample(cards, take)
    for card in picked:
        run.deck.remove_card(card)
    return "随机收回 %s" % "、".join(getattr(card, "key", "?") for card in picked)


def _remove_card(run, key, count=1):
    """交出指定牌；优先从仓库/未放置的副本里扣，数量不足直接失败。"""
    key = key or ""
    count = max(1, int(count or 1))
    cards = list(run.deck.cards_of(key))
    if len(cards) < count:
        raise EffectError("缺少可交出的「%s」（需要 %d，拥有 %d）"
                          % (key or "?", count, len(cards)))
    vault = set(id(card) for card in getattr(run.deck, "vault", []))
    cards.sort(key=lambda card: (0 if id(card) in vault else
                                 (1 if not getattr(card, "anchor", None) else 2)))
    for card in cards[:count]:
        run.deck.remove_card(card)
    return "交出「%s」×%d" % (key, count)


def _necro(run, count):
    count = max(1, int(count or 1))
    added = run.add_dead_cells(count)
    return "增加坏死格 %d/%d" % (added, count)


_APPLY = {
    "max_hp": lambda run, eff: _max_hp(run, int(eff.get("delta", 0))),
    "hp": lambda run, eff: _hp(run, int(eff.get("delta", 0))),
    "speed": lambda run, eff: _speed(run, int(eff.get("delta", 0))),
    "shards": lambda run, eff: _shards(run, int(eff.get("delta", 0))),
    "card": lambda run, eff: _card(run, eff.get("key")),
    "card_random": lambda run, eff: _card_random(run, eff.get("count", 1)),
    "repair_dead": lambda run, eff: _repair_dead(run, eff.get("count", 1)),
    "lose_card": lambda run, eff: _lose_card(run, eff.get("count", 1)),
    "remove_card": lambda run, eff: _remove_card(run, eff.get("key"), eff.get("count", 1)),
    "necro": lambda run, eff: _necro(run, eff.get("count", 1)),
}


# ---------------------------------------------------------------- 校验
def check_effects(effects):
    """只校验数据形状，不读写 run；返回错误列表。"""
    errors = []
    if effects is None:
        return errors
    if not isinstance(effects, list):
        return ["效果必须是数组"]
    for i, eff in enumerate(effects):
        where = "effects[%d]" % i
        if not isinstance(eff, dict):
            errors.append("%s 必须是对象" % where)
            continue
        kind = eff.get("type")
        if kind not in KNOWN_TYPES:
            errors.append("%s 未知类型: %r" % (where, kind))
            continue
        if kind in _SIGNED_INT_TYPES and not _is_int(eff.get("delta")):
            errors.append("%s 缺少整数 delta" % where)
        if kind in _COUNT_TYPES and "count" in eff and (
                not _is_int(eff.get("count")) or eff.get("count") < 1):
            errors.append("%s count 必须是正整数" % where)
        if kind in _CARD_TYPES and (not isinstance(eff.get("key"), str)
                                    or not eff.get("key").strip()):
            errors.append("%s 缺少 key" % where)
        if kind == "shards" and _is_int(eff.get("delta")) and eff["delta"] == 0:
            errors.append("%s 碎片 delta 不能为 0" % where)
    return errors


def check_option(run, option):
    """检查选项能否现在执行（不改状态）：数据合法、碎片够、指定牌够。"""
    option = option or {}
    errors = check_effects(option.get("cost") or []) + \
        check_effects(option.get("gain") or [])
    if errors:
        return errors
    for eff in option.get("cost") or []:
        kind = eff.get("type")
        if kind == "shards" and int(getattr(run, "shards", 0)) + int(eff.get("delta", 0)) < 0:
            errors.append("碎片不足（需要 %d，当前 %d）"
                          % (-int(eff.get("delta", 0)), int(getattr(run, "shards", 0))))
        elif kind == "remove_card":
            key = eff.get("key", "")
            need = int(eff.get("count", 1))
            have = len(run.deck.cards_of(key))
            if have < need:
                errors.append("缺少可交出的「%s」（需要 %d，拥有 %d）" % (key, need, have))
    return errors


# ---------------------------------------------------------------- 原子事务
def _snapshot(run):
    snap = {
        "deck": copy.deepcopy(run.deck),
        "stats": copy.deepcopy(getattr(run, "stats", None)),
        "last_room": copy.deepcopy(getattr(run, "last_room", None)),
    }
    for name in ("hp", "max_hp", "speed", "shards"):
        if hasattr(run, name):
            snap[name] = getattr(run, name)
    rng = getattr(run, "rng", None)
    if rng is not None and hasattr(rng, "getstate"):
        snap["rng_state"] = rng.getstate()
    return snap


def _restore(run, snap):
    for name in ("deck", "stats", "last_room", "hp", "max_hp", "speed", "shards"):
        if name in snap:
            setattr(run, name, snap[name])
    rng = getattr(run, "rng", None)
    if rng is not None and "rng_state" in snap and hasattr(rng, "setstate"):
        rng.setstate(snap["rng_state"])


def _run_atomic(run, effects):
    """在一个事务里执行效果；成功返回 (log, [])，失败回滚并返回 ( [], errors)。"""
    errors = check_effects(effects)
    if errors:
        return [], errors
    snap = _snapshot(run)
    log = []
    try:
        for eff in effects or []:
            log.append(_APPLY[eff["type"]](run, eff))
    except EffectError as exc:
        _restore(run, snap)
        return [], [str(exc)]
    except Exception as exc:  # 单条效果失败不能把整局带崩，也不能留下一半状态
        _restore(run, snap)
        return [], ["%s: %s" % ((effects or [{}])[len(log)].get("type", "?"), exc)]
    return log, []


def apply_effects(run, effects):
    """原子执行一组效果；返回 (log, errors)。失败时状态与调用前完全一致。"""
    return _run_atomic(run, effects)


def apply_option(run, option):
    """执行一个选项：先付全部代价，再拿全部收益；任一步失败整体回滚。"""
    option = option or {}
    costs = option.get("cost") or []
    gains = option.get("gain") or []
    pre = check_option(run, option)
    if pre:
        return {"ok": False, "log": [], "errors": pre}
    snap = _snapshot(run)
    log = []
    try:
        for eff in costs:
            log.append(_APPLY[eff["type"]](run, eff))
        for eff in gains:
            log.append(_APPLY[eff["type"]](run, eff))
    except EffectError as exc:
        _restore(run, snap)
        return {"ok": False, "log": [], "errors": [str(exc)]}
    except Exception as exc:
        _restore(run, snap)
        return {"ok": False, "log": [], "errors": ["结算失败: %s" % exc]}
    return {"ok": True, "log": log, "errors": []}


def _resolve_picks(reward, picks):
    options = reward.get("options") if isinstance(reward, dict) else None
    if not isinstance(options, list) or not options:
        return [], ["奖励缺少 options"]
    picked = []
    seen = set()
    for item in picks or []:
        if isinstance(item, bool):
            raise EffectError("选项下标不合法")
        if isinstance(item, int):
            if item < 0 or item >= len(options):
                raise EffectError("选项下标越界: %s" % item)
            opt = options[item]
        elif isinstance(item, str):
            opt = next((o for o in options if o.get("id") == item), None)
            if opt is None:
                raise EffectError("没有这个奖励选项: %s" % item)
        else:
            raise EffectError("选项下标不合法")
        oid = opt.get("id")
        if oid in seen:
            raise EffectError("同一个奖励选项不能重复选择: %s" % oid)
        seen.add(oid)
        picked.append(opt)
    return picked, []


def apply_reward(run, reward, picks):
    """领取奖励：恰好选够 ``reward['pick']`` 个不同选项，纯收益、一次性原子入账。"""
    reward = reward or {}
    try:
        picked, _errors = _resolve_picks(reward, picks)
    except EffectError as exc:
        return {"ok": False, "log": [], "errors": [str(exc)], "picked": []}
    if _errors:
        return {"ok": False, "log": [], "errors": _errors, "picked": []}
    need = int(reward.get("pick", 1) or 1)
    if len(picked) != need:
        return {"ok": False, "log": [],
                "errors": ["需要选择 %d 项，实际选择 %d 项" % (need, len(picked))],
                "picked": []}
    effects = []
    for opt in picked:
        if opt.get("cost"):
            return {"ok": False, "log": [], "picked": [],
                    "errors": ["奖励选项不能带代价: %s" % opt.get("id")]}
        effects.extend(opt.get("gain") or [])
    log, errors = _run_atomic(run, effects)
    if errors:
        return {"ok": False, "log": [], "errors": errors, "picked": []}
    return {"ok": True, "log": log, "errors": [],
            "picked": [opt.get("id") for opt in picked]}
