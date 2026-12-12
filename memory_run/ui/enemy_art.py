# -*- coding: utf-8 -*-
"""小怪的像素风形象（金色内存体 + 独眼），带眨眼。

形状取自 D 的形象稿：
- fragment  内存碎片：歪斜的碎片方块
- null      空指针：圆润的空指针团
- deadlock  死锁：两个互锁的环
- virus     病毒：十字方块
- wild      野指针：三角形
"""
import math

import pygame

from memory_run.const import clamp

# 调色板（来自形象稿）
LIGHT = (228, 192, 126)
MID = (198, 152, 86)
DARK = (152, 102, 50)
DEEPER = (104, 66, 30)
OUTLINE = (46, 30, 16)
EYE_WHITE = (247, 241, 228)
IRIS = (228, 96, 102)
PUPIL = (58, 22, 22)

# 小怪 kind → 形状
KIND_ART = {
    "MINION": "fragment",
    "SHORT": "fragment",
    "PYLON": "null",
    "MARKSMAN": "null",
    "WARD": "deadlock",
    "CYCLER": "deadlock",
    "ALLOCATOR": "virus",
    "BRUTE": "virus",
    "RUNNER": "wild",
    "QUANTIZER": "fragment",
}


def _mix(color, white, k):
    if k <= 0:
        return color
    k = min(1.0, k)
    return (int(color[0] + (255 - color[0]) * k),
            int(color[1] + (255 - color[1]) * k),
            int(color[2] + (255 - color[2]) * k))


def _blink_phase(seed, t):
    """返回 0..1 的眨眼进度：<0.12 表示闭眼。"""
    period = 2.4 + (seed % 17) * 0.11
    off = (seed % 13) * 0.37
    return ((t + off) % period)


def is_blinking(seed, t):
    return _blink_phase(seed, t) < 0.12


def _shadow(surf, x, y, r):
    rect = pygame.Rect(int(x - r * 0.95), int(y + r * 0.72),
                       int(r * 1.9), max(4, int(r * 0.42)))
    pygame.draw.ellipse(surf, (0, 0, 0, 80), rect)


def _eye(surf, x, y, r, seed, t, flash=0.0, look=(0.0, 0.0)):
    """独眼：白眼球 + 红虹膜 + 深瞳孔；周期性眨眼。"""
    ew = max(3, int(r * 0.42))
    if is_blinking(seed, t):
        # 闭眼：深色横线 + 一点高光
        pygame.draw.ellipse(surf, OUTLINE,
                            (int(x - ew), int(y - ew * 0.28),
                             ew * 2, int(ew * 0.56)))
        pygame.draw.circle(surf, EYE_WHITE, (int(x - ew * 0.25),
                                             int(y - ew * 0.05)),
                           max(1, int(ew * 0.16)))
        return
    pygame.draw.circle(surf, OUTLINE, (int(x), int(y)), ew + 2)
    pygame.draw.circle(surf, _mix(EYE_WHITE, (255, 255, 255), flash),
                       (int(x), int(y)), ew)
    ix = int(x + look[0] * ew * 0.30)
    iy = int(y + look[1] * ew * 0.30)
    pygame.draw.circle(surf, IRIS, (ix, iy), max(2, int(ew * 0.62)))
    pygame.draw.circle(surf, PUPIL, (ix, iy), max(1, int(ew * 0.30)))
    pygame.draw.circle(surf, (255, 255, 255), (int(ix - ew * 0.16),
                                               int(iy - ew * 0.18)),
                       max(1, int(ew * 0.14)))


def _outline_poly(surf, pts, fill, flash=0.0, width=None):
    pygame.draw.polygon(surf, _mix(fill, (255, 255, 255), flash), pts)
    pygame.draw.polygon(surf, OUTLINE, pts, width or 2)


def draw_small_enemy(surf, n, x, y, t):
    """按 KIND_ART 画小怪；返回 True 表示已绘制。"""
    art = KIND_ART.get(n.kind)
    if art is None:
        return False
    r = n.r
    flash = min(1.0, max(0.0, getattr(n, "hit_flash", 0.0)))
    seed = int(getattr(n, "uid", hash(n.kind)) % 1000)
    look = (0.0, 0.0)
    aggro = 0.0
    for key in ("dash_windup", "charge_windup", "aim_t", "fuse",
                "heavy_windup"):
        v = n.data.get(key)
        if isinstance(v, (int, float)) and v:
            aggro = 1.0
    _shadow(surf, x, y, r)

    if art == "fragment":
        pts = [(x - r * 0.85, y - r * 0.62),
               (x + r * 0.72, y - r * 0.76),
               (x + r * 0.62, y + r * 0.70),
               (x - r * 0.80, y + r * 0.58)]
        pygame.draw.polygon(surf, _mix(MID, (255, 255, 255), flash), pts)
        pygame.draw.polygon(surf, _mix(DARK, (255, 255, 255), flash), [
            (x - r * 0.85, y + r * 0.02), (x + r * 0.68, y - r * 0.06),
            (x + r * 0.62, y + r * 0.70), (x - r * 0.80, y + r * 0.58)])
        pygame.draw.polygon(surf, OUTLINE, pts, max(2, int(r / 7)))
        # 缺口
        pygame.draw.polygon(surf, (24, 18, 10),
                            [(x + r * 0.18, y - r * 0.72),
                             (x + r * 0.72, y - r * 0.76),
                             (x + r * 0.40, y - r * 0.28)])
        _eye(surf, x - r * 0.12, y + r * 0.02, r, seed, t, flash, look)
        return True

    if art == "null":
        w, h = r * 1.05, r * 0.92
        pygame.draw.ellipse(surf, _mix(MID, (255, 255, 255), flash),
                            (int(x - w), int(y - h), int(w * 2), int(h * 2)))
        pygame.draw.ellipse(surf, _mix(LIGHT, (255, 255, 255), flash),
                            (int(x - w * 0.96), int(y - h * 0.98),
                             int(w * 1.9), int(h * 0.95)))
        pygame.draw.ellipse(surf, OUTLINE,
                            (int(x - w), int(y - h), int(w * 2), int(h * 2)),
                            max(2, int(r / 7)))
        # 两侧小把手
        for dx in (-w * 1.02, w * 0.86):
            pygame.draw.rect(surf, _mix(DARK, (255, 255, 255), flash),
                             (int(x + dx), int(y - r * 0.28),
                              int(r * 0.18), int(r * 0.5)))
        _eye(surf, x, y, r, seed, t, flash, look)
        return True

    if art == "deadlock":
        for side in (-1, 1):
            cx = x + side * r * 0.30
            pygame.draw.circle(surf, _mix(DARK, (255, 255, 255), flash),
                               (int(cx), int(y)), int(r * 0.62))
            pygame.draw.circle(surf, OUTLINE, (int(cx), int(y)),
                               int(r * 0.62), max(2, int(r / 7)))
            pygame.draw.circle(surf, _mix(MID, (255, 255, 255), flash),
                               (int(cx), int(y)), int(r * 0.48))
            pygame.draw.circle(surf, (24, 18, 10), (int(cx), int(y)),
                               int(r * 0.30))
        pygame.draw.circle(surf, _mix(LIGHT, (255, 255, 255), flash),
                           (int(x + r * 0.18), int(y)), int(r * 0.46))
        _eye(surf, x + r * 0.18, y, r * 0.85, seed, t, flash, look)
        return True

    if art == "virus":
        core = max(2, int(r / 6))
        pygame.draw.rect(surf, _mix(MID, (255, 255, 255), flash),
                         (int(x - r * 0.30), int(y - r * 0.95),
                          int(r * 0.60), int(r * 1.9)), border_radius=core)
        pygame.draw.rect(surf, _mix(LIGHT, (255, 255, 255), flash),
                         (int(x - r * 0.95), int(y - r * 0.30),
                          int(r * 1.9), int(r * 0.60)), border_radius=core)
        for rect in ((int(x - r * 0.30), int(y - r * 0.95),
                      int(r * 0.60), int(r * 1.9)),
                     (int(x - r * 0.95), int(y - r * 0.30),
                      int(r * 1.9), int(r * 0.60))):
            pygame.draw.rect(surf, OUTLINE, rect, max(2, int(r / 7)),
                             border_radius=core)
        # 四角小方块
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            pygame.draw.rect(surf, _mix(DARK, (255, 255, 255), flash),
                             (int(x + sx * r * 0.52 - r * 0.12),
                              int(y + sy * r * 0.52 - r * 0.12),
                              int(r * 0.24), int(r * 0.24)))
        _eye(surf, x, y, r * 0.9, seed, t, flash, look)
        return True

    # wild：三角形
    pts = [(x, y - r * 1.02), (x + r * 0.98, y + r * 0.76),
           (x - r * 0.98, y + r * 0.76)]
    pygame.draw.polygon(surf, _mix(MID, (255, 255, 255), flash), pts)
    pygame.draw.polygon(surf, _mix(DARK, (255, 255, 255), flash), [
        (x - r * 0.98, y + r * 0.76), (x + r * 0.98, y + r * 0.76),
        (x, y + r * 0.10)])
    pygame.draw.polygon(surf, OUTLINE, pts, max(2, int(r / 7)))
    _eye(surf, x, y + r * 0.20, r * 0.82, seed, t, flash, look)
    return True
