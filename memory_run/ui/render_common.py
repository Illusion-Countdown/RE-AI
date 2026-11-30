# -*- coding: utf-8 -*-
"""战斗渲染：引用图、AI 娘、卡牌 HUD、画质降级与全屏特效。"""
import math
import os
import random

import pygame

from memory_run.const import *
from memory_run.core.model import STRONG, WEAK, DANGLING
from memory_run.core.cards import CARD_DEFS, SHAPE_NAMES, RARITY_CN
from memory_run.content import GIRLS
from memory_run.ui.fx import ScreenPost, draw_rings, draw_sparks, draw_floaters

NODE_COLOR = {
    "MINION": RED, "SENTINEL": AMBER, "CYCLER": PURPLE,
    "ALLOCATOR": TEAL, "WARD": BLUE, "BOMB": GOLD, "PYLON": MAGENTA,
    "QUANTIZER": GREEN, "GLITCH": PURPLE, "TEAR": RED,
    "CRAWLER": AMBER, "ERASER": WHITE, "GC_CORE": MAGENTA,
    "AUDITOR": AMBER, "KERNEL": CYAN, "CHECKER": CYAN, "ROOT": (96, 112, 132),
    "PLAYER": CYAN, "LUNGER": AMBER, "SLASHER": RED, "EXECUTOR": GOLD,
}


def wrap(s, size, maxw, mono=False):
    """按像素宽度贪心换行，支持中文。"""
    lines = []
    cur = ""
    for ch in str(s):
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        test = cur + ch
        if text_w(test, size, mono=mono) > maxw and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def draw_wrap(dst, s, pos, size, color, maxw, lh=None, bold=False,
              anchor="topleft", alpha=255):
    lh = lh or size + 6
    lines = wrap(s, size, maxw)
    x, y = pos
    for i, line in enumerate(lines):
        blit_text(dst, line, (x, y + i * lh), size, color, bold=bold,
                  anchor=anchor, alpha=alpha)
    return len(lines) * lh


def draw_card(screen, rect, key, up=False, selected=False, hover=False,
              alpha=255, compact=False):
    d = CARD_DEFS[key]
    col = d["color"]
    # 未选中的牌只留很淡的类型色，选中牌才提高亮度并加金边
    fill = mix((12, 16, 24), col, 0.30 if selected else 0.10)
    if hover and not selected:
        fill = mix(fill, WHITE, 0.03)
    if up:
        fill = mix(fill, GOLD, 0.08)
    pygame.draw.rect(screen, fill, rect, border_radius=7)
    border = GOLD if (up or selected) else PANEL_LINE
    width = 3 if selected else (2 if up else 1)
    pygame.draw.rect(screen, border, rect, width, border_radius=7)
    if selected:
        glow(screen, rect.centerx, rect.centery, rect.w * 0.75, col, 0.35)
    # 形状缩略图
    w, h = d["shape"]
    cell = 8 if compact else 10
    ox = rect.x + 10
    oy = rect.y + 9
    for yy in range(h):
        for xx in range(w):
            r = pygame.Rect(ox + xx * (cell + 1), oy + yy * (cell + 1), cell, cell)
            pygame.draw.rect(screen, dim(col, 0.55), r, border_radius=2)
            pygame.draw.rect(screen, col, r, 1, border_radius=2)
    # 名称
    name = d["cn"] + ("++" if up else "")
    blit_text(screen, name, (rect.right - 9, rect.y + 9), 17,
              GOLD if up else WHITE, bold=True, anchor="topright", alpha=alpha)
    en = d["en"]
    blit_text(screen, en, (rect.right - 9, rect.y + 31), 10,
              dim(col, 0.9), mono=True, anchor="topright", alpha=alpha)
    # 目标 / 格数
    tag = {"edge": "划边", "two": "双目标", "node": "点对象",
           "area": "区域", "self": "自身", "dead": "修复"}[d["target"]]
    blit_text(screen, f"{tag} · {SHAPE_NAMES.get(d['shape'], '?')}格",
              (rect.x + 9, rect.bottom - 18), 11, DIM, alpha=alpha)
    if not compact:
        blit_text(screen, f"工作 {d['work']}", (rect.right - 9, rect.bottom - 18),
                  11, AMBER if d["work"] else DIM2, mono=True,
                  anchor="topright", alpha=alpha)


def draw_card_mini(screen, rect, key, up=False, dimmed=False):
    d = CARD_DEFS[key]
    col = dim(d["color"], 0.55) if dimmed else d["color"]
    pygame.draw.rect(screen, (14, 18, 26), rect, border_radius=5)
    pygame.draw.rect(screen, GOLD if up else col, rect, 1, border_radius=5)
    w, h = d["shape"]
    cell = min(8, (rect.w - 10) / max(1, w), (rect.h - 10) / max(1, h))
    ox = rect.centerx - w * cell / 2
    oy = rect.centery - h * cell / 2
    for yy in range(h):
        for xx in range(w):
            r = pygame.Rect(ox + xx * cell, oy + yy * cell, cell - 1, cell - 1)
            pygame.draw.rect(screen, dim(col, 0.5), r, border_radius=1)
            pygame.draw.rect(screen, col, r, 1, border_radius=1)


# ---------------------------------------------------------------- AI 娘形象
# 立绘与动作帧来源：https://github.com/hunmer/aboutme-pets
#   pets/dsh、pets/claude 的 avatar.webp 与 spritesheet（原地左转奔跑 / 原地漂浮踏步）。
# 帧图已离线抽成 front / side / back / idle 四条横向序列，运行时只做缩放与切片。
_ASSET_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets", "pets")
_PET_IMG = {}
_PET_SCALED = {}
_PET_STRIPS = {}
_FRAME_COUNT = {"front": 3, "side": 3, "back": 3, "idle": 4}


def _pet_image(gid):
    """角色立绘（大图用）。"""
    if gid in _PET_IMG:
        return _PET_IMG[gid]
    surf = None
    path = os.path.join(_ASSET_DIR, "%s.png" % gid)
    if os.path.exists(path):
        try:
            surf = pygame.image.load(path).convert_alpha()
        except Exception:
            surf = None
    _PET_IMG[gid] = surf
    return surf


def _pet_scaled(gid, h):
    key = (gid, h)
    hit = _PET_SCALED.get(key)
    if hit is not None:
        return hit
    img = _pet_image(gid)
    if img is None:
        return None
    w = max(1, int(round(h * img.get_width() / max(1, img.get_height()))))
    try:
        surf = pygame.transform.smoothscale(img, (w, h))
    except Exception:
        surf = pygame.transform.scale(img, (w, h))
    _PET_SCALED[key] = surf
    return surf


def _pet_strip(gid, pose, h, flip=False):
    """动作帧序列（横向 N 帧），返回 (surface, 单帧宽)。"""
    key = (gid, pose, h, flip)
    hit = _PET_STRIPS.get(key)
    if hit is not None:
        return hit
    path = os.path.join(_ASSET_DIR, "frames", "%s_%s.png" % (gid, pose))
    if not os.path.exists(path):
        return None
    try:
        img = pygame.image.load(path).convert_alpha()
    except Exception:
        return None
    n = _FRAME_COUNT.get(pose, 3)
    fw = max(1, img.get_width() // n)
    nw = max(1, int(round(fw * h / max(1, img.get_height()))))
    target = (nw * n, h)
    try:
        surf = pygame.transform.smoothscale(img, target)
    except Exception:
        surf = pygame.transform.scale(img, target)
    if flip:
        surf = pygame.transform.flip(surf, True, False)
    _PET_STRIPS[key] = (surf, nw)
    return _PET_STRIPS[key]


def draw_girl(screen, cx, cy, scale=1.0, color=CYAN, hair=(58, 178, 220),
              mood=0, t=0.0, portrait=False, alpha=255, gid="deepseek",
              facing="down", moving=False):
    """AI 娘：aboutme-pets 的桌宠立绘 / 动作帧。

    portrait=True 用 avatar 大图（标题、选人）；
    战斗里按 facing 取 front / side / back 帧，移动时播放跑步循环，
    静止时播放 idle 漂浮帧。左右方向用镜像。
    """
    s = float(scale)
    cx = int(cx)
    cy = int(cy)

    if portrait:
        surf = _pet_scaled(gid, max(10, int(round(84 * s))))
        if surf is None:
            pygame.draw.circle(screen, dim(color, 0.45), (cx, cy),
                               max(3, int(16 * s)))
            return
        rect = surf.get_rect(midbottom=(cx, int(cy + 26 * s)))
        if alpha < 255:
            tmp = surf.copy()
            tmp.set_alpha(int(alpha))
            screen.blit(tmp, rect)
        else:
            screen.blit(surf, rect)
        return

    # 战斗里的朝向与动作
    if facing in ("left", "right"):
        pose = "side"
    elif facing == "up":
        pose = "back"
    elif facing == "down":
        pose = "front"
    else:
        pose = "front"
    if not moving:
        # 站定时左右朝向也用侧面，但只做很慢的两帧呼吸
        if facing not in ("left", "right"):
            pose = "idle"
        fps = 2.0
    else:
        fps = 9.0

    h = max(12, int(round(168 * s)))
    got = _pet_strip(gid, pose, h, flip=(facing == "right"))
    if got is None:
        pygame.draw.circle(screen, dim(color, 0.45), (cx, int(cy - 8 * s)),
                           max(3, int(16 * s)))
        return
    strip, fw = got
    n = _FRAME_COUNT.get(pose, 3)
    idx = int(t * fps) % n
    if not moving and facing in ("left", "right"):
        idx = int(t * fps) % 2
    frame = strip.subsurface(pygame.Rect(idx * fw, 0, fw, strip.get_height()))
    rect = frame.get_rect(midbottom=(cx, int(cy + 26 * s)))
    if alpha < 255:
        tmp = frame.copy()
        tmp.set_alpha(int(alpha))
        screen.blit(tmp, rect)
    else:
        screen.blit(frame, rect)


def draw_center(screen, s, x, y, size, color, alpha=255, bold=False, mono=False):
    blit_text(screen, s, (x, y), size, color, bold=bold, mono=mono,
              anchor="center", alpha=alpha, shadow=2)


def dashed_circle(surf, color, cx, cy, r, dash=5, gap=4, width=2, alpha=255):
    n = max(8, int(math.tau * r / (dash + gap)))
    for i in range(n):
        a0 = i * math.tau / n
        a1 = a0 + (math.tau / n) * dash / (dash + gap)
        p0 = (cx + math.cos(a0) * r, cy + math.sin(a0) * r)
        p1 = (cx + math.cos(a1) * r, cy + math.sin(a1) * r)
        pygame.draw.line(surf, with_alpha(color, alpha), p0, p1, width)
