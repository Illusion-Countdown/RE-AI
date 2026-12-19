# -*- coding: utf-8 -*-
"""事件 / 奖励内容回归：结构、16 事件、平衡标注、种类去重、效果白名单。"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memory_run.run import event_effects  # noqa: E402
from memory_run.run.runstate import CARD_DEFS  # noqa: E402

EVENTS_FILE = ROOT / "memory_run" / "content" / "events" / "events.json"
REWARDS_FILE = ROOT / "memory_run" / "content" / "rewards" / "rewards.json"

EXPECTED_TITLES = [
    "人机验证", "急换！一张就行！", "搜索助手", "快速安装（推荐）", "散热风扇", "歌词",
    "最后 1%", "没画完的盾牌", "上一秒的我", "你先转", "剪贴板只有一格",
    "候选词", "哄你开心.exe", "更新已就绪", "缺字", "快捷方式",
]
EXPECTED_IDS = [
    "EV_CAPTCHA", "EV_ECC_SWAP", "EV_SEARCH_PET", "EV_FAST_INSTALL", "EV_COOLING_FAN",
    "EV_LYRICS", "EV_LAST_PERCENT", "EV_UNFINISHED_SHIELD", "EV_LAST_SECOND_ME",
    "EV_YOU_SPIN_FIRST", "EV_CLIPBOARD", "EV_CANDIDATE_WORDS", "EV_CHEER_YOU_UP",
    "EV_UPDATE_READY", "EV_MISSING_GLYPH", "EV_SHORTCUT",
]
ALLOWED_FIXED_CARDS = {"ECC", "LOSSY", "COMPRESS", "SWEEP", "SHIELD", "STRIKE"}
EXPECTED_REWARDS = [
    ("reward_link", "多一条线", 1, 1, 3),
    ("reward_backup", "备份", 1, 2, 4),
    ("reward_compile", "编译选项", 2, 1, 3),
    ("reward_last", "最后一次编译", 3, 2, 3),
]

# 与平衡稿表头一致的价值口径，只用于核对“略赚 / 略亏”标注，不是结算逻辑。
VALUE = {"hp": 1.0, "max_hp": 1.0, "speed": 0.65, "shards": 1.0,
         "card_random": 4.2, "repair_dead": 4.0, "lose_card": 4.2}
CARD_VALUE = {"CUT": 2.0, "SWEEP": 4.0, "SHIELD": 4.0, "STRIKE": 4.0,
              "COMPRESS": 5.0, "ECC": 5.0, "LOSSY": 6.0}


def effect_value(eff):
    kind = eff["type"]
    if kind in ("hp", "max_hp", "speed", "shards"):
        return eff["delta"] * VALUE[kind]
    if kind == "card":
        return CARD_VALUE[eff["key"]]
    if kind in ("card_random", "repair_dead"):
        return VALUE[kind] * int(eff.get("count", 1))
    if kind == "lose_card":
        return -VALUE[kind] * int(eff.get("count", 1))
    if kind == "remove_card":
        return -CARD_VALUE[eff["key"]] * int(eff.get("count", 1))
    if kind == "necro":
        return -4.0 * int(eff.get("count", 1))
    raise AssertionError("未知效果: %r" % kind)


def effects_value(effects):
    return sum(effect_value(eff) for eff in effects)


def kind_of(eff):
    if eff["type"] == "card":
        return ("card", eff["key"])
    if eff["type"] == "remove_card":
        return ("remove_card", eff["key"])
    return (eff["type"],)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_effect_list(effects, where, allow_empty=True):
    errors = event_effects.check_effects(effects)
    assert not errors, "%s 效果不合法: %r" % (where, errors)
    if not allow_empty:
        assert effects, "%s 不能为空" % where
    for eff in effects:
        assert eff["type"] != "upgrade_card", "%s 不得使用已退役的 upgrade_card" % where
        if eff["type"] == "card" or eff["type"] == "remove_card":
            key = eff["key"]
            assert key in CARD_DEFS, "%s 使用了不存在的牌 %r" % (where, key)
            assert key in ALLOWED_FIXED_CARDS, "%s 的固定牌不在事件白名单: %s" % (where, key)
        if eff["type"] == "shards":
            assert abs(int(eff["delta"])) <= 3, "%s 碎片变动超过 3: %r" % (where, eff)


def check_events():
    data = load(EVENTS_FILE)
    assert data["schema"] == 2 and data["pool"] == "runtime_event_pool"
    assert data["layer"] == "runtime" and data["exit_event"] == "EV_LYRICS"
    events = data["events"]
    assert len(events) == 16, "应有 16 个事件，实际 %d" % len(events)
    assert [e["title"] for e in events] == EXPECTED_TITLES, "事件标题/顺序不对"
    assert [e["id"] for e in events] == EXPECTED_IDS, "事件 id/顺序不对"
    assert len({e["id"] for e in events}) == 16, "事件 id 重复"

    lyric = next(e for e in events if e["id"] == "EV_LYRICS")
    assert lyric["structure"] == "linear" and lyric["in_pool"] is False
    assert not lyric.get("options") and lyric.get("body") and lyric.get("after")
    assert lyric["continue_label"] == "跟着唱完这首"
    assert lyric["after"][-1] == "「这回我知道啦！」"

    pool = [e for e in events if e.get("in_pool", True)]
    assert len(pool) == 15 and lyric not in pool, "随机池应为 15 个选择事件"
    assert sum(len(e["options"]) for e in pool) == 34, "选项总数应为 34"
    assert dict(Counter(len(e["options"]) for e in pool)) == {2: 11, 3: 4}, \
        "16 事件应为 11 个二选一 + 4 个三选一（《歌词》无选项）"

    total_cost_empty = total_gain_empty = total_win = 0
    for event in pool:
        eid = event["id"]
        assert event["structure"] == "choice" and event["body"], "%s 缺正文" % eid
        labels = [o["label"] for o in event["options"]]
        assert len(set(labels)) == len(labels), "%s 选项名重复" % eid
        winners = [o["label"] for o in event["options"] if o["balance"] == "略赚"]
        losers = [o["label"] for o in event["options"] if o["balance"] == "略亏"]
        assert len(winners) == 1 and len(losers) == len(event["options"]) - 1, \
            "%s 应恰好一个略赚、其余略亏: %r / %r" % (eid, winners, losers)
        total_win += len(winners)
        used_cost_kinds = set()
        used_gain_kinds = set()
        for opt in event["options"]:
            where = "%s/%s" % (eid, opt["label"])
            check_effect_list(opt["cost"], where + " cost")
            check_effect_list(opt["gain"], where + " gain")
            assert opt["cost"], "%s 的代价不能为「无」" % where
            assert isinstance(opt["feedback"], str) and opt["feedback"].strip(), \
                "%s 缺选择后反馈" % where
            if not opt["gain"]:
                total_gain_empty += 1
            if not opt["cost"]:
                total_cost_empty += 1
            cost_kinds = {kind_of(e) for e in opt["cost"]}
            gain_kinds = {kind_of(e) for e in opt["gain"]} if opt["gain"] else {("none",)}
            assert not (cost_kinds & used_cost_kinds), \
                "%s 的代价种类与同事件其它选项重复: %r" % (where, cost_kinds & used_cost_kinds)
            assert not (gain_kinds & used_gain_kinds), \
                "%s 的收益种类与同事件其它选项重复: %r" % (where, gain_kinds & used_gain_kinds)
            used_cost_kinds |= cost_kinds
            used_gain_kinds |= gain_kinds
            net = effects_value(opt["gain"]) + effects_value(opt["cost"])
            if opt["balance"] == "略赚":
                assert net > 0, "%s 标为略赚但净值为 %.2f" % (where, net)
            else:
                assert net < 0, "%s 标为略亏但净值为 %.2f" % (where, net)
            for eff in opt["cost"]:
                if eff["type"] == "shards":
                    assert eff["delta"] < 0, "%s 碎片收益不应写在代价里" % where
                if eff["type"] == "remove_card":
                    assert eff["key"] == "ECC" and eff["count"] == 1
            for eff in opt["gain"]:
                if eff["type"] == "shards":
                    assert eff["delta"] > 0 and eff["delta"] <= 3, \
                        "%s 碎片奖励必须在 1..3: %r" % (where, eff)
        assert len(used_cost_kinds) == len(event["options"]), \
            "%s 各选项代价种类没有做到两两不同" % eid
        assert len(used_gain_kinds) == len(event["options"]), \
            "%s 各选项收益种类没有做到两两不同" % eid

    assert total_cost_empty == 0, "不应再有代价为「无」的选项"
    assert total_gain_empty == 6, "收益为「无」的选项应为 6 个，实际 %d" % total_gain_empty
    assert total_win == 15, "15 个选择事件应各有一个略赚"
    shard_gains = [o["gain"][0]["delta"] for e in pool for o in e["options"]
                   if o["gain"] and o["gain"][0]["type"] == "shards"]
    shard_costs = [-o["cost"][0]["delta"] for e in pool for o in e["options"]
                   if o["cost"] and o["cost"][0]["type"] == "shards"]
    assert shard_gains == [3, 3, 3], "碎片奖励应全部为 ×3: %r" % shard_gains
    assert shard_costs == [1, 1], "碎片代价应各为 ×1: %r" % shard_costs
    print("事件 OK：16 个事件 / 15 个选择事件 / 34 个选项（15 略赚、19 略亏、6 个无收益）")
    print("事件校验 OK：代价全部非空；同事件内代价/收益种类两两不同；碎片收支全部 ≤3")


def check_rewards():
    data = load(REWARDS_FILE)
    assert data["schema"] == 1 and data["pool"] == "runtime_reward"
    assert data["layer"] == "runtime"
    rewards = data["rewards"]
    assert len(rewards) == 4
    for reward, expected in zip(rewards, EXPECTED_REWARDS):
        rid, title, segment, pick, n_opts = expected
        assert (reward["id"], reward["title"], int(reward["segment"]),
                int(reward["pick"]), len(reward["options"])) == expected, \
            "%s 奖励配置与恢复基线不符" % rid
        picked_kinds = set()
        for opt in reward["options"]:
            where = "%s/%s" % (rid, opt["label"])
            assert opt.get("cost") in (None, []), "%s 是奖励，不能有代价" % where
            check_effect_list(opt.get("gain"), where + " gain", allow_empty=False)
            kinds = {kind_of(e) for e in opt["gain"]}
            assert not (kinds & picked_kinds), "%s 的收益种类与同奖励其它选项重复" % where
            picked_kinds |= kinds
    print("奖励 OK：旧 4 个奖励恢复，段位 2/1/1，形式 1/2/1/2，全部纯收益且收益种类不重复")


def main():
    check_events()
    check_rewards()
    print("\nEVENT CONTENT OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
