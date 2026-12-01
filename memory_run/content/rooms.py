# -*- coding: utf-8 -*-
"""自定义关卡入口。

旧 22 个固定房间已删除。当前所有房间都来自
`memory_run/content/levels/*.json`，由 `tools/level_editor.py` 编辑。
"""
from .level_schema import load_levels, new_level


def N(node_id, kind, p, name=None, hp=None, **kw):
    d = {"id": node_id, "kind": kind, "p": p, "name": name, "hp": hp}
    d.update(kw)
    return d


def E(a, b, kind="STRONG"):
    return (a, b, kind)


def _room(code, title, cn, zone, nodes, edges, danger=1, **kw):
    d = {"code": code, "title": title, "cn": cn, "zone": zone,
         "danger": danger, "nodes": nodes, "edges": edges}
    d.update(kw)
    return d


ROOMS = load_levels()
if not ROOMS:
    ROOMS = [new_level("custom_01", "CUSTOM // FIRST", "自定义 · 第一关")]
for _level in ROOMS:
    _level["custom"] = True

TUTORIALS = []
TUTORIAL_COUNT = 0
RUN_ROOMS = list(ROOMS)
ROOM_BY_CODE = {r["code"]: r for r in ROOMS}
