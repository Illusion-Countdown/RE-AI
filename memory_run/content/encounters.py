# -*- coding: utf-8 -*-
"""刷怪/遭遇数据接口（Owner: A）。

当前自定义关卡把每个敌人的位置直接写在 `nodes` 里；这个模块负责
把“关卡数据”转换成 Battle 构建用的节点列表。以后要做波次、分组、
随机刷怪时，只在这里扩展，不要把生成规则塞进 rooms.py。
"""


def encounter_nodes(level):
    """返回当前关卡的节点副本；自定义关卡目前一波打完。"""
    return [dict(n) for n in (level or {}).get("nodes", [])]


def encounter_edges(level):
    """返回当前关卡的引用边副本。"""
    return [tuple(e) for e in (level or {}).get("edges", [])]
