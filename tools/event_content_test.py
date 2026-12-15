# -*- coding: utf-8 -*-
"""事件 / 奖励 / 商店的内容回归：结构、代价、可结算、HP 最低 1。

结算部分优先用真实的 ``RunState``；环境里没有 pygame 时退回一个声明式的
测试替身（只实现 event_effects 用到的属性），保证逻辑在任何环境都能验证。
"""
import json
import random
import sys
import types
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# memory_run.run.__init__ 会 import runstate → pygame。这里用空壳包绕开它，
# 让 event_effects（纯逻辑）在没有 pygame 的环境也能加载。
for _name, _path in (("memory_run", ROOT / "memory_run"),
                     ("memory_run.run", ROOT / "memory_run" / "run")):
    if _name not in sys.modules:
        _mod = types.ModuleType(_name)
        _mod.__path__ = [str(_path)]
        sys.modules[_name] = _mod

from memory_run.run import event_effects  # noqa: E402

CONTENT = ROOT / "memory_run" / "content"
EVENTS_FILE = CONTENT / "events" / "events.json"
REWARDS_FILE = CONTENT / "rewards" / "rewards.json"
SHOPS_FILE = CONTENT / "shops" / "shops.json"

EXPECT_EVENTS = 17
EXPECT_OPTIONS = 36
EXPECT_REWARDS = 4

CARD_POOL = ("CUT", "SWEEP", "COMPRESS", "ECC", "LOSSY")


# ---------------------------------------------------------------- 测试替身
class _StubCard:
    def __init__(self, key):
        self.key = key
        self.up = False
        self.anchor = None

    @property
    def name(self):
        return self.key + ("++" if self.up else "")


class _StubGrid:
    def __init__(self):
        self.dead = set()

    def auto_place(self, card):
        card.anchor = (0, 0)
        return True


class _StubDeck:
    def __init__(self, keys):
        self.grid = _StubGrid()
        self.cards = [_StubCard(k) for k in keys]
        self.vault = []

    def add(self, key):
        card = _StubCard(key)
        self.cards.append(card)
        return card

    def remove_card(self, card):
        if card in self.cards:
            self.cards.remove(card)
        if card in self.vault:
            self.vault.remove(card)


class _StubRun:
    """只实现 event_effects 用到的接口。"""

    def __init__(self, seed=1):
        self.rng = random.Random(seed)
        self.max_hp = 100.0
        self.hp = 100.0
        self.speed = 268.0
        self.deck = _StubDeck(("CUT", "SWEEP", "ECC"))
        self._dead_seq = 0

    def make_card_rewards(self, count=1):
        picked = []
        while len(picked) < count:
            key = self.rng.choice(CARD_POOL)
            if key not in picked:
                picked.append(key)
        return picked

    def add_dead_cells(self, n):
        added = 0
        for _ in range(n):
            self.deck.grid.dead.add((self._dead_seq, 99))
            self._dead_seq += 1
            added += 1
        return added


def _make_run(seed):
    try:
        from memory_run.run.runstate import RunState  # 需要 pygame
    except Exception:
        return _StubRun(seed), "stub"
    return RunState(seed=seed), "real"


# ---------------------------------------------------------------- 校验
def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_effects(effects, where):
    errors = event_effects.check_effects(effects)
    assert not errors, "%s 效果不合法: %r" % (where, errors)


def check_event_pool(data):
    assert data["pool"] == "runtime_event_pool", "事件池 id 不对"
    events = data["events"]
    assert len(events) == EXPECT_EVENTS, \
        "事件数应为 %d，实际 %d" % (EXPECT_EVENTS, len(events))

    ids = [e["id"] for e in events]
    assert len(set(ids)) == len(ids), "事件 id 有重复"

    kinds = Counter(e["structure"] for e in events)
    assert kinds == {"hotspot": 5, "single": 7, "narrative": 5}, \
        "结构分布不对: %r" % dict(kinds)

    options = 0
    for event in events:
        where = event["id"]
        assert event.get("title"), "%s 缺少标题" % where
        assert event.get("enter"), "%s 缺少进场文案" % where
        check_effects(event.get("gain") or [], where + ".gain")

        items = event.get("options") or []
        if event["structure"] == "narrative":
            assert not items, "%s 是纯叙事，不该有选项" % where
            assert event.get("gain"), "%s 纯叙事必须有固定收益" % where
            continue

        assert len(items) == 3, "%s 应该有 3 个选项，实际 %d" % (where, len(items))
        labels = [o.get("label") for o in items]
        assert len(set(labels)) == 3, "%s 选项名重复" % where
        for opt in items:
            tag = "%s.%s" % (where, opt.get("id"))
            assert opt.get("label"), "%s 缺少 label" % tag
            assert opt.get("gain"), "%s 没有收益" % tag
            assert opt.get("cost"), "%s 没有代价（每个选项必须有代价）" % tag
            check_effects(opt["gain"], tag + ".gain")
            check_effects(opt["cost"], tag + ".cost")
            options += 1

    assert options == EXPECT_OPTIONS, \
        "选项总数应为 %d，实际 %d" % (EXPECT_OPTIONS, options)


def check_reward_pool(data):
    assert data["pool"] == "runtime_reward", "奖励池 id 不对"
    rewards = data["rewards"]
    assert len(rewards) == EXPECT_REWARDS, \
        "奖励点应为 %d，实际 %d" % (EXPECT_REWARDS, len(rewards))

    assert [r["segment"] for r in rewards] == [1, 1, 2, 3], \
        "奖励点分段应为 2/1/1（按段顺序排列）"
    assert [r["pick"] for r in rewards] == [1, 2, 1, 2], \
        "三选一 / 四选二 / 三选一 / 三选二 的 pick 不对"

    for reward in rewards:
        where = reward["id"]
        assert reward.get("title"), "%s 缺少标题" % where
        items = reward["options"]
        assert reward["pick"] <= len(items), "%s 的 pick 超过选项数" % where
        labels = [o.get("label") for o in items]
        assert len(set(labels)) == len(labels), "%s 选项名重复" % where
        for opt in items:
            tag = "%s.%s" % (where, opt.get("id"))
            assert opt.get("gain"), "%s 没有收益" % tag
            assert not opt.get("cost"), "%s 是奖励，不该有代价" % tag
            check_effects(opt["gain"], tag + ".gain")


def check_shop_pool(data):
    assert data["pool"] == "runtime_shop", "商店池 id 不对"
    assert int(data.get("items", 0)) > 0, "商店件数必须大于 0"
    assert data.get("currency") == "shards", "货币字段应为 shards"
    assert int(data.get("price_base", 0)) > 0, "基础价格必须大于 0"


def check_settlement(events, rewards):
    seed = 1
    used = set()
    count = 0
    for event in events:
        for opt in event.get("options") or []:
            run, kind = _make_run(seed)
            used.add(kind)
            seed += 1
            report = event_effects.apply_option(run, opt)
            where = "%s.%s" % (event["id"], opt.get("id"))
            assert report["ok"], "%s 结算失败: %r" % (where, report["errors"])
            _assert_state(run, where)
            count += 1

    for reward in rewards:
        for opt in reward["options"]:
            run, kind = _make_run(seed)
            used.add(kind)
            seed += 1
            report = event_effects.apply_option(run, opt)
            where = "%s.%s" % (reward["id"], opt.get("id"))
            assert report["ok"], "%s 结算失败: %r" % (where, report["errors"])
            _assert_state(run, where)
            count += 1
    return count, used


def _assert_state(run, where):
    assert run.hp >= 1.0, "%s 把生命打到了 0（最低应为 1）" % where
    assert run.hp <= run.max_hp, "%s 当前生命超过上限" % where
    assert run.max_hp >= 1.0, "%s 生命上限被压到 0" % where
    assert run.speed > 0, "%s 移速变成 0" % where


def check_map_content():
    """从生成的地图里按节点抽内容：6 事件 / 4 奖励 / 6 商店都能解析到池里。"""
    from memory_run.content import content_pools, mapgen

    data = mapgen.generate(42)
    seed = data["seed"]
    events = rewards = shops = 0
    for commit in data["commits"]:
        ctype = commit["type"]
        if ctype == "event":
            resolved = content_pools.resolve_node(commit, seed)
            assert resolved and (resolved.get("options") or resolved.get("gain")), \
                "事件 %s 解析不到内容: %r" % (commit["id"], commit.get("event"))
            assert not commit.get("status"), "%s 仍是占位" % commit["id"]
            events += 1
        elif ctype == "reward":
            resolved = content_pools.resolve_node(commit, seed)
            assert resolved and resolved.get("options"), \
                "奖励 %s 解析不到内容: %r" % (commit["id"], commit.get("reward"))
            assert not commit.get("status"), "%s 仍是占位" % commit["id"]
            rank = int(commit.get("rank", 0))
            seg = 1 if 1 <= rank <= 3 else (2 if 5 <= rank <= 6 else 3)
            assert int(resolved.get("segment") or 0) == seg, \
                "奖励 %s 的段不匹配（rank %d → 段 %d，实际 %s）" % (
                    commit["id"], rank, seg, resolved.get("segment"))
            rewards += 1
        elif ctype == "shop":
            resolved = content_pools.resolve_node(commit, seed)
            assert resolved and resolved.get("pool"), \
                "商店 %s 解析不到 pool: %r" % (commit["id"], commit.get("pool"))
            shops += 1
    assert (events, rewards, shops) == (6, 4, 6), \
        "地图内容数量不对：事件 %d / 奖励 %d / 商店 %d" % (events, rewards, shops)
    return events + rewards + shops


def main():
    events = load(EVENTS_FILE)
    rewards = load(REWARDS_FILE)
    shops = load(SHOPS_FILE)

    check_event_pool(events)
    print("事件池 OK：17 个事件 / 36 条选项 / 每个选项都有代价")

    check_reward_pool(rewards)
    print("奖励池 OK：4 个点（2/1/1），pick 1/2/1/2")

    check_shop_pool(shops)
    print("商店池 OK：runtime_shop")

    total = check_map_content()
    print("地图抽取 OK：6 事件 / 4 奖励 / 6 商店（共 %d 个内容节点可解析）" % total)

    count, used = check_settlement(events["events"], rewards["rewards"])
    print("结算 OK：%d 次全部通过（RunState 来源: %s）"
          % (count, "/".join(sorted(used))))
    if "real" not in used:
        print("注意：环境缺 pygame，结算用的是测试替身；CI 里会用真实 RunState")

    print("\nEVENT CONTENT OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
