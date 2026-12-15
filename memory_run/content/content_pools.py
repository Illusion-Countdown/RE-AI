# -*- coding: utf-8 -*-
"""第一层内容池：事件 / 奖励 / 商店。

- 读取 ``content/events/events.json``、``content/rewards/rewards.json``、
  ``content/shops/shops.json``
- 地图生成时按 seed 决定每个内容槽放什么（事件 id / 奖励 id / 商店 pool）
- 运行时按 id 查内容（供 App / UI 接入）

只依赖标准库，不 import battle / ui / run / pygame。
"""
import copy
import json
import random
from pathlib import Path

CONTENT_DIR = Path(__file__).resolve().parent
EVENT_FILE = CONTENT_DIR / "events" / "events.json"
REWARD_FILE = CONTENT_DIR / "rewards" / "rewards.json"
SHOP_FILE = CONTENT_DIR / "shops" / "shops.json"

EVENT_POOL_ID = "runtime_event_pool"
REWARD_POOL_ID = "runtime_reward"
SHOP_POOL_ID = "runtime_shop"

CONTENT_TYPES = ("event", "reward", "shop")


class ContentError(ValueError):
    """内容池数据缺失或不合法。"""


# ---------------------------------------------------------------- 读取
def _read(path):
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ContentError("%s: 读取失败: %s" % (path.name, exc))
    except json.JSONDecodeError as exc:
        raise ContentError("%s: JSON 解析失败: %s" % (path.name, exc))


def load_events(path=None):
    data = _read(path or EVENT_FILE)
    events = data.get("events")
    if not isinstance(events, list) or not events:
        raise ContentError("events.json 没有 events 列表")
    return events


def load_rewards(path=None):
    data = _read(path or REWARD_FILE)
    rewards = data.get("rewards")
    if not isinstance(rewards, list) or not rewards:
        raise ContentError("rewards.json 没有 rewards 列表")
    return rewards


def load_shops(path=None):
    data = _read(path or SHOP_FILE)
    if not isinstance(data, dict) or not data.get("pool"):
        raise ContentError("shops.json 缺少 pool")
    return data


# ---------------------------------------------------------------- 查询
def get_event(event_id):
    for event in load_events():
        if event.get("id") == event_id:
            return event
    return None


def get_reward(reward_id):
    for reward in load_rewards():
        if reward.get("id") == reward_id:
            return reward
    return None


def get_shop_pool(pool_id):
    data = load_shops()
    return data if data.get("pool") == pool_id else None


def event_ids():
    return [e["id"] for e in load_events()]


def reward_ids(segment=None):
    return [r["id"] for r in load_rewards()
            if segment is None or int(r.get("segment") or 0) == int(segment)]


def content_ready():
    """三份内容池是否能全部读出来。"""
    try:
        load_events()
        load_rewards()
        load_shops()
    except ContentError:
        return False
    return True


# ---------------------------------------------------------------- 抽取
def draw_layer_slots(slots, rng):
    """为内容槽抽具体内容。

    ``slots``：``[{"id", "type", "segment"}]``，只关心 event / reward / shop。

    返回 ``{slot_id: {"event": id} | {"reward": id} | {"pool": id}}``；
    同类型最多抽满整个池，超出才重复（本层 6/4/6 都不超）。
    """
    events = load_events()
    rewards = load_rewards()
    shops = load_shops()

    out = {}
    ordered = [s for s in slots if s.get("type") in CONTENT_TYPES]

    # 事件：整池打乱，按槽位顺序依次发
    ev_ids = [e["id"] for e in events]
    rng.shuffle(ev_ids)
    ev_slots = [s for s in ordered if s.get("type") == "event"]
    for i, slot in enumerate(ev_slots):
        out[slot["id"]] = {"event": ev_ids[i % len(ev_ids)]}

    # 奖励：按段匹配（rewards.json 里带 segment）
    by_seg = {}
    for reward in rewards:
        by_seg.setdefault(int(reward.get("segment") or 0), []).append(reward["id"])
    rw_slots = [s for s in ordered if s.get("type") == "reward"]
    seg_order = []
    for slot in rw_slots:
        seg = int(slot.get("segment") or 0)
        if seg not in seg_order:
            seg_order.append(seg)
    for seg in seg_order:
        ids = list(by_seg.get(seg) or [r["id"] for r in rewards])
        rng.shuffle(ids)
        seg_slots = [s for s in rw_slots if int(s.get("segment") or 0) == seg]
        for i, slot in enumerate(seg_slots):
            out[slot["id"]] = {"reward": ids[i % len(ids)]}

    # 商店：单池，所有商店节点用同一个 pool
    for slot in ordered:
        if slot.get("type") == "shop":
            out[slot["id"]] = {"pool": shops["pool"]}

    return out


def draw_event_for_seed(seed):
    """独立抽一个事件（用在只有 pool id、没绑定具体事件的旧数据上）。"""
    rng = random.Random("%s:%d" % (EVENT_POOL_ID, int(seed)))
    ids = event_ids()
    return rng.choice(ids)


def resolve_node(commit, seed=0):
    """把地图节点解析成可用的内容 dict；看不懂的类型返回 None。"""
    ctype = commit.get("type")
    if ctype == "event":
        eid = commit.get("event")
        if eid == EVENT_POOL_ID:
            eid = draw_event_for_seed(seed)
        return get_event(eid)
    if ctype == "reward":
        rid = commit.get("reward")
        if rid == REWARD_POOL_ID:
            return None
        return get_reward(rid)
    if ctype == "shop":
        return get_shop_pool(commit.get("pool"))
    return None


def clone_content(item):
    return copy.deepcopy(item)
