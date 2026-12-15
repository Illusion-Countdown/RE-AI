# -*- coding: utf-8 -*-
"""第一层地图生成器回归：骨架 / 规则 / 配额 / 约束 / 确定性 / 反例。"""
import json
import random
import sys
import types
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# mapgen / map_schema 只依赖标准库，但 memory_run.content.__init__ 会间接
# import pygame。这里用空壳包绕开它，保证本测试在没有 pygame 的环境也能跑。
for _name, _path in (("memory_run", ROOT / "memory_run"),
                     ("memory_run.content", ROOT / "memory_run" / "content")):
    if _name not in sys.modules:
        _mod = types.ModuleType(_name)
        _mod.__path__ = [str(_path)]
        sys.modules[_name] = _mod

from memory_run.content import mapgen  # noqa: E402
from memory_run.content import content_pools  # noqa: E402
from memory_run.content.map_schema import (  # noqa: E402
    MapError, load_map_file, validate_map,
)

SEEDS = 200


def check_skeleton(skeleton):
    commits = skeleton["commits"]
    assert len(commits) == 25, "节点数应为 25，实际 %d" % len(commits)

    slots = [c for c in commits if c.get("role") == "slot"]
    assert len(slots) == 21, "内容槽应为 21，实际 %d" % len(slots)

    fixed = [c for c in commits if c.get("role") in ("start", "boss", "guardian")]
    assert len(fixed) == 4, "固定节点应为 4（start / boss×2 / guardian）"
    assert {c["id"] for c in fixed} == {"c00", "d4", "e7", "g00"}

    assert all("type" not in c for c in commits), "骨架里不允许出现 type"
    assert all("segment" in c for c in slots), "每个 slot 必须带 segment"

    by_seg = Counter(c["segment"] for c in slots)
    assert dict(by_seg) == {1: 9, 2: 6, 3: 6}, "分段槽位数不对: %r" % dict(by_seg)

    paths = [l for l in skeleton["links"] if l["kind"] == "path"]
    rungs = [l for l in skeleton["links"] if l["kind"] == "rung"]
    assert len(paths) == 30, "path 应为 30，实际 %d" % len(paths)
    assert len(rungs) == 3, "rung 应为 3，实际 %d" % len(rungs)

    rung_pairs = {(l["from"], l["to"]) for l in rungs}
    assert rung_pairs == {("a1", "b1"), ("b5", "c5"), ("a8", "b8")}, \
        "rung 端点不对: %r" % (rung_pairs,)


def check_rules(skeleton, rules):
    slots = [c for c in skeleton["commits"] if c.get("role") == "slot"]
    total = sum(rules["types"].values())
    assert total == len(slots), "类型总数 %d 与槽位 %d 不一致" % (total, len(slots))
    for segment in rules["segments"]:
        want = sum(segment["types"].values())
        have = sum(1 for c in slots if c["segment"] == segment["segment"])
        assert want == have, "第 %s 段配额 %d 与槽位 %d 不一致" % (
            segment["segment"], want, have)


def check_generated(seed, data, skeleton, rules):
    errors = validate_map(data)
    assert not errors, "seed %d 生成结果不合法: %r" % (seed, errors[:4])

    commits = data["commits"]
    assert len(commits) == 25
    assert data.get("seed") == seed
    assert isinstance(data.get("rules_version"), int)

    by_id = {c["id"]: c for c in commits}

    # 类型配额：逐段与规则比对
    slots = [c for c in skeleton["commits"] if c.get("role") == "slot"]
    for segment in rules["segments"]:
        ids = [c["id"] for c in slots if c["segment"] == segment["segment"]]
        kinds = Counter(by_id[cid]["type"] for cid in ids)
        assert dict(kinds) == dict(segment["types"]), \
            "seed %d 第 %s 段配额不符: %r != %r" % (
                seed, segment["segment"], dict(kinds), segment["types"])

    # rank 1 不许出商店
    for cid, commit in by_id.items():
        if commit.get("rank") == 1 and commit["type"] == "shop":
            raise AssertionError("seed %d: rank 1 出现了商店 %s" % (seed, cid))

    # 商店不相邻（path 或 rung）
    adj = mapgen.adjacency(skeleton)
    for cid, commit in by_id.items():
        if commit["type"] != "shop":
            continue
        for other in adj.get(cid, ()):
            if by_id[other]["type"] == "shop":
                raise AssertionError("seed %d: %s 与 %s 两家商店相邻" % (seed, cid, other))

    # 内容已就绪：内容节点不再带 placeholder，且必须能解析到池里的真实内容
    cp = content_pools
    for commit in commits:
        kind = commit["type"]
        if kind == "event":
            assert not commit.get("status"), \
                "seed %d: 事件 %s 仍是占位" % (seed, commit["id"])
            event = cp.get_event(commit.get("event"))
            assert event is not None, \
                "seed %d: 事件 %s 的 id 不在事件池里: %r" % (
                    seed, commit["id"], commit.get("event"))
            assert event.get("options") or event.get("gain")
        elif kind == "reward":
            assert not commit.get("status"), \
                "seed %d: 奖励 %s 仍是占位" % (seed, commit["id"])
            reward = cp.get_reward(commit.get("reward"))
            assert reward is not None, \
                "seed %d: 奖励 %s 的 id 不在奖励池里: %r" % (
                    seed, commit["id"], commit.get("reward"))
        elif kind == "shop":
            assert not commit.get("status"), \
                "seed %d: 商店 %s 仍是占位" % (seed, commit["id"])
            assert cp.get_shop_pool(commit.get("pool")) is not None, \
                "seed %d: 商店 %s 的 pool 不在商店池里: %r" % (
                    seed, commit["id"], commit.get("pool"))

    # 同一种事件不会在同一张图上出现两次（池子够大，抽完不放回）
    ev_ids = [c["event"] for c in commits if c["type"] == "event"]
    assert len(ev_ids) == len(set(ev_ids)), \
        "seed %d: 同一张图里抽到了重复事件" % seed


def check_p0(path):
    data = load_map_file(path)
    assert len(data["commits"]) == 25
    assert data["id"] == mapgen.MAP_ID
    for commit in data["commits"]:
        if commit["type"] == "reward":
            assert commit.get("reward"), "P0 的奖励节点缺少 reward 字段"
        if commit["type"] in ("event", "shop", "reward"):
            assert not commit.get("status"), \
                "P0 的 %s 仍带 placeholder（内容已完成，应替换）" % commit["id"]


def main():
    skeleton = mapgen.load_skeleton()
    rules = mapgen.load_rules()
    check_skeleton(skeleton)
    check_rules(skeleton, rules)
    print("骨架 OK：25 节点 / 21 槽 / 30 path / 3 rung")

    check_p0(mapgen.MAP_FILE)
    print("P0 占位图 OK：%s" % mapgen.MAP_FILE.name)

    for seed in range(SEEDS):
        first = mapgen.generate(seed, skeleton, rules)
        again = mapgen.generate(seed, skeleton, rules)
        assert json.dumps(first, sort_keys=True, ensure_ascii=False) == \
               json.dumps(again, sort_keys=True, ensure_ascii=False), \
               "seed %d 两次生成结果不同" % seed
        check_generated(seed, first, skeleton, rules)
    print("%d 个 seed 全部通过（含同 seed 复现）" % SEEDS)

    # 容错：内容不可用时保留占位，不阻塞开图
    no_content = mapgen.generate(0, skeleton, rules, content=False)
    placeholders = [c for c in no_content["commits"]
                    if c.get("status") == "placeholder"]
    assert placeholders, "内容不可用时应该保留 placeholder"
    print("占位回退 OK：%d 个内容节点保留 placeholder" % len(placeholders))

    # 反例：配额与槽位不匹配必须报错
    bad = json.loads(json.dumps(rules))
    bad["segments"][0]["types"]["shop"] += 1
    try:
        mapgen.sample_types(skeleton, bad, random.Random(0))
    except MapError:
        print("反例 OK：配额不匹配会抛 MapError")
    else:
        raise AssertionError("配额不匹配居然没报错")

    print("\nMAPGEN OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
