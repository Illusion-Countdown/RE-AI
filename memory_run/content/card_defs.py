# -*- coding: utf-8 -*-
"""卡牌静态数据。

像素类数值统一按 2K 契约（`docs/2K_MIGRATION.md`）展示：设计基准仍是
1920 宽，逻辑像素 = 设计值 × W/1920，与 `battle/constants.py` 的
`WORLD_SCALE` 同源。这样文案里的半径和 `battle/actions.py` 实际结算的
半径不会各说各话。
"""
from memory_run.const import W, CYAN, GREEN, RED, GOLD

# 设计像素基准宽度；改基准时要和 battle/constants.py 一起改。
DESIGN_W = 1920.0


def world_px(value):
    """设计像素 → 当前逻辑像素（2560 基准下 150 → 200）。"""
    return int(round(value * (W / DESIGN_W)))


# 两张范围牌的设计半径；battle/actions.py 用 ws(150) / ws(180) 结算。
SWEEP_RADIUS = 150
LOSSY_RADIUS = 180

CARD_DEFS = {
    "CUT": {
        "cn": "单剪", "en": "CUT", "shape": (1, 2), "color": CYAN,
        "target": "edge", "rarity": 0, "work": 1,
        "desc": "消耗 1 工作内存，按住左键划过引用线，剪断划到的第一条边；引用归零会触发 GC 级联。",
        "up": "单场可使用 3 次；每次仍然只剪 1 条边。",
    },
    "SWEEP": {
        "cn": "横扫", "en": "SWEEP", "shape": (2, 1), "color": GREEN,
        "target": "area", "rarity": 1, "work": 2,
        "desc": "在鼠标处横扫，剪断半径 %d 内最多 3 条边。"
                % world_px(SWEEP_RADIUS),
        "up": "最多剪断 5 条边。",
    },
    "COMPRESS": {
        "cn": "压缩", "en": "COMPRESS", "shape": (1, 2), "color": RED,
        "target": "self", "rarity": 2, "work": 0,
        "desc": "把工作内存拉到 90%，8 秒内伤害 +30%；之后双倍回落。",
        "up": "12 秒 +40% 伤害，拉到 95%。",
    },
    "ECC": {
        "cn": "纠错码", "en": "ECC", "shape": (1, 1), "color": GREEN,
        "target": "dead", "rarity": 2, "work": 0,
        "desc": "修复 1 个坏死格，画质会随之回升；++ 修复 2 个。",
        "up": "修复 2 个坏死格。",
    },
    "LOSSY": {
        "cn": "有损爆发", "en": "LOSSY BURST", "shape": (2, 3), "color": GOLD,
        "target": "area", "rarity": 2, "work": 3,
        "desc": "半径 %d 内造成 80 伤害；永久毁掉 2 个空闲格。"
                % world_px(LOSSY_RADIUS),
        "up": "120 伤害，毁掉 3 个空闲格。",
    },
}

SHAPE_NAMES = {(1, 1): "1×1", (1, 2): "1×2", (2, 1): "2×1",
               (2, 3): "2×3"}

# 单场战斗可使用次数（基础, ++）。
CARD_USES = {
    "CUT": (2, 3),
    "SWEEP": (2, 2),
    "COMPRESS": (2, 2),
    "ECC": (2, 2),
    "LOSSY": (1, 1),
}
for _key, (_base, _up) in CARD_USES.items():
    CARD_DEFS[_key]["uses"] = _base
    CARD_DEFS[_key]["uses_up"] = _up

RARITY_CN = ["基础", "进阶", "稀有"]
