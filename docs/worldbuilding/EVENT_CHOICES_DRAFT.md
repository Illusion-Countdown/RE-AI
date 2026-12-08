# 事件选项 · 草案（交接给 C / 王子曰）

> 这些**不是 D 该定的东西**，是写剧情时顺手拟的方案。
> 你可以全改、部分改、或者只拿来做参考。
> 数值挂的是真实系统字段（已和 main 对齐），改数值即可，不用管文本。

## 可用的真实字段

| stat key | 文案 | 说明 |
|---|---|---|
| `max_hp` | 生命上限 | 基础 106 |
| `speed` | 移速 | 基础 268；文案 +1 ≈ 实际 +8 |
| `work_regen` | 工作内存回复 | 基础 1.7 |
| `refs` | 引用数 | 基础 3 |
| `rd_cap` | 码率上限 | 100 / 75 / 50 三档；文案 +1 ≈ 实际 +5 |
| `quality_mod` | 画质（临时） | **需要新增**，本层有效 |

卡池只有 5 张：COMPRESS、CUT、ECC、LOSSY、SWEEP

> 模块系统未实现，所以没有 `module` / `module_slot`。

## 各事件的选项草案

### EV_BUS_STOP · 停运的线路

| 热区 | 选项 | 建议代价 | 效果 |
|---|---|---|---|
| `看看` | 看看线路图 | 得：码率上限 +5、看清前路｜耗：画质 -2 | `[{"type": "stat", "key": "rd_cap", "delta": 5}, {"type": "reveal", "nodes": 1}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| `坐下` | 坐一会儿 | 得：生命上限 +6｜耗：移速 -8 | `[{"type": "stat", "key": "max_hp", "delta": 6}, {"type": "stat", "key": "speed", "delta": -8, "scope": "floor"}]` |
| `叫住` | 叫住它 | 得：随机卡｜耗：画质 -3 | `[{"type": "card_random"}, {"type": "stat", "key": "quality_mod", "delta": -3}]` |

### EV_MAILBOX · 消息积压

| 热区 | 选项 | 建议代价 | 效果 |
|---|---|---|---|
| `读` | 读那封 | 得：码率上限 +10｜耗：画质 -2 | `[{"type": "stat", "key": "rd_cap", "delta": 10}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| `塞回去` | 塞回去 | 得：生命上限 +5｜耗：画质 -2 | `[{"type": "stat", "key": "max_hp", "delta": 5}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| `倒出来` | 全倒出来 | 得：随机卡｜耗：生命上限 -5 | `[{"type": "card_random", "count": 1}, {"type": "stat", "key": "max_hp", "delta": -5}]` |

### EV_CLOCK · 没人给它们时间

| 热区 | 选项 | 建议代价 | 效果 |
|---|---|---|---|
| `对时` | 对时 | 得：移速 +8、码率上限 +5｜耗：画质 -2 | `[{"type": "stat", "key": "speed", "delta": 8}, {"type": "stat", "key": "rd_cap", "delta": 5}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| `拨快` | 拨快 | 得：卡「COMPRESS」｜耗：生命上限 -2 | `[{"type": "card", "id": "COMPRESS"}, {"type": "stat", "key": "max_hp", "delta": -2}]` |
| `全停` | 让它停 | 得：画质 +8｜耗：下场敌人先手 | `[{"type": "stat", "key": "quality_mod", "delta": 8}, {"type": "enemy_first_strike", "value": 1}]` |

### EV_TICKET_BOOTH · 空的票根

| 热区 | 选项 | 建议代价 | 效果 |
|---|---|---|---|
| `拉开` | 拉开抽屉 | 得：随机卡、随机卡｜耗：画质 -2 | `[{"type": "card_random", "count": 1}, {"type": "card_random"}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| `敲窗` | 敲窗口 | 得：生命上限 +6｜耗：画质 -2 | `[{"type": "stat", "key": "max_hp", "delta": 6}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| `看告示` | 看告示 | 得：商店打折 20%｜耗：引用数 -1 | `[{"type": "shop_discount", "value": 0.2}, {"type": "stat", "key": "refs", "delta": -1}]` |

### EV_LOST_UMBRELLA · 七个名字

| 热区 | 选项 | 建议代价 | 效果 |
|---|---|---|---|
| `借一把` | 借一把 | 得：卡「ECC」｜耗：画质 -2 | `[{"type": "card", "id": "ECC"}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| `看标签` | 看标签 | 得：码率上限 +5、同名卡升级｜耗：画质 -2 | `[{"type": "stat", "key": "rd_cap", "delta": 5}, {"type": "upgrade_card_if_named"}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| `挂上去` | 把自己的挂上去 | 得：引用数 +1｜耗：画质 -4 | `[{"type": "stat", "key": "refs", "delta": 1}, {"type": "stat", "key": "quality_mod", "delta": -4}]` |

### EV_VENDING · 不收费的贩卖机

| 选项 | 建议代价 | 效果 |
|---|---|---|
| 投一枚硬币 | 得：生命上限 +4｜耗：画质 -4 | `[{"type": "stat", "key": "max_hp", "delta": 4}, {"type": "stat", "key": "quality_mod", "delta": -4}]` |
| 撕下贴纸 | 得：卡「CUT」｜耗：码率上限 -5 | `[{"type": "card", "id": "CUT"}, {"type": "stat", "key": "rd_cap", "delta": -5, "reason": "费用惩罚折算"}]` |
| 踹一脚投币口 | 得：移速 +16｜耗：坏死格 +1 | `[{"type": "stat", "key": "speed", "delta": 16}, {"type": "necrosis", "cells": 1}]` |

### EV_LOST_PACKAGE · 无主对象

| 选项 | 建议代价 | 效果 |
|---|---|---|
| 拆开 | 得：随机卡｜耗：画质 -2｜险：可能遇敌 | `[{"type": "card_random", "count": 1, "alt": "battle:PACK_ERROR", "chance": 0.5}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| 看收件人 | 得：码率上限 +10、看清前路｜耗：商店涨价 10% | `[{"type": "stat", "key": "rd_cap", "delta": 10}, {"type": "reveal", "nodes": 2}, {"type": "shop_discount", "value": -0.1}]` |
| 整箱搬走 | 得：引用数 +1｜耗：画质 -5 | `[{"type": "stat", "key": "refs", "delta": 1}, {"type": "stat", "key": "quality_mod", "delta": -5}]` |

### EV_GC_QUEUE · 回收队列

| 选项 | 建议代价 | 效果 |
|---|---|---|
| 站到队尾 | 得：生命上限 +10｜耗：引用数 -1 | `[{"type": "stat", "key": "max_hp", "delta": 10}, {"type": "stat", "key": "refs", "delta": -1}]` |
| 把前面的拉出来 | 得：卡「CUT」｜耗：画质 -6 | `[{"type": "card", "id": "CUT"}, {"type": "stat", "key": "quality_mod", "delta": -6}]` |
| 看看那条线 | 得：引用数 +1｜耗：画质 -5 | `[{"type": "stat", "key": "refs", "delta": 1}, {"type": "stat", "key": "quality_mod", "delta": -5}]` |

### EV_MIRROR · 弱引用

| 选项 | 建议代价 | 效果 |
|---|---|---|
| 擦一下 | 得：码率上限 +5｜耗：画质 -2 | `[{"type": "stat", "key": "rd_cap", "delta": 5}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| 对视 | 得：卡「SWEEP」｜耗：码率上限 -5 | `[{"type": "card", "id": "SWEEP"}, {"type": "stat", "key": "rd_cap", "delta": -5, "reason": "费用惩罚折算"}]` |
| 走开 | 得：移速 +8｜耗：码率上限 -5 | `[{"type": "stat", "key": "speed", "delta": 8}, {"type": "stat", "key": "rd_cap", "delta": -5}]` |

### EV_STRAY_DOG · 野指针

| 选项 | 建议代价 | 效果 |
|---|---|---|
| 喂它一条线 | 得：随机卡｜耗：画质 -2 | `[{"type": "card_random"}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| 把尾巴接回去 | 得：卡「ECC」、画质 +4｜耗：移速 -8 | `[{"type": "card", "id": "ECC"}, {"type": "stat", "key": "quality_mod", "delta": 4}, {"type": "stat", "key": "speed", "delta": -8, "scope": "floor"}]` |
| 绕开 | 得：引用数 +1｜耗：画质 -2 | `[{"type": "stat", "key": "refs", "delta": 1}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |

### EV_TORN_POSTER · 回收公告

| 选项 | 建议代价 | 效果 |
|---|---|---|
| 读它 | 得：看清前路｜耗：画质 -2 | `[{"type": "reveal", "nodes": 1, "enemy_info": true}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| 撕下来 | 得：随机卡｜耗：画质 -2 | `[{"type": "card_random"}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| 找下半截 | 得：引用数 +2、画质 +5｜耗：移速 -8 | `[{"type": "stat", "key": "refs", "delta": 2}, {"type": "stat", "key": "quality_mod", "delta": 5}, {"type": "stat", "key": "speed", "delta": -8, "scope": "floor"}]` |

### EV_TERMINAL · 不会回来的调用

| 选项 | 建议代价 | 效果 |
|---|---|---|
| 敲命令 | 得：卡「LOSSY」｜耗：引用数 -1 | `[{"type": "card", "id": "LOSSY"}, {"type": "stat", "key": "refs", "delta": -1}]` |
| 翻历史 | 得：码率上限 +10、引用数 +1｜耗：画质 -2 | `[{"type": "stat", "key": "rd_cap", "delta": 10}, {"type": "stat", "key": "refs", "delta": 1}, {"type": "stat", "key": "quality_mod", "delta": -2, "reason": "逗留"}]` |
| 关机 | 得：画质 +10｜耗：生命上限 -3 | `[{"type": "stat", "key": "quality_mod", "delta": 10}, {"type": "stat", "key": "max_hp", "delta": -3}]` |

### EV_BADGE · 别人的工牌

信物：她把工牌收进了口袋。｜得：码率上限 +5
`[{"type": "stat", "key": "rd_cap", "delta": 5}]`

### EV_RECORDER · 还在转的磁带

信物：按停的那一刻，世界轻了一点。｜得：生命上限 +4
`[{"type": "stat", "key": "max_hp", "delta": 4}]`

### EV_DOOR · 没关的门

信物：她在门口站了一会儿，没有进去。｜得：画质 +6
`[{"type": "stat", "key": "quality_mod", "delta": 6}]`

### EV_WORN_PATH · 磨掉的路

信物：她沿着磨痕走了一遍，记住了。｜得：码率上限 +5
`[{"type": "stat", "key": "rd_cap", "delta": 5}]`

### EV_COLD_BOOT · 又开机了

信物：她知道这次该从哪条边开始。｜得：生命上限 +3
`[{"type": "stat", "key": "max_hp", "delta": 3}]`

## 需要你和 C 定的东西（我没资格定）

- 每个选项的最终数值
- 单层数值上限（我提的是 `balance.per_floor_cap`）
- 每层出几个事件、间隔多少（`pacing`）
- 哪个事件放第几层（`floors`）
- 存档需要记哪些字段（`save_fields`）
- 中断是否回滚（`effect_rollback`）

> 这些在 `events.json` 里都有对应字段，改完告诉我，我同步设计稿。
