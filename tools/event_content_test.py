# -*- coding: utf-8 -*-
"""人物交互重写版内容回归：16 个选择事件、4 个奖励、13 类效果全覆盖、种类去重、插件目录。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memory_run.run import event_effects  # noqa: E402
from memory_run.run.runstate import CARD_DEFS  # noqa: E402
from memory_run.content import plugin_pool  # noqa: E402

EVENTS_FILE = ROOT / "memory_run" / "content" / "events" / "events.json"
REWARDS_FILE = ROOT / "memory_run" / "content" / "rewards" / "rewards.json"
SOLO = {"EV_COOLING_VENT", "EV_SHALLOW_RISK", "EV_TWO_CATWALKS"}
ALLOWED_FIXED_CARDS = {"ECC", "LOSSY", "COMPRESS", "SWEEP", "SHIELD", "STRIKE"}
ALLOWED_EFFECTS = {
    "max_hp", "hp", "speed", "shards", "card", "card_random", "upgrade_card",
    "lose_card", "remove_card", "repair_dead", "grant_plugin", "plugin_capacity", "necro",
}
PLUGIN_IDS = {"PLG_STATIC_INLINE", "PLG_MEM_DEFRAG", "PLG_CRON_WRITE", "PLG_COPY",
              "PLG_OPTIMIZER", "PLG_OFFLINE_SYNC", "PLG_RECEIPT"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def kind_of(eff):
    if eff["type"] == "card":
        return ("card", eff["key"])
    if eff["type"] == "remove_card":
        return ("remove_card", eff["key"])
    if eff["type"] == "grant_plugin":
        return ("grant_plugin", eff.get("id") or eff.get("pool"))
    return (eff["type"],)


def check_list(effects, where, allow_empty=True):
    errors = event_effects.check_effects(effects)
    assert not errors, "%s 效果不合法: %r" % (where, errors)
    if not allow_empty:
        assert effects, "%s 不能为空" % where
    for eff in effects:
        kind = eff["type"]
        assert kind in ALLOWED_EFFECTS
        if kind == "card":
            assert eff["key"] in CARD_DEFS and eff["key"] in ALLOWED_FIXED_CARDS
        if kind == "shards":
            assert 1 <= abs(eff["delta"]) <= 3
        if kind == "grant_plugin":
            assert eff.get("id") in PLUGIN_IDS or eff.get("pool") == "runtime_plugin"
            if eff.get("id"):
                assert plugin_pool.get_plugin(eff["id"]) is not None
        if kind == "plugin_capacity":
            assert eff["delta"] > 0


def main():
    # 插件目录：7 枚（v0.2 首批 9 中的 4 枚 + 事件/奖励用到的 3 枚候选）
    plugins = plugin_pool.load_plugins()
    assert {p["id"] for p in plugins} == PLUGIN_IDS
    for p in plugins:
        assert p["id"].startswith("PLG_") and p["name"] and p["desc"]
        if p["id"] == "PLG_COPY":
            assert p.get("copy") == "previous" and not p.get("triggers")
        else:
            assert 1 <= len(p.get("triggers") or []) <= 2

    data = load(EVENTS_FILE)
    events = data["events"]
    assert data["schema"] == 3 and data["pool"] == "runtime_event_pool" and len(events) == 16
    assert len({e["id"] for e in events}) == 16 and {e["id"] for e in events} >= SOLO
    assert sum(e["mode"] == "npc" for e in events) == 13
    assert sum(e["mode"] == "solo" for e in events) == 3
    used = set()
    empty_n = 0
    for e in events:
        assert e["structure"] == "choice" and e.get("in_pool") is True and e["body"]
        if e["mode"] == "npc":
            assert len(e["characters"]) >= 2 and any(n != "我" for n in e["characters"])
        else:
            assert e["characters"] == ["我"]
        opts = e["options"]
        assert len(opts) == 3, "%s 应为三选项" % e["id"]
        used_cost, used_gain = set(), set()
        for o in opts:
            where = "%s/%s" % (e["id"], o["label"])
            check_list(o["cost"], where + " cost")
            check_list(o["gain"], where + " gain")
            assert o["cost"], where + " 代价不能为空"
            assert o["feedback"].strip() and o["cost"] and o.get("gain") is not None
            if not o["gain"]:
                empty_n += 1
            ck = {kind_of(x) for x in o["cost"]}
            gk = {kind_of(x) for x in o["gain"]} if o["gain"] else {("none",)}
            assert not (ck & used_cost), where + " 代价种类重复"
            assert not (gk & used_gain), where + " 收益种类重复"
            used_cost |= ck
            used_gain |= gk
            for x in o["cost"] + o["gain"]:
                used.add(x["type"])
    assert empty_n == 9
    assert used == ALLOWED_EFFECTS, "事件未覆盖: %r" % (ALLOWED_EFFECTS - used)
    # 删净值后不应再有 balance/净值/略赚 字段
    text = EVENTS_FILE.read_text(encoding="utf-8")
    assert "balance" not in text and "净值" not in text and "略赚" not in text

    rw = load(REWARDS_FILE)
    exp = [("reward_link", 1, 1, 3), ("reward_backup", 1, 2, 4), ("reward_compile", 2, 1, 3), ("reward_last", 3, 2, 3)]
    assert [(r["id"], r["segment"], r["pick"], len(r["options"])) for r in rw["rewards"]] == exp
    rw_used = set()
    for r in rw["rewards"]:
        kinds = set()
        for o in r["options"]:
            assert o.get("cost") == []
            check_list(o.get("gain"), r["id"] + "/" + o["label"], allow_empty=False)
            gk = {kind_of(x) for x in o["gain"]}
            assert not (gk & kinds), r["id"] + " 收益种类重复"
            kinds |= gk
            for x in o["gain"]:
                rw_used.add(x["type"])
                assert x["type"] != "shards"
        assert len(kinds) == len(r["options"])
    assert {"card", "card_random", "upgrade_card", "grant_plugin", "plugin_capacity"} <= rw_used
    # reward_last 改三选二，去掉有损爆发
    last_labels = [o["label"] for o in rw["rewards"][-1]["options"]]
    assert len(last_labels) == 3 and all("有损爆发" not in x for x in last_labels)
    # 升级只在两处：16-B 与 reward_backup
    upgrade_where = [(e["id"], o["label"]) for e in events for o in e["options"] if any(x["type"] == "upgrade_card" for x in o["gain"])]
    assert upgrade_where == [("EV_DRILL_INSTRUCTOR", "请他开小灶，把一张牌锤炼到 ++")]
    assert any(any(x["type"] == "upgrade_card" for x in o["gain"]) for o in rw["rewards"][1]["options"])
    print("EVENT CONTENT OK：16 选择事件（13 人物交互 + 3 单人风险）/ 48 选项 / 13 类效果全覆盖")
    print("奖励 OK：4 个奖励，最后为三选二且无有损爆发；升级牌仅 16-B 与「备份」各一处")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
