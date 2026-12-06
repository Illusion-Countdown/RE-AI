# -*- coding: utf-8 -*-
"""2K UI 布局 token。

设计基准 2560×1440；旧界面按 1920×1080 基准编写，这里统一 ×4/3 换算，
避免每个页面各写一套坐标。1080p 输出由 App 整体 0.75 缩放。
"""
import pygame

from memory_run.const import W, H

BASE_W, BASE_H = 1920, 1080
SX = W / float(BASE_W)
SY = H / float(BASE_H)
S = min(SX, SY)

# 安全边距（2K 逻辑坐标）
SAFE_X = 48
SAFE_Y = 32

# 字号层级（已换算到 2K，最小正文 18、最小标签 14）
F_TITLE = int(round(103 * S))
F_PAGE = int(round(58 * S))
F_BODY = int(round(23 * S))
F_LABEL = int(round(14 * S))
F_MONO = int(round(16 * S))

# 最小可点击尺寸
MIN_BTN_H = 48


def sx(v):
    return int(round(v * SX))


def sy(v):
    return int(round(v * SY))


def ss(v):
    """字号/尺寸按等比缩放，至少 1。"""
    return max(1, int(round(v * S)))


def rect(x, y, w, h):
    return pygame.Rect(sx(x), sy(y), sx(w), sy(h))
