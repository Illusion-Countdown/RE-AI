# -*- coding: utf-8 -*-
"""正式游戏入口：第一层简报 + 进入 Git 地图。

画面沿用标题界面的语言：深蓝底、青色网格、引用图背景、硬边面板、
等宽小标签；节点配色与地图预览一致（战斗红 / 事件蓝 / 商店金 /
奖励绿 / Boss 品红 / 守卫紫）。

地图优先读 ``memory_run/content/maps/*.json``；在 #130 的骨架数据落地
之前，用 :func:`default_layer_map` 的占位骨架兜底，保证入口随时可进。
"""
import math
import os

import pygame

from memory_run.const import (
    W, H, BG, CYAN, DIM, DIM2, WHITE, AMBER, GREEN, RED, PURPLE, MAGENTA,
    BLUE, dim, glow, with_alpha, blit_text,
)
from memory_run.content import GIRL_BY_ID, GIRLS, DEFAULT_GIRL_ID
from memory_run.content.map_schema import (
    MapError, load_maps, normalize_map, validate_map,
)
from memory_run.ui import layout as L
from memory_run.ui.render import draw_girl
from memory_run.ui.screens import button, draw_title_bg

NODE_COLOR = {
    "start": CYAN,
    "battle": RED,
    "event": BLUE,
    "shop": AMBER,
    "reward": GREEN,
    "boss": MAGENTA,
    "guardian": PURPLE,
    "punishment": AMBER,
}

NODE_CN = {
    "start": "起点",
    "battle": "战斗",
    "event": "事件",
    "shop": "商店",
    "reward": "奖励",
    "boss": "区 Boss",
    "guardian": "守卫",
}

# W3 对话立绘（main 的 images/portraits）：入口作为主视觉，缺图时退回 W1 桌宠。
_ASSET_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets", "portraits")
_PORTRAIT_RAW = {}
_PORTRAIT_SCALED = {}


# ---------------------------------------------------------------- 兜底骨架
def _commit(cid, ctype, lane, rank, **extra):
    item = {"id": cid, "type": ctype, "lane": lane, "rank": rank}
    item.update(extra)
    return item


def default_layer_map():
    """1.20 第一层占位骨架：25 commit / 30 path / 3 rung。

    与 #128 的固定骨架一致；事件 / 商店 / 奖励先标 ``placeholder``，
    等 #130 的数据落盘后由 :func:`load_entry_map` 自动替换。
    """
    placeholder = {"status": "placeholder"}
    commits = [
        _commit("c00", "start", "L3", 0),
        _commit("a1", "reward", "L1", 1, **placeholder),
        _commit("b1", "battle", "L2", 1, level="custom_01"),
        _commit("c1", "event", "L3", 1, **placeholder),
        _commit("a2", "shop", "L1", 2, **placeholder),
        _commit("b2", "event", "L2", 2, **placeholder),
        _commit("c2", "battle", "L3", 2, level="custom_01"),
        _commit("a3", "event", "L1", 3, **placeholder),
        _commit("b3", "shop", "L2", 3, **placeholder),
        _commit("c3", "reward", "L3", 3, **placeholder),
        _commit("d4", "boss", "L2", 4, boss="gc_core",
                buff_pool="runtime"),
        _commit("a5", "battle", "L1", 5, level="custom_01"),
        _commit("b5", "shop", "L2", 5, **placeholder),
        _commit("c5", "event", "L3", 5, **placeholder),
        _commit("a6", "reward", "L1", 6, **placeholder),
        _commit("b6", "battle", "L2", 6, level="custom_01"),
        _commit("c6", "shop", "L3", 6, **placeholder),
        _commit("e7", "boss", "L2", 7, boss="auditor",
                buff_pool="runtime"),
        _commit("a8", "reward", "L1", 8, **placeholder),
        _commit("b8", "event", "L2", 8, **placeholder),
        _commit("c8", "shop", "L3", 8, **placeholder),
        _commit("a9", "battle", "L1", 9, level="custom_01"),
        _commit("b9", "shop", "L2", 9, **placeholder),
        _commit("c9", "event", "L3", 9, **placeholder),
        _commit("g00", "guardian", "L2", 10, boss="runtime_layer_boss",
                buff_pool="runtime"),
    ]

    def path(a, b):
        return {"from": a, "to": b, "kind": "path"}

    links = [
        # 起点散开
        path("c00", "a1"), path("c00", "b1"), path("c00", "c1"),
        # 第一段
        path("a1", "a2"), path("b1", "b2"), path("c1", "c2"),
        path("a2", "a3"), path("b2", "b3"), path("c2", "c3"),
        # BOSS-A 闸门
        path("a3", "d4"), path("b3", "d4"), path("c3", "d4"),
        # 第二段
        path("d4", "a5"), path("d4", "b5"), path("d4", "c5"),
        path("a5", "a6"), path("b5", "b6"), path("c5", "c6"),
        # BOSS-B 闸门
        path("a6", "e7"), path("b6", "e7"), path("c6", "e7"),
        # 第三段
        path("e7", "a8"), path("e7", "b8"), path("e7", "c8"),
        path("a8", "a9"), path("b8", "b9"), path("c8", "c9"),
        # 守卫收束
        path("a9", "g00"), path("b9", "g00"), path("c9", "g00"),
        # rung：相邻 lane、同 rank
        {"from": "a2", "to": "b2", "kind": "rung"},
        {"from": "b5", "to": "c5", "kind": "rung"},
        {"from": "b8", "to": "c8", "kind": "rung"},
    ]

    return {
        "schema": 2,
        "id": "layer_runtime",
        "layer": "runtime",
        "title": "运行时层",
        "start": "c00",
        "guardian": "g00",
        "lanes": ["L1", "L2", "L3"],
        "commits": commits,
        "links": links,
    }


def load_entry_map():
    """返回 (地图数据, 是否为占位骨架)。"""
    try:
        maps = load_maps()
    except MapError:
        maps = []
    for data in maps:
        if data.get("layer") == "runtime":
            return data, False
    if maps:
        return maps[0], False
    data = default_layer_map()
    errors = validate_map(data)
    if errors:                       # 兜底骨架不该失败；失败也要能进
        raise MapError("；".join(errors))
    return normalize_map(data), True


def _portrait_raw(gid):
    if gid in _PORTRAIT_RAW:
        return _PORTRAIT_RAW[gid]
    surf = None
    for name in ("%s_neutral@2x.png" % gid, "%s_neutral.png" % gid):
        path = os.path.join(_ASSET_DIR, name)
        if not os.path.exists(path):
            continue
        try:
            surf = pygame.image.load(path).convert_alpha()
        except Exception:
            surf = None
        if surf is not None:
            break
    _PORTRAIT_RAW[gid] = surf
    return surf


def _portrait(gid, height):
    key = (gid, int(height))
    hit = _PORTRAIT_SCALED.get(key)
    if hit is not None:
        return hit
    img = _portrait_raw(gid)
    if img is None:
        return None
    w = max(1, int(round(height * img.get_width() / max(1, img.get_height()))))
    try:
        surf = pygame.transform.smoothscale(img, (w, int(height)))
    except Exception:
        surf = pygame.transform.scale(img, (w, int(height)))
    _PORTRAIT_SCALED[key] = surf
    return surf


# ---------------------------------------------------------------- 入口界面
def _divider(screen, x0, x1, y, color=CYAN):
    c = dim(color, 0.28)
    pygame.draw.line(screen, c, (x0, y), (x1, y), 1)
    for x in range(x0, x1, 12):
        pygame.draw.line(screen, c, (x, y), (x + 4, y), 1)


def _stat_chip(screen, rect, value, label, color):
    pygame.draw.rect(screen, (9, 13, 20), rect, border_radius=6)
    pygame.draw.rect(screen, dim(color, 0.55), rect, 1, border_radius=6)
    blit_text(screen, str(value), (rect.x + L.sx(20), rect.centery),
              L.ss(30), WHITE, bold=True, mono=True, anchor="midleft")
    blit_text(screen, label, (rect.right - L.sx(18), rect.centery),
              L.ss(12), dim(color, 0.9), mono=True, anchor="midright")


def _draw_route(screen, rect, layer, t, placeholder=False):
    """把 25 节点骨架画成缩略路线图。"""
    panel_fill = (7, 10, 15)
    pygame.draw.rect(screen, panel_fill, rect, border_radius=8)
    pygame.draw.rect(screen, dim(CYAN, 0.22), rect, 1, border_radius=8)
    # 四角括号
    for (cx, cy, dx, dy) in ((rect.x, rect.y, 1, 1),
                             (rect.right, rect.y, -1, 1),
                             (rect.x, rect.bottom, 1, -1),
                             (rect.right, rect.bottom, -1, -1)):
        pygame.draw.line(screen, dim(CYAN, 0.7), (cx, cy),
                         (cx + dx * L.sx(18), cy), 2)
        pygame.draw.line(screen, dim(CYAN, 0.7), (cx, cy),
                         (cx, cy + dy * L.sy(18)), 2)

    blit_text(screen, "ROUTE // LAYER 01", (rect.x + L.sx(22), rect.y + L.sy(16)),
              L.ss(12), CYAN, mono=True)
    blit_text(screen, "25 COMMITS · 3 LANES", (rect.right - L.sx(22),
                                              rect.y + L.sy(16)),
              L.ss(11), DIM2, mono=True, anchor="topright")
    if placeholder:
        blit_text(screen, "CONTENT // PLACEHOLDER",
                  (rect.right - L.sx(22), rect.y + L.sy(36)), L.ss(10),
                  dim(AMBER, 0.85), mono=True, anchor="topright")

    commits = layer.get("commits", [])
    links = layer.get("links", [])
    lanes = layer.get("lanes") or ["L1", "L2", "L3"]
    by_id = {c["id"]: c for c in commits}
    if not by_id:
        return

    ranks = [int(c.get("rank", 0)) for c in commits]
    rmin, rmax = min(ranks), max(ranks)
    span = max(1, rmax - rmin)

    top = rect.y + L.sy(66)
    bottom = rect.bottom - L.sy(86)
    left = rect.x + L.sx(58)
    right = rect.right - L.sx(34)

    def node_pos(c):
        rank = (int(c.get("rank", 0)) - rmin) / float(span)
        try:
            lane_i = lanes.index(c.get("lane"))
        except ValueError:
            lane_i = 1
        lf = (lane_i + 1) / float(len(lanes) + 1)
        return (left + rank * (right - left), top + lf * (bottom - top))

    pos = {c["id"]: node_pos(c) for c in commits}

    # rank 网格
    for rank in range(rmin, rmax + 1):
        x = left + (rank - rmin) / float(span) * (right - left)
        pygame.draw.line(screen, (14, 20, 29), (x, top - L.sy(10)),
                         (x, bottom + L.sy(10)), 1)
    # lane 标签
    for i, lane in enumerate(lanes):
        lf = (i + 1) / float(len(lanes) + 1)
        y = top + lf * (bottom - top)
        blit_text(screen, lane, (rect.x + L.sx(18), y), L.ss(11), DIM2,
                  mono=True, anchor="midleft")

    # 边
    for link in links:
        a = pos.get(link.get("from"))
        b = pos.get(link.get("to"))
        if not a or not b:
            continue
        if link.get("kind") == "rung":
            _dashed(screen, dim(CYAN, 0.55), a, b, dash=5, gap=5)

    for link in links:
        a = pos.get(link.get("from"))
        b = pos.get(link.get("to"))
        if not a or not b:
            continue
        if link.get("kind") != "rung":
            pygame.draw.line(screen, dim(CYAN, 0.30), a, b, 1)

    # 节点
    for c in commits:
        x, y = pos[c["id"]]
        color = NODE_COLOR.get(c.get("type"), DIM)
        is_hub = c.get("type") in ("start", "boss", "guardian")
        r = L.sx(7 if not is_hub else 9)
        if c.get("id") == layer.get("start"):
            p = 0.5 + 0.5 * math.sin(t * 2.2)
            glow(screen, x, y, L.sx(20) + p * L.sx(8), color, 0.16)
            pygame.draw.circle(screen, with_alpha(color, 70), (int(x), int(y)),
                               int(r + L.sx(5) + p * 3), 1)
        pygame.draw.circle(screen, dim(color, 0.32), (int(x), int(y)), int(r))
        pygame.draw.circle(screen, color, (int(x), int(y)), int(r), 1)
        if is_hub:
            pygame.draw.circle(screen, dim(color, 0.55), (int(x), int(y)),
                               max(1, int(r - L.sx(3))))

    # 图例
    legend = ["battle", "event", "shop", "reward", "boss", "guardian"]
    ly = rect.bottom - L.sy(46)
    step = (rect.w - L.sx(44)) / float(len(legend))
    for i, key in enumerate(legend):
        col = NODE_COLOR[key]
        cx = rect.x + L.sx(22) + i * step
        pygame.draw.circle(screen, col, (int(cx), ly), L.ss(4), 1)
        blit_text(screen, NODE_CN[key], (cx + L.sx(11), ly), L.ss(11), DIM,
                  anchor="midleft")


def _dashed(screen, color, a, b, dash=6, gap=6, width=1):
    ax, ay = a
    bx, by = b
    total = math.hypot(bx - ax, by - ay)
    if total < 1e-3:
        return
    ux, uy = (bx - ax) / total, (by - ay) / total
    d = 0.0
    while d < total:
        e = min(d + dash, total)
        pygame.draw.line(screen, color, (ax + ux * d, ay + uy * d),
                         (ax + ux * e, ay + uy * e), width)
        d = e + gap


def _boot_log(screen, x, y, placeholder):
    lines = [
        "> mount layer_runtime ........ ok",
        "> vision 3   gop 3/9   lanes 3",
        "> worldseed: 由本局 RunState 决定",
    ]
    if placeholder:
        lines.append("> content: placeholder (战斗接 custom_01)")
    for i, line in enumerate(lines):
        blit_text(screen, line, (x, y + i * L.sy(22)), L.ss(12), DIM2,
                  mono=True)


def draw_entry(screen, t, girl_id=DEFAULT_GIRL_ID, layer=None,
               placeholder=False):
    """正式游戏入口（第一层简报）。返回可点击区域。

    坐标沿用 screens.py 的 1920×1080 设计基准，由 ``layout`` 换算到 2K。
    """
    girl = GIRL_BY_ID.get(girl_id, GIRLS[0])
    if not isinstance(layer, dict):
        layer = {}
    draw_title_bg(screen, t)
    # 左侧压暗，保证文字可读
    shade = pygame.Surface((int(W * 0.60), H), pygame.SRCALPHA)
    shade.fill((5, 7, 11, 120))
    screen.blit(shade, (0, 0))

    x0 = L.sx(108)
    blit_text(screen, "DANGLING // RUN", (x0, L.sy(70)), L.ss(15), CYAN,
              mono=True)
    blit_text(screen, "CAMPAIGN // LAYER 01", (x0, L.sy(93)), L.ss(12), DIM2,
              mono=True)
    blit_text(screen, "第一层", (x0 - L.sx(4), L.sy(112)), L.ss(84), WHITE,
              bold=True, shadow=4)
    blit_text(screen, "运行时层", (x0, L.sy(216)), L.ss(34), CYAN, bold=True)
    blit_text(screen, "RUNTIME LAYER", (x0 + L.sx(2), L.sy(266)), L.ss(13),
              DIM2, mono=True)

    _divider(screen, x0, x0 + L.sx(560), L.sy(300))
    blit_text(screen, "无人引用即消失。这一章只回答：谁还引用你？",
              (x0, L.sy(318)), L.ss(16), DIM)
    blit_text(screen, "从 c00 出发，穿过两座区 Boss 闸门，抵达层守卫 g00。",
              (x0, L.sy(348)), L.ss(12), DIM2)

    boss_count = sum(1 for c in layer.get("commits", [])
                     if c.get("type") == "boss")
    stats = [
        (len(layer.get("commits", [])), "COMMITS", CYAN),
        (len(layer.get("lanes") or []), "LANES", DIM),
        (boss_count, "区 BOSS", MAGENTA),
    ]
    for i, (value, label, color) in enumerate(stats):
        r = pygame.Rect(x0 + i * L.sx(170), L.sy(390), L.sx(154), L.sy(52))
        _stat_chip(screen, r, value, label, color)

    buttons = {}
    busy = isinstance(layer, dict) and bool(layer.get("commits"))
    if busy:
        buttons["enter"] = button(
            screen, (x0, L.sy(470), L.sx(330), L.sy(76)),
            "进入第一层", CYAN, "默认牌组出发 · 选路 / 战斗 / 回地图",
            size=L.ss(27))
    buttons["back"] = button(screen, (x0, L.sy(568), L.sx(190), L.sy(46)),
                             "返回标题", DIM, size=L.ss(16))
    blit_text(screen, "Enter 进入   ·   Esc 返回", (x0, L.sy(624)), L.ss(12),
              DIM2, mono=True)

    # 右侧：路线缩略图
    route = pygame.Rect(L.sx(940), L.sy(118), L.sx(524), L.sy(628))
    _draw_route(screen, route, layer if isinstance(layer, dict) else {},
                t, placeholder)

    # 自机：有 W3 立绘就用立绘做主视觉，没有则退回 W1 桌宠
    cx = L.sx(1690)
    bottom = H - L.sy(58)
    height = max(1, bottom - L.sy(150))
    portrait = _portrait(girl["id"], height)
    glow(screen, cx, bottom - height // 2, L.sx(300), girl["color"], 0.12)
    if portrait is not None:
        screen.blit(portrait, portrait.get_rect(midbottom=(cx, bottom)))
    else:
        draw_girl(screen, cx, L.sy(860), 5.0 * L.S, girl["color"],
                  girl["hair"], 0, t, portrait=True, gid=girl["id"])
    blit_text(screen, girl["name"], (L.sx(1740), L.sy(76)), L.ss(26),
              girl["color"], bold=True, anchor="topright")
    role = "你的自机 / 向导" if girl["id"] == "deepseek" else "你的自机"
    blit_text(screen, role, (L.sx(1740), L.sy(112)), L.ss(11), DIM,
              mono=True, anchor="topright")

    _boot_log(screen, x0, L.sy(930), placeholder)
    return buttons
