# -*- coding: utf-8 -*-
from memory_run.const import *

# 战斗世界从 1920×1080 迁到 2560×1440：像素距离、半径、速度统一 ×4/3。
# 伤害、HP、时间、次数不在这里缩放。
WORLD_SCALE = W / 1920.0


def ws(v):
    """世界像素：1920 设计值 → 2560 逻辑值。"""
    return int(round(v * WORLD_SCALE))


def wf(v):
    """世界浮点距离：用于速度、半径等连续值。"""
    return v * WORLD_SCALE


PLAYER_R = ws(13)
WRITE_RANGE = ws(170)
SHORT_MOVE_SPEED = 310.0
BRUTE_CHARGE_SPEED = 360.0
BRUTE_CHARGE_DURATION = 0.70
#
# DeepSeek 跟班（小蓝鲸）的世界坐标跟随参数。A 只维护位置/速度，
# B 负责按这些坐标绘制；距离比旧渲染的 118*visual_scale 略远。
DEEPSEEK_WHALE_FOLLOW_DIST = wf(100.0)
DEEPSEEK_WHALE_FOLLOW_Y = -wf(6.0)
DEEPSEEK_WHALE_WANDER_RADIUS = wf(16.0)
DEEPSEEK_WHALE_WANDER_SPEED = 0.9
DEEPSEEK_WHALE_MAX_SPEED = wf(620.0)
DEEPSEEK_WHALE_ACCEL = wf(2600.0)
DEEPSEEK_WHALE_GAIN = 3.2
DEEPSEEK_WHALE_EDGE_MARGIN = wf(24.0)
DEFAULT_HP = {
    "MINION": 24, "CYCLER": 50, "ALLOCATOR": 70, "WARD": 100,
    "PYLON": 80, "QUANTIZER": 100, "GC_CORE": 600,
    # v0.6 运行时层普通/精英
    "RUNNER": 20, "BRUTE": 96, "MARKSMAN": 48, "SHORT": 12,
    "SPLITTER": 96, "GATE": 96, "LOH": 320,
}
NODE_COLOR = {
    "MINION": RED, "CYCLER": PURPLE, "ALLOCATOR": TEAL,
    "WARD": BLUE, "PYLON": MAGENTA, "QUANTIZER": GREEN,
    "GC_CORE": MAGENTA, "ROOT": (96, 112, 132),
    # v0.6 新敌人颜色；具体视觉由 B 再统一
    "RUNNER": AMBER, "BRUTE": RED, "MARKSMAN": BLUE,
    "SHORT": GOLD, "SPLITTER": PURPLE, "GATE": CYAN,
    "LOH": TEAL,
}
# 给关卡工具/新代码使用的别名
ENEMY_HP = DEFAULT_HP
ENEMY_COLORS = NODE_COLOR
