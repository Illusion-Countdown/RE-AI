# -*- coding: utf-8 -*-
"""关卡 JSON 的校验、归一化与读写。

关卡文件放在 ``memory_run/content/levels/*.json``，结构沿用房间数据：

    {
      "code": "custom_01",
      "title": "CUSTOM 01",
      "cn": "自定义关卡",
      "zone": 0,
      "danger": 1,
      "boss": false,
      "nodes": [{"id": "scope", "kind": "ROOT", "p": [0.5, 0.08],
                 "name": "SCOPE", "hp": 24, ...}],
      "edges": [["scope", "minion_1", "STRONG"]]
    }

``p`` 是相对 ``PLAY`` 的 0..1 归一化坐标。只保留 7 种敌人
（``KEEP_ENEMIES``）加 ``ROOT``。节点/关卡上的额外字段（``boss``、
``barrier``、``partner``、``extra_waves`` 等）在归一化时原样保留。

关卡级字段 ``type`` 决定这关怎么用：

- ``"battle"``（默认）：普通战斗关卡，必须有节点和 ROOT；
- ``"shop"``：商店关卡，复用现有商店，``nodes`` / ``edges`` 可以是空的，
  也不要求 ROOT；``pool`` 选商店池（可选，缺省沿用 ``card_pool()``），
  ``shards`` 是进入商店时的初始碎片（默认 0）；
- ``"event"``：名字预留给后续版本，当前校验会拒绝。

后续波次 ``extra_waves`` 每波还有 ``name`` / ``wait`` / ``spawn`` /
``entrances``：``wait`` 是清场后的等待秒数（>= 0.2，默认 1.5），
``spawn`` 是 ``batch`` / ``sequence`` / ``group``，``entrances`` 是
PLAY 归一化的出生口；缺省时运行时回退到节点 ``p``。

敌人默认 HP 以 ``memory_run/battle/constants.py`` 的 ``ENEMY_HP`` 为准
（旧版本里叫 ``DEFAULT_HP``，这里两个名字都认）。content 层按分层规则
不能静态 import battle，所以这里用 importlib 惰性读取，读不到时退回
本模块内置的同值表。
"""
import copy
import importlib
import json
from pathlib import Path

# ---------------------------------------------------------------- 常量
LEVEL_DIR = Path(__file__).resolve().parent / "levels"

ROOT_KIND = "ROOT"

# 只保留的 7 种敌人；顺序即编辑器里的 1-7 号键顺序。
KEEP_ENEMIES = (
    "MINION",
    "PYLON",
    "WARD",
    "CYCLER",
    "ALLOCATOR",
    "QUANTIZER",
    "GC_CORE",
)

VALID_KINDS = (ROOT_KIND,) + KEEP_ENEMIES
EDGE_TYPES = ("STRONG", "WEAK")

# 多波次字段（#137）：后续波次的刷新节拍与出生口。
WAVE_SPAWN_MODES = ("batch", "sequence", "group")
DEFAULT_WAVE_SPAWN = "batch"
DEFAULT_WAVE_WAIT = 1.5
MIN_WAVE_WAIT = 0.2

# 关卡类型：battle 是默认的战斗关，shop 是商店关；event 只预留名字。
DEFAULT_LEVEL_TYPE = "battle"
SUPPORTED_LEVEL_TYPES = ("battle", "shop")
LEVEL_TYPES = SUPPORTED_LEVEL_TYPES + ("event",)

DEFAULT_CODE = "custom_01"

# battle/constants.py 找不到时用的兜底值，与那边保持一致。
_FALLBACK_HP = {
    "MINION": 24,
    "PYLON": 80,
    "WARD": 100,
    "CYCLER": 50,
    "ALLOCATOR": 70,
    "QUANTIZER": 100,
    "GC_CORE": 600,
}

_HP_TABLE_NAMES = ("ENEMY_HP", "DEFAULT_HP", "NODE_HP")
_HP_CACHE = None


class LevelError(ValueError):
    """关卡数据或关卡文件不合法。"""


# ---------------------------------------------------------------- 工具
def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else float(v))


def _is_point(p):
    return (isinstance(p, (list, tuple)) and len(p) == 2
            and _is_number(p[0]) and _is_number(p[1])
            and 0.0 <= float(p[0]) <= 1.0
            and 0.0 <= float(p[1]) <= 1.0)


def _level_type(value):
    """把 ``type`` 归一到小写；缺省返回 battle；非法值返回 None。

    ``"event"`` 会原样返回：名字已预留，但校验层目前仍会拒绝。
    """
    if value is None:
        return DEFAULT_LEVEL_TYPE
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    if not text:
        return DEFAULT_LEVEL_TYPE
    if text in LEVEL_TYPES:
        return text
    return None


def _wave_default_name(index):
    """``extra_waves[index]`` 在游戏里是第 index+2 波（第 1 波是关卡本体）。"""
    return "WAVE %d" % (index + 2)


def _hp_table():
    """惰性读取 battle.constants 的敌人 HP 表（名字兼容新旧版本）。"""
    global _HP_CACHE
    if _HP_CACHE is not None:
        return _HP_CACHE
    table = dict(_FALLBACK_HP)
    try:
        mod = importlib.import_module("memory_run.battle.constants")
    except Exception:          # pygame 没装 / 导入失败也不影响编辑与校验
        mod = None
    if mod is not None:
        for name in _HP_TABLE_NAMES:
            found = getattr(mod, name, None)
            if isinstance(found, dict):
                table.update({str(k).upper(): v for k, v in found.items()
                              if _is_number(v) and v > 0})
                break
    _HP_CACHE = table
    return table


def node_hp(kind):
    """返回某类节点的默认 HP；ROOT 返回 0（它本身不可被击杀）。"""
    kind = str(kind).upper()
    if kind == ROOT_KIND:
        return 0
    table = _hp_table()
    if kind in table:
        return int(table[kind])
    raise ValueError("未知节点类型: %r" % (kind,))


def _default_name(kind, index):
    if kind == ROOT_KIND:
        return "SCOPE" if index == 0 else "SCOPE.%02d" % (index + 1)
    return "%s.%02d" % (kind, index + 1)


def _safe_filename(code):
    text = str(code).strip()
    cleaned = "".join(ch if (ch.isalnum() or ch in "_-") else "_"
                      for ch in text).strip("_")
    return cleaned or "level"


def level_path(code):
    """``<LEVEL_DIR>/<code>.json``；code 里不安全的字符会被替换。"""
    return LEVEL_DIR / (_safe_filename(code) + ".json")


# ---------------------------------------------------------------- 校验
def validate_level(data):
    """校验关卡数据。

    返回错误信息列表；空列表表示合法。不抛异常，方便编辑器把原因
    直接显示在状态栏。
    """
    errors = []

    if not isinstance(data, dict):
        return ["关卡必须是 JSON 对象（dict）"]

    code = data.get("code")
    if not isinstance(code, str) or not code.strip():
        errors.append("code 必须是非空字符串")

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("title 必须是非空字符串")

    if "boss" in data and not isinstance(data.get("boss"), bool):
        errors.append("boss 必须是布尔值")

    # ------------------------------------------------------------ 类型 / 商店字段
    level_type = _level_type(data.get("type"))
    if level_type is None:
        errors.append("type 非法: %r（允许 battle / shop）"
                      % (data.get("type"),))
        level_type = DEFAULT_LEVEL_TYPE
    elif level_type == "event":
        errors.append("type 'event' 暂未支持（字段已预留，等后续版本）")
    is_shop = level_type == "shop"

    pool = data.get("pool")
    if pool is not None and (not isinstance(pool, str) or not pool.strip()):
        errors.append("pool 必须是非空字符串")

    shards = data.get("shards", 0)
    if shards is None:
        shards = 0
    if (not _is_number(shards) or float(shards) < 0
            or not float(shards).is_integer()):
        errors.append("shards 必须是 >=0 的整数")

    # ------------------------------------------------------------ 节点
    nodes = data.get("nodes")
    ids = {}
    if nodes is None and is_shop:
        nodes = []
    if not isinstance(nodes, list):
        errors.append("nodes 必须是数组")
        nodes = []
    elif not nodes and not is_shop:
        errors.append("nodes 必须是非空数组")
    else:
        for i, spec in enumerate(nodes):
            where = "nodes[%d]" % i
            if not isinstance(spec, dict):
                errors.append("%s 必须是对象" % where)
                continue

            nid = spec.get("id")
            if not isinstance(nid, str) or not nid.strip():
                errors.append("%s.id 必须是非空字符串" % where)
            elif nid in ids:
                errors.append("节点 id 重复: %s" % nid)
            else:
                ids[nid] = i

            kind = spec.get("kind")
            if kind not in VALID_KINDS:
                errors.append("%s.kind 非法: %r（允许 %s）"
                              % (where, kind, ", ".join(VALID_KINDS)))

            if not _is_point(spec.get("p")):
                errors.append("%s.p 必须是两个 0..1 之间的数字" % where)

            hp = spec.get("hp")
            if hp is not None and (not _is_number(hp) or hp <= 0):
                errors.append("%s.hp 必须是正数" % where)

        if not is_shop and not any(
                isinstance(s, dict) and s.get("kind") == ROOT_KIND
                for s in nodes):
            errors.append("至少需要一个 ROOT 节点")

    # ------------------------------------------------------------ 边
    edges = data.get("edges", [])
    if not isinstance(edges, list):
        errors.append("edges 必须是数组")
        edges = []

    seen = set()
    for i, edge in enumerate(edges):
        where = "edges[%d]" % i

        if isinstance(edge, dict):
            a, b, kind = edge.get("a"), edge.get("b"), edge.get("kind")
        elif isinstance(edge, (list, tuple)) and len(edge) >= 3:
            a, b, kind = edge[0], edge[1], edge[2]
        else:
            errors.append("%s 必须是 [起点, 终点, 类型]" % where)
            continue

        if not isinstance(a, str) or not isinstance(b, str):
            errors.append("%s 的端点必须是节点 id 字符串" % where)
        elif a not in ids or b not in ids:
            missing = [x for x in (a, b) if x not in ids]
            errors.append("%s 的端点不存在: %s" % (where, ", ".join(missing)))
        else:
            if a == b:
                errors.append("%s 不能是自环（%s）" % (where, a))
            key = (a, b)
            if key in seen:
                errors.append("%s 是重复边（%s -> %s）" % (where, a, b))
            seen.add(key)

        ekind = kind.upper() if isinstance(kind, str) else kind
        if ekind not in EDGE_TYPES:
            errors.append("%s.kind 必须是 STRONG 或 WEAK（当前 %r）"
                          % (where, kind))

    # ------------------------------------------------------------ 后续波次
    waves = data.get("extra_waves", [])
    if not isinstance(waves, list):
        errors.append("extra_waves 必须是数组")
        waves = []
    elif is_shop and waves:
        errors.append("商店关卡不支持 extra_waves")
    for wi, wave in enumerate(waves):
        where = "extra_waves[%d]" % wi
        if not isinstance(wave, dict):
            errors.append("%s 必须是对象" % where)
            continue

        wname = wave.get("name")
        if wname is not None and (not isinstance(wname, str) or not wname.strip()):
            errors.append("%s.name 必须是非空字符串" % where)

        wwait = wave.get("wait")
        if wwait is not None and (not _is_number(wwait)
                                  or float(wwait) < MIN_WAVE_WAIT):
            errors.append("%s.wait 必须是 >= %.1f 的数字"
                          % (where, MIN_WAVE_WAIT))

        wspawn = wave.get("spawn")
        if wspawn is not None and (
                not isinstance(wspawn, str)
                or wspawn.strip().lower() not in WAVE_SPAWN_MODES):
            errors.append("%s.spawn 必须是 %s 之一"
                          % (where, " / ".join(WAVE_SPAWN_MODES)))

        wentr = wave.get("entrances")
        if wentr is not None:
            if not isinstance(wentr, list):
                errors.append("%s.entrances 必须是数组" % where)
            else:
                for ei, pt in enumerate(wentr):
                    if not _is_point(pt):
                        errors.append("%s.entrances[%d] 必须是 0..1 坐标"
                                      % (where, ei))

        wnodes = wave.get("nodes")
        wids = set()
        if not isinstance(wnodes, list) or not wnodes:
            errors.append("%s.nodes 必须是非空数组" % where)
        else:
            for ni, spec in enumerate(wnodes):
                nw = "%s.nodes[%d]" % (where, ni)
                if not isinstance(spec, dict):
                    errors.append("%s 必须是对象" % nw)
                    continue
                nid = spec.get("id")
                if not isinstance(nid, str) or not nid.strip():
                    errors.append("%s.id 必须是非空字符串" % nw)
                elif nid in wids:
                    errors.append("%s.id 重复: %s" % (nw, nid))
                else:
                    wids.add(nid)
                kind = spec.get("kind")
                if kind not in VALID_KINDS:
                    errors.append("%s.kind 非法: %r" % (nw, kind))
                if not _is_point(spec.get("p")):
                    errors.append("%s.p 必须是两个 0..1 之间的数字" % nw)
        wedges = wave.get("edges", [])
        if not isinstance(wedges, list):
            errors.append("%s.edges 必须是数组" % where)
            continue
        wseen = set()
        for ei, edge in enumerate(wedges):
            ew = "%s.edges[%d]" % (where, ei)
            if isinstance(edge, dict):
                a, b, kind = edge.get("a"), edge.get("b"), edge.get("kind")
            elif isinstance(edge, (list, tuple)) and len(edge) >= 3:
                a, b, kind = edge[0], edge[1], edge[2]
            else:
                errors.append("%s 必须是 [起点, 终点, 类型]" % ew)
                continue
            if not isinstance(a, str) or not isinstance(b, str):
                errors.append("%s 的端点必须是节点 id 字符串" % ew)
                continue
            if a not in wids or b not in wids:
                errors.append("%s 的端点不存在" % ew)
                continue
            if a == b:
                errors.append("%s 不能是自环" % ew)
            if (a, b) in wseen:
                errors.append("%s 是重复边" % ew)
            wseen.add((a, b))
            ekind = kind.upper() if isinstance(kind, str) else kind
            if ekind not in EDGE_TYPES:
                errors.append("%s.kind 必须是 STRONG 或 WEAK" % ew)

    return errors


# ---------------------------------------------------------------- 归一化
def normalize_level(data):
    """把关卡整理成统一形状，同时保留所有额外字段。

    会补齐 code/title/cn/zone/danger/boss/type/shards，把节点 ``p`` 变成
    ``[x, y]`` 浮点、边变成 ``[a, b, "STRONG"]``，并给缺 HP 的敌人
    填上 ``node_hp(kind)``。非法输入是 ``validate_level`` 的职责，这里
    只做尽力而为的修补（如坐标越界会被夹回 0..1）。
    """
    if not isinstance(data, dict):
        raise LevelError("关卡必须是 JSON 对象（dict）")

    out = copy.deepcopy(data)

    code = str(out.get("code") or "").strip() or DEFAULT_CODE
    title = str(out.get("title") or "").strip() or code.upper()
    cn = str(out.get("cn") or "").strip() or title

    out["code"] = code
    out["title"] = title
    out["cn"] = cn

    zone = out.get("zone", 0)
    out["zone"] = int(zone) if _is_number(zone) else 0
    danger = out.get("danger", 1)
    out["danger"] = int(danger) if _is_number(danger) else 1
    out["boss"] = bool(out.get("boss", False))

    level_type = _level_type(out.get("type"))
    if level_type is None or level_type == "event":
        level_type = DEFAULT_LEVEL_TYPE
    out["type"] = level_type

    pool = out.get("pool")
    if isinstance(pool, str) and pool.strip():
        out["pool"] = pool.strip()
    else:
        out.pop("pool", None)

    shards = out.get("shards", 0)
    if (_is_number(shards) and float(shards) >= 0
            and float(shards).is_integer()):
        out["shards"] = int(shards)
    else:
        out["shards"] = 0

    # ------------------------------------------------------------ 节点
    nodes = []
    raw_nodes = out.get("nodes")
    for i, spec in enumerate(raw_nodes if isinstance(raw_nodes, list) else []):
        if not isinstance(spec, dict):
            continue
        node = copy.deepcopy(spec)

        kind = str(node.get("kind") or "").strip().upper()
        node["kind"] = kind

        nid = str(node.get("id") or "").strip() or "node_%d" % (i + 1)
        node["id"] = nid

        p = node.get("p")
        if _is_point(p):
            node["p"] = [float(p[0]), float(p[1])]
        else:
            node["p"] = [0.5, 0.5]

        name = node.get("name")
        if not isinstance(name, str) or not name.strip():
            node["name"] = _default_name(kind, i)

        hp = node.get("hp")
        if _is_number(hp) and hp > 0:
            node["hp"] = int(hp) if float(hp).is_integer() else float(hp)
        elif kind in KEEP_ENEMIES:
            node["hp"] = node_hp(kind)
        else:
            node.pop("hp", None)

        nodes.append(node)
    out["nodes"] = nodes

    # ------------------------------------------------------------ 边
    edges = []
    raw_edges = out.get("edges")
    for edge in (raw_edges if isinstance(raw_edges, list) else []):
        if isinstance(edge, dict):
            a, b, kind = edge.get("a"), edge.get("b"), edge.get("kind")
        elif isinstance(edge, (list, tuple)) and len(edge) >= 3:
            a, b, kind = edge[0], edge[1], edge[2]
        else:
            continue
        if not isinstance(a, str) or not isinstance(b, str):
            continue
        ekind = kind.upper() if isinstance(kind, str) else ""
        if ekind not in EDGE_TYPES:
            ekind = "STRONG"
        edges.append([a, b, ekind])
    out["edges"] = edges

    # ------------------------------------------------------------ 后续波次
    waves = []
    raw_waves = out.get("extra_waves")
    for wi, wave in enumerate(raw_waves if isinstance(raw_waves, list) else []):
        if not isinstance(wave, dict):
            continue
        wout = copy.deepcopy(wave)
        wout["name"] = (str(wout.get("name") or "").strip()
                        or _wave_default_name(wi))

        wwait = wout.get("wait", DEFAULT_WAVE_WAIT)
        if not _is_number(wwait) or float(wwait) < MIN_WAVE_WAIT:
            wwait = DEFAULT_WAVE_WAIT
        wout["wait"] = (int(wwait) if float(wwait).is_integer()
                        else float(wwait))

        wspawn = wout.get("spawn", DEFAULT_WAVE_SPAWN)
        if (not isinstance(wspawn, str)
                or wspawn.strip().lower() not in WAVE_SPAWN_MODES):
            wspawn = DEFAULT_WAVE_SPAWN
        else:
            wspawn = wspawn.strip().lower()
        wout["spawn"] = wspawn

        raw_entr = wout.get("entrances")
        if isinstance(raw_entr, list):
            entr = [[float(pt[0]), float(pt[1])]
                    for pt in raw_entr if _is_point(pt)]
            if entr:
                wout["entrances"] = entr
            else:
                wout.pop("entrances", None)
        else:
            wout.pop("entrances", None)

        wnodes = []
        raw_wnodes = wave.get("nodes")
        for i, spec in enumerate(raw_wnodes if isinstance(raw_wnodes, list) else []):
            if not isinstance(spec, dict):
                continue
            node = copy.deepcopy(spec)
            kind = str(node.get("kind") or "").strip().upper()
            node["kind"] = kind
            node["id"] = str(node.get("id") or "").strip() or "wave%d_%d" % (wi + 1, i + 1)
            p = node.get("p")
            node["p"] = ([float(p[0]), float(p[1])] if _is_point(p)
                         else [0.5, 0.5])
            if not isinstance(node.get("name"), str) or not node["name"].strip():
                node["name"] = _default_name(kind, i)
            hp = node.get("hp")
            if _is_number(hp) and hp > 0:
                node["hp"] = int(hp) if float(hp).is_integer() else float(hp)
            elif kind in KEEP_ENEMIES:
                node["hp"] = node_hp(kind)
            wnodes.append(node)
        wout["nodes"] = wnodes
        wedges = []
        for edge in (wave.get("edges") if isinstance(wave.get("edges"), list) else []):
            if isinstance(edge, dict):
                a, b, kind = edge.get("a"), edge.get("b"), edge.get("kind")
            elif isinstance(edge, (list, tuple)) and len(edge) >= 3:
                a, b, kind = edge[0], edge[1], edge[2]
            else:
                continue
            if not isinstance(a, str) or not isinstance(b, str):
                continue
            ekind = kind.upper() if isinstance(kind, str) else ""
            if ekind not in EDGE_TYPES:
                ekind = "STRONG"
            wedges.append([a, b, ekind])
        wout["edges"] = wedges
        waves.append(wout)
    out["extra_waves"] = waves

    return out


# ---------------------------------------------------------------- 新建
def new_level(code=DEFAULT_CODE, title=None, cn=None, zone=0, danger=1,
              boss=False, type=DEFAULT_LEVEL_TYPE, pool=None, shards=0,
              **extra):
    """新建一张空白关卡。

    默认是只含 ROOT 的战斗关卡；``type="shop"`` 时建商店关卡，不生成
    节点/边，并写入 ``pool`` / ``shards``。``extra`` 里的关卡级字段
    （如 intro/hint/tips）会一并保留。
    """
    code = str(code or DEFAULT_CODE).strip() or DEFAULT_CODE
    title = str(title or "").strip() or code.upper()
    cn = str(cn or "").strip() or title

    level_type = _level_type(type) or DEFAULT_LEVEL_TYPE
    if level_type == "event":
        level_type = DEFAULT_LEVEL_TYPE

    out = copy.deepcopy(extra)
    out.update({
        "code": code,
        "title": title,
        "cn": cn,
        "zone": int(zone) if _is_number(zone) else 0,
        "danger": int(danger) if _is_number(danger) else 1,
        "boss": bool(boss),
        "type": level_type,
        "shards": int(shards) if (_is_number(shards) and float(shards) >= 0
                                  and float(shards).is_integer()) else 0,
        "nodes": [],
        "edges": [],
        "extra_waves": [],
    })
    if isinstance(pool, str) and pool.strip():
        out["pool"] = pool.strip()
    if level_type == "battle":
        out["nodes"] = [{
            "id": "scope",
            "kind": ROOT_KIND,
            "p": [0.5, 0.08],
            "name": "SCOPE",
        }]
    return out


# ---------------------------------------------------------------- 读写
def load_level_file(path):
    """读取并校验单个关卡文件，返回归一化后的 data。"""
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise LevelError("%s: 读取失败: %s" % (path.name, exc))

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LevelError("%s: JSON 解析失败: %s" % (path.name, exc))

    errors = validate_level(data)
    if errors:
        raise LevelError("%s: %s" % (path.name, "；".join(errors)))
    return normalize_level(data)


def load_levels(dir=None):
    """读取目录下全部 ``*.json``，返回按 code 排序的关卡列表。

    任意一个文件不合法都会抛 :class:`LevelError`；只想跳过坏文件时，
    请自己遍历目录并逐文件调用 :func:`load_level_file`。
    """
    folder = Path(dir) if dir is not None else LEVEL_DIR
    if not folder.is_dir():
        raise LevelError("关卡目录不存在: %s" % folder)

    levels = []
    for path in sorted(folder.glob("*.json")):
        levels.append(load_level_file(path))
    levels.sort(key=lambda lv: str(lv.get("code", "")))
    return levels


def save_level(level, path=None):
    """校验后把关卡写入 JSON；校验失败抛 :class:`LevelError` 且不落盘。

    ``path`` 省略时写到 ``LEVEL_DIR/<code>.json``。
    """
    errors = validate_level(level)
    if errors:
        raise LevelError("；".join(errors))

    data = normalize_level(level)
    target = Path(path) if path is not None else level_path(data["code"])
    target.parent.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp = target.with_name(target.name + ".tmp")
    try:
        tmp.write_text(payload, encoding="utf-8")
        tmp.replace(target)
    except OSError as exc:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise LevelError("写入失败: %s: %s" % (target, exc))
    return target
