# -*- coding: utf-8 -*-
"""Git 地图 schema 与校验器回归。"""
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
    """设计规范 13.3 的第一层基准布局：21 个 commit。"""
    commits = [
        _commit("c00", "start", "L2", 0),
        _commit("a1", "battle", "L1", 1, level="custom_01"),
        _commit("b1", "event", "L2", 1, event="dirty_merge"),
        _commit("c1", "battle", "L3", 1, level="custom_01"),
        _commit("a2", "battle", "L1", 2, level="custom_01"),
        _commit("b2", "shop", "L2", 2, pool="runtime_shop"),
        _commit("c2", "event", "L3", 2, event="dirty_merge"),
        _commit("a3", "event", "L1", 3, event="dirty_merge"),
        _commit("b3", "battle", "L2", 3, level="custom_01"),
        _commit("c3", "punishment", "L3", 3),
        _commit("d4", "boss", "L2", 4, boss="gc_core", buff_pool="runtime"),
        _commit("a5", "battle", "L1", 5, level="custom_01"),
        _commit("b5", "event", "L2", 5, event="dirty_merge"),
        _commit("c5", "battle", "L3", 5, level="custom_01"),
        _commit("a6", "battle", "L1", 6, level="custom_01"),
        _commit("b6", "boss", "L2", 6, boss="gc_core", buff_pool="runtime"),
        _commit("c6", "shop", "L3", 6, pool="runtime_shop"),
        _commit("a7", "punishment", "L1", 7),
        _commit("b7", "event", "L2", 7, event="dirty_merge"),
        _commit("c7", "battle", "L3", 7, level="custom_01"),
        _commit("g00", "guardian", "L2", 8, boss="runtime_guardian",
                buff_pool="runtime"),
    ]

    def path(a, b):
        return {"from": a, "to": b, "kind": "path"}

    def rung(a, b):
        return {"from": a, "to": b, "kind": "rung"}

    links = [
        path("c00", "a1"), path("c00", "b1"), path("c00", "c1"),
        path("a1", "a2"), path("b1", "b2"), path("c1", "c2"),
        path("a2", "a3"), path("b2", "b3"), path("c2", "c3"),
        path("a3", "d4"), path("b3", "d4"), path("c3", "d4"),
        path("d4", "a5"), path("d4", "b5"), path("d4", "c5"),
        path("a5", "a6"), path("b5", "b6"), path("c5", "c6"),
        path("a6", "a7"), path("b6", "b7"), path("c6", "c7"),
        path("a7", "g00"), path("b7", "g00"), path("c7", "g00"),
        rung("a2", "b2"), rung("b2", "c2"),
        rung("a5", "b5"), rung("b6", "c6"),
    ]

    return {
        "schema": 1,
        "id": "layer_runtime",
        "layer": "runtime",
        "title": "运行时层",
        "start": "c00",
        "guardian": "g00",
        "lanes": ["L1", "L2", "L3"],
        "commits": commits,
        "links": links,
    }


def expect_error(data, label):
    errors = validate_map(data)
    assert errors, "%s 应该校验失败" % label


def main():
    data = layer_runtime()
    errors = validate_map(data)
    assert not errors, errors

    normalized = normalize_map(data)
    assert len(normalized["commits"]) == 21, len(normalized["commits"])
    assert normalized["schema"] == 1

    types = [c["type"] for c in normalized["commits"]]
    assert types.count("battle") == 8, types.count("battle")
    assert types.count("event") == 5, types.count("event")
    assert types.count("shop") == 2, types.count("shop")
    assert types.count("punishment") == 2, types.count("punishment")
    assert types.count("boss") == 2, types.count("boss")
    assert types.count("guardian") == 1

    # 重复 id
    bad = copy.deepcopy(data)
    bad["commits"][1]["id"] = "c00"
    expect_error(bad, "重复 id")

    # 缺 start
    bad = copy.deepcopy(data)
    bad["commits"][0]["type"] = "battle"
    bad["commits"][0]["level"] = "custom_01"
    expect_error(bad, "缺 start")

    # path 跨 rank
    bad = copy.deepcopy(data)
    bad["links"][0]["to"] = "a2"
    expect_error(bad, "path 跨 rank")

    # rung 连不相邻 lane
    bad = copy.deepcopy(data)
    bad["links"][-1] = {"from": "a2", "to": "c2", "kind": "rung"}
    expect_error(bad, "rung 跨 lane")

    # 死路：删除一个出边
    bad = copy.deepcopy(data)
    bad["links"] = [l for l in bad["links"]
                    if not (l["from"] == "a7" and l["kind"] == "path")]
    expect_error(bad, "死路")

    # 没有路线 Boss
    bad = copy.deepcopy(data)
    for commit in bad["commits"]:
        if commit["type"] == "boss":
            commit["type"] = "battle"
            commit["level"] = "custom_01"
            commit.pop("boss", None)
            commit.pop("buff_pool", None)
    expect_error(bad, "无路线 Boss")

    # 三个路线 Boss
    bad = copy.deepcopy(data)
    for cid in ("a7", "b7"):
        commit = next(c for c in bad["commits"] if c["id"] == cid)
        commit["type"] = "boss"
        commit["boss"] = "gc_core"
        commit["buff_pool"] = "runtime"
        commit.pop("event", None)
    expect_error(bad, "超过 2 个路线 Boss")

    # 非法 type
    bad = copy.deepcopy(data)
    bad["commits"][1]["type"] = "unknown"
    expect_error(bad, "非法 type")

    # 缺 buff_pool
    bad = copy.deepcopy(data)
    bad["commits"][10].pop("buff_pool")
    expect_error(bad, "Boss 缺 buff_pool")

    # 节点不可达
    bad = copy.deepcopy(data)
    bad["commits"].append(_commit("zz", "battle", "L1", 7,
                                  level="custom_01"))
    expect_error(bad, "孤立节点")

    # guardian 有出边
    bad = copy.deepcopy(data)
    bad["links"].append({"from": "g00", "to": "g00", "kind": "path"})
    expect_error(bad, "guardian 出边")

    # placeholder 允许缺 payload
    placeholder = copy.deepcopy(data)
    a1 = next(c for c in placeholder["commits"] if c["id"] == "a1")
    a1["status"] = PLACEHOLDER
    a1.pop("level", None)
    assert not validate_map(placeholder), validate_map(placeholder)

    # 读写
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "layer_runtime.json"
        save_map(data, path)
        loaded = load_map_file(path)
        assert loaded["id"] == data["id"]
        assert len(loaded["commits"]) == 21
        assert load_maps(Path(folder))[0]["id"] == data["id"]

        empty = Path(folder) / "empty"
        empty.mkdir()
        assert load_maps(empty) == []

        invalid = Path(folder) / "invalid.json"
        invalid.write_text('{"schema": 1}', encoding="utf-8")
        try:
            load_map_file(invalid)
        except MapError:
            pass
        else:
            raise AssertionError("非法地图应该抛 MapError")

    print("MAP SCHEMA OK")


if __name__ == "__main__":
    main()
