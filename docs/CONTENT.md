# 《内存远征》当前内容清单

> 版本：2026-12-01 精简版
> 范围：只统计当前代码实际存在的内容。
> 数据源：`memory_run/content/*`、`memory_run/battle/*`、`memory_run/platform/audio.py`
> 说明：当前只有自定义关卡，不是最终关卡编成。

---

## 0. 速览

| 类别 | 数量 |
|---|---:|
| AI 娘 | 4 名设定，2 名可选（DeepSeek / Claude） |
| 卡牌 | 5（允许重复、允许 0 张） |
| 普通敌人 | 6 |
| Boss 实体 | 1（`GC_CORE`，自定义关卡中可击杀） |
| 自定义关卡 | 1 张示例，可继续添加 |
| 程序化音效 | 27+ |
| 测试工具 | 8 个（架构/事件/反馈/内容/流程/房间/音频/音效 cue） |

---

## 1. 当前流程

```text
标题 → 选择自定义关卡 → 自由选卡 → 战斗 → 结算
```

- 当前没有正常关卡、教学关和 5 区流程。
- 商店/整备代码保留，但自定义关卡暂时不接入口。
- 通关不发碎片、不发模块、不发 Boss 规则。
- Boss 只是自定义关卡中的一个强敌；胜利条件仍是场上敌人全部清空/归零。

---

## 2. 卡牌

只保留 5 张：

| key | 名称 | 作用 |
|---|---|---|
| `CUT` | 单剪 | 剪断一条引用边 |
| `SWEEP` | 横扫 | 范围内剪断最多 3 条边 |
| `COMPRESS` | 压缩 | 提高工作内存与短时伤害 |
| `ECC` | 纠错码 | 修复坏死格 |
| `LOSSY` | 有损爆发 | 范围伤害，毁掉空闲格 |

选择规则：

- 5 张全部可选；
- 可以重复；
- 可以一张都不选；
- 每局开始前选。

已删除的卡牌：`LINK`、`WEAK`、`CLIP`、`WEAKEN`、`ALIAS`、`VOID`、`TRUNC`、`DELAY`、`REFLECT`、`STEAL`、`DOWN`。

---

## 3. 敌人

只保留 7 种：

| kind | 说明 |
|---|---|
| `MINION` | 基础近程/远程小怪 |
| `PYLON` | 塔架，可单独放置 |
| `WARD` | 支援位，给友军套盾 |
| `CYCLER` | 循环引用，可重建强引用环 |
| `ALLOCATOR` | 分配者，会召唤小怪 |
| `QUANTIZER` | 量化者，压制画质 |
| `GC_CORE` | 回收核心；可被伤害击杀，但不能被一次 CUT 触发 GC 直接抹掉 |

已删除的敌人：`SENTINEL`、`BOMB`、`CRAWLER`、`ERASER`、`AUDITOR`、`KERNEL`、`GLITCH`、`TEAR`、`SLASHER`、`LUNGER`、`EXECUTOR`。

振刀/`PARRY` 机制已删除。

---

## 4. 自定义关卡

关卡文件：

```text
memory_run/content/levels/*.json
```

格式：

```json
{
  "code": "custom_01",
  "title": "CUSTOM 01",
  "cn": "自定义关卡 01",
  "zone": 0,
  "danger": 1,
  "boss": false,
  "nodes": [
    {"id": "scope", "kind": "ROOT", "p": [0.5, 0.07], "name": "SCOPE"},
    {"id": "m1", "kind": "MINION", "p": [0.3, 0.5], "name": "MINION.01", "hp": 24}
  ],
  "edges": [["scope", "m1", "STRONG"]],
  "extra_waves": [
    {
      "wait": 1.5,
      "nodes": [
        {"id": "w2", "kind": "MINION", "p": [0.4, 0.5], "name": "WAVE.02", "hp": 24}
      ],
      "edges": []
    }
  ]
}
```

规则：

- `p` 是相对战斗区域的 0..1 坐标；
- 至少一个 `ROOT`；
- 边只能是 `STRONG` / `WEAK`；
- 不允许自环、重复边、未知 kind；
- `extra_waves` 是后续波次，每项包含 `nodes` / `edges` / `wait`；
- 第一波清空后按 `wait` 秒刷下一波；最后一波清空才结算；
- `boss` 字段只是关卡标记；Boss 实体不再有独立奖励。

编辑器：

```text
python tools/level_editor.py
python tools/level_editor.py --load memory_run/content/levels/custom_01.json
python tools/level_editor.py --check
```

编辑器支持快捷栏 + 背包选敌人、放置、拖动、删除、Boss 标记、手动 `STRONG` / `WEAK` 连边、波次切换/新增/删除、保存/加载。游戏内从选关界面进入，也可以运行 `python run.py --editor`。

---

## 5. 经济 / 商店

- 当前自定义关卡不产出碎片。
- 商店只保留“卖手牌”的代码，不再生成模块/规则商品。
- 整备与商店入口暂时不接入自定义关卡流程。
- `make_module_rewards()` / `make_rule_rewards()` 保留空接口，方便以后接正常关卡。

---

## 6. 测试

当前 `python tools/run_all.py` 覆盖：

- 架构边界；
- 事件总线；
- 战斗反馈接线；
- 自定义关卡格式；
- 标题 → 选关 → 选卡 → 战斗；
- 房间清空；
- 音频与音效 cue。

已移除只适用于旧 22 房间、旧 16 卡牌和旧振刀机制的测试。

---

## 7. 维护提示

- 加卡牌：只改 `content/card_defs.py`、`content/pools.py` 和对应动作；不要恢复已删除的 key。
- 加敌人：先改 `battle/constants.py` 的 HP/颜色，再在 `battle/enemies.py` 加行为；编辑器只会读取 `KEEP_ENEMIES`。
- 加关卡：用编辑器保存 JSON，运行 `python tools/level_editor.py --check` 和 `python tools/run_all.py`。
- 设计文档（`docs/worldbuilding`）不随本次内容删减修改。
