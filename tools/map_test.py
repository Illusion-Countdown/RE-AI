# -*- coding: utf-8 -*-
"""Git 地图 schema 与 1.20 第一层契约回归。"""
import copy
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from memory_run.content.map_schema import (
    MapError, PLACEHOLDER, load_map_file, load_maps, normalize_map,
    save_map, validate_map,
)


def _commit(cid, ctype, lane, rank, **extra):
    item = {"id": cid, "type": ctype, "lane": lane, "rank": rank}
    item.update(extra)
    return item


def layer_runtime():
    """1.20 第一层：25 commit、30 path、3 rung、3–2–2 三段、2 区 Boss。"""
    commits = [
        _commit("c00", "start", "L3", 0),
        _commit("a1", "reward", "L1", 1, reward="runtime_reward"),
        _commit("b1", "battle", "L2", 1, level="custom_01"),
        _commit("c1", "event", "L3", 1, event="trade"),
        _commit("a2", "shop", "L1", 2, pool="runtime_shop"),
        _commit("b2", "event", "L2", 2, event="help"),
        _commit("c2", "battle", "L3", 2, level="custom_01"),
        _commit("a3", "event", "L1", 3, event="risk"),
        _commit("b3", "shop", "L2", 3, pool="runtime_shop"),
        _commit("c3", "reward", "L3", 3, reward="runtime_reward"),
        _commit("d4", "boss", "L2", 4, boss="gc_core",
                buff_pool="runtime"),
        _commit("a5", "battle", "L1", 5, level="custom_01"),
        _commit("b5", "shop", "L2", 5, pool="runtime_shop"),
        _commit("c5", "event", "L3", 5, event="narrative"),
        _commit("a6", "reward", "L1", 6, reward="runtime_reward"),
        _commit("b6", "battle", "L2", 6, level="custom_01"),
        _commit("c6", "shop", "L3", 6, pool="runtime_shop"),
        _commit("e7", "boss", "L2", 7, boss="auditor",
                buff_pool="runtime"),
        _commit("a8", "reward", "L1", 8, reward="runtime_reward"),
        _commit("b8", "event", "L2", 8, event="choice"),
        _commit("c8", "shop", "L3", 8, pool="runtime_shop"),
        _commit("a9", "battle", "L1", 9, level="custom_01"),
        _commit("b9", "shop", "L2", 9, pool="runtime_shop"),
        _commit("c9", "event", "L3", 9, event="penalty"),
        _commit("g00", "guardian", "L2", 10, boss="runtime_layer_boss",
                buff_pool="runtime"),
    ]

    def path(a, b):
        return {"from": a, "to": b, "kind": "path"}

    def rung(a, b):
        return {"from": a, "to": b, "kind": "rung"}

    links = [
        # 起点散开
        path("c00", "a1"), path("c00", "b1"), path("c00", "c1"),
        # 第一段 rank1 -> rank2 -> rank3
        path("a1", "a2"), path("b1", "b2"), path("c1", "c2"),
        path("a2", "a3"), path("b2", "b3"), path("c2", "c3"),
        # 区 Boss-A 闸门
        path("a3", "d4"), path("b3", "d4"), path("c3", "d4"),
        # 第二段 rank5 -> rank6
        path("d4", "a5"), path("d4", "b5"), path("d4", "c5"),
        path("a5", "a6"), path("b5", "b6"), path("c5", "c6"),
        # 区 Boss-B 闸门
        path("a6", "e7"), path("b6", "e7"), path("c6", "e7"),
        # 第三段 rank8 -> rank9
        path("e7", "a8"), path("e7", "b8"), path("e7", "c8"),
        path("a8", "a9"), path("b8", "b9"), path("c8", "c9"),
        # 守卫收束
        path("a9", "g00"), path("b9", "g00"), path("c9", "g00"),
        # 每段一条 rung
        rung("a2", "b2"), rung("b5", "c5"), rung("b8", "c8"),
    ]

    return {
        "schema": 2,
        "id": "layer_runtime",
        "layer": "runtime",
        "title": "运行时层·第一层",
        "start": "c00",
        "guardian": "g00",
        "lanes": ["L1", "L2", "L3"],
        "commits": commits,
        "links": links,
    }


def _children(commits, links):
    out = {}
    for link in links:
        if link["kind"] == "path":
            out.setdefault(link["from"], []).append(link["to"])
    return out


def expect_error(data, label):
    assert validate_map(data), "%s 应该校验失败" % label


def main():
    data = layer_runtime()
    errors = validate_map(data)
    assert not errors, errors

    normalized = normalize_map(data)
    assert normalized["schema"] == 2
    assert len(normalized["commits"]) == 25, len(normalized["commits"])
    assert len(normalized["links"]) == 33, len(normalized["links"])

    commits = {c["id"]: c for c in normalized["commits"]}
    types = [c["type"] for c in normalized["commits"]]
    assert types.count("start") == 1
    assert types.count("battle") == 5, types.count("battle")
    assert types.count("event") == 6, types.count("event")
    assert types.count("reward") == 4, types.count("reward")
    assert types.count("shop") == 6, types.count("shop")
    assert types.count("boss") == 2, types.count("boss")
    assert types.count("guardian") == 1

    paths = [l for l in normalized["links"] if l["kind"] == "path"]
    rungs = [l for l in normalized["links"] if l["kind"] == "rung"]
    assert len(paths) == 30, len(paths)
    assert len(rungs) == 3, len(rungs)
    assert sorted({c["rank"] for c in normalized["commits"]}) == list(range(11))

    # 三段：rank 1–3 / 5–6 / 8–9 各 lane 节点数 3 / 2 / 2
    for lane in ("L1", "L2", "L3"):
        assert len([c for c in commits.values()
                    if c["lane"] == lane and 1 <= c["rank"] <= 3]) == 3
        assert len([c for c in commits.values()
                    if c["lane"] == lane and 5 <= c["rank"] <= 6]) == 2
        assert len([c for c in commits.values()
                    if c["lane"] == lane and 8 <= c["rank"] <= 9]) == 2

    # c00 / d4 / e7 可换 lane；g00 为终点
    children = _children(normalized["commits"], normalized["links"])
    for hub in ("c00", "d4", "e7"):
        lanes = {commits[t]["lane"] for t in children[hub]}
        assert lanes == {"L1", "L2", "L3"}, (hub, lanes)
    assert "g00" not in children

    # 一条完整路线 11 个节点
    route = ["c00", "a1", "a2", "a3", "d4", "a5", "a6", "e7",
             "a8", "a9", "g00"]
    for a, b in zip(route, route[1:]):
        assert b in children[a], (a, b)
    assert len(route) == 11
    assert sum(1 for cid in route if commits[cid]["type"] == "boss") == 2

    # ---------------------------------------------------------- 反例
    bad = copy.deepcopy(data)
    bad["commits"][1]["id"] = "c00"
    expect_error(bad, "重复 id")

    bad = copy.deepcopy(data)
    bad["commits"][0]["type"] = "battle"
    bad["commits"][0]["level"] = "custom_01"
    expect_error(bad, "缺 start")

    bad = copy.deepcopy(data)
    bad["links"][0]["to"] = "a2"
    expect_error(bad, "path 跨 rank")

    bad = copy.deepcopy(data)
    bad["links"][-1] = {"from": "a2", "to": "c2", "kind": "rung"}
    expect_error(bad, "rung 跨 lane")

    bad = copy.deepcopy(data)
    bad["links"] = [l for l in bad["links"]
                    if not (l["from"] == "a9" and l["kind"] == "path")]
    expect_error(bad, "死路")

    bad = copy.deepcopy(data)
    for commit in bad["commits"]:
        if commit["id"] == "e7":
            commit["type"] = "event"
            commit["event"] = "choice"
            commit.pop("boss", None)
            commit.pop("buff_pool", None)
    expect_error(bad, "只有 1 个区 Boss")

    bad = copy.deepcopy(data)
    for commit in bad["commits"]:
        if commit["id"] == "a5":
            commit["type"] = "boss"
            commit["boss"] = "gc_core"
            commit["buff_pool"] = "runtime"
            commit.pop("level", None)
    expect_error(bad, "3 个区 Boss")

    bad = copy.deepcopy(data)
    bad["commits"][1]["rank"] = 11
    expect_error(bad, "rank 越界")

    bad = copy.deepcopy(data)
    a1 = next(c for c in bad["commits"] if c["id"] == "a1")
    a1.pop("reward", None)
    expect_error(bad, "reward 缺 payload")

    # placeholder 允许缺 payload
    placeholder = copy.deepcopy(data)
    a1 = next(c for c in placeholder["commits"] if c["id"] == "a1")
    a1["status"] = PLACEHOLDER
    a1.pop("reward", None)
    assert not validate_map(placeholder), validate_map(placeholder)

    # 读写
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "layer_runtime.json"
        save_map(data, path)
        loaded = load_map_file(path)
        assert loaded["id"] == data["id"]
        assert len(loaded["commits"]) == 25
        assert load_maps(Path(folder))[0]["id"] == data["id"]

        empty = Path(folder) / "empty"
        empty.mkdir()
        assert load_maps(empty) == []

        invalid = Path(folder) / "invalid.json"
        invalid.write_text('{"schema": 2}', encoding="utf-8")
        try:
            load_map_file(invalid)
        except MapError:
            pass
        else:
            raise AssertionError("非法地图应该抛 MapError")

    print("MAP SCHEMA OK")


if __name__ == "__main__":
    main()
