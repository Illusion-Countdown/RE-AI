# 《内存远征》当前内容清单

> 版本：2026-12-19（运行层事件与奖励人物交互重写 v2：16 个选择事件、4 个构筑向奖励、插件/升级接口）
> 范围：只统计当前代码实际存在的内容。
> 数据源：`memory_run/content/*`、`memory_run/battle/*`、`memory_run/platform/audio.py`
> 说明：当前只有自定义关卡，不是最终关卡编成。

---

## 0. 速览

| 类别 | 数量 |
|---|---:|
| AI 娘 | 4 名设定，2 名可选（DeepSeek / Claude） |
| 卡牌 | 16（基础牌 11 + 特殊牌 5；允许重复、允许 0 张） |
| 普通敌人 | 10 |
| 精英敌人 | 3 |
| 小BOSS 实体 | 1（`GC_CORE`，自定义关卡中可击杀） |
| 自定义关卡 | 1 张示例，可继续添加 |
| 运行层偶遇事件 | 16 个选择事件全部进随机池（13 人物交互 + 3 单人风险决策，共 48 选项） |
| 插件目录（内容侧） | 7 枚 v0.2 插件元数据（4 枚首批 + 3 枚事件/奖励候选） |
| 运行层奖励池 | 4 个奖励（段 2/1/1：三选一 / 四选二 / 三选一 / 三选二） |
| 程序化音效 | 27+ |
| 测试工具 | 见 `tools/run_all.py` |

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

共 16 张：11 张基础牌 + 5 张特殊牌。所有牌只有基础形态，没有 `++`/单卡升格；当前定义与 `docs` 设计稿 v0.11 对齐。

### 基础牌（11）

| key | 名称 | 形状 | 目标 | 工作内存 | 每场次数 | 稀有度 | 作用 |
|---|---|---|---|---:|---:|---:|---|
| `CUT` | 单剪 | 1×2 | edge | 2 | 2 | 0 | 剪断划到的第一条引用边；引用归零触发 GC 级联 |
| `SWEEP` | 横扫 | 2×1 | area | 4 | 2 | 1 | 在鼠标处横扫，半径约 200px 内最多剪 3 条边 |
| `SLICE` | 连剪 | 1×2 | edge | 3 | 1 | 1 | 沿划线路径剪断前 2 条活边 |
| `COMPRESS` | 压缩 | 1×2 | self | 5 | 2 | 2 | 8 秒内伤害 +30%；结束后恢复 3 点工作内存 |
| `ECC` | 纠错码 | 1×1 | dead | 1 | 2 | 2 | 修复 1 个坏死格，画质随之回升 |
| `LOSSY` | 有损爆发 | 2×3 | area | 2 | 1 | 2 | 半径约 240px 内造成 80 伤害；永久毁掉 2 个空闲格 |
| `HEAL` | 回血 | 1×2 | self | 2 | 2 | 1 | 恢复 20 HP，不超过最大生命 |
| `SHIELD` | 护盾 | 1×1 | self | 2 | 2 | 1 | 获得 40 点临时护盾，持续 5 秒，优先吸收伤害 |
| `REGEN` | 持续回血 | 1×2 | self | 2 | 1 | 1 | 5 秒内每秒恢复 8 HP（共 40）；重复使用刷新，不叠加 |
| `STRIKE` | 直击 | 1×1 | node | 2 | 2 | 1 | 对单个目标造成 45 伤害 |
| `CORRODE` | 腐蚀 | 2×2 | area | 4 | 1 | 2 | 生成 4 秒腐蚀区，每 0.5 秒对范围内敌人造成 10 伤害，半径约 187px |

### 特殊牌（5）

| key | 名称 | 形状 | 目标 | 工作内存 | 每场次数 | 稀有度 | 作用 |
|---|---|---|---|---:|---:|---:|---|
| `RECHARGE` | 回充 | 2×3 | self | 0 | 1 | 2 | 6 秒内工作内存恢复速度 ×4；不消耗工作内存 |
| `BIND` | 化敌为友 | 2×3 | node | 6 | 1 | 2 | 切断目标所有引用边并役使为友方；时限后强制 GC（Boss 分支见设计稿） |
| `OVERDUE` | 定时爆破 | 2×2 | area | 5 | 1 | 2 | 5 秒后爆炸，半径约 293px 内造成 120 伤害；延迟期间区域内敌人狂暴 |
| `FULL_GC` | 全量回收 | 2×3 | self | 8 | 1 | 2 | 所有非 Boss 且 STRONG 入边 ≤1 的敌人立即强制 GC |
| `TIMESTOP` | 全场时停 | 2×3 | self | 7 | 1 | 2 | 3 秒内冻结全场敌方行动；Boss 只停止行动 1.5 秒 |

选择规则：

- 16 张全部可选（自定义关卡开局自由选卡界面列出全部基础牌与特殊牌，每张可配置 0 张或多张）；
- 可以重复；
- 可以一张都不选；
- 每局开始前选。

已删除的卡牌：`LINK`、`WEAK`、`CLIP`、`WEAKEN`、`ALIAS`、`VOID`、`TRUNC`、`DELAY`、`REFLECT`、`STEAL`、`DOWN`。
`REWIRE` 已取消，不实现。`++` 强化与单卡升格当前未上线。

---

## 3. 敌人

共 14 种：10 种普通敌人、3 种精英敌人、1 种小BOSS。默认 HP（暂定）
来自 `battle/constants.py` 的 `ENEMY_HP`；新增敌人的编辑器字段与
`GATE` 锁边配置见 [`ENEMIES.md`](ENEMIES.md)。

### 普通敌人（10）

| kind | 中文名 | 默认 HP（暂定） | 说明 |
|---|---|---:|---|
| `MINION` | 小兵 | 24 | 基础近程/远程小怪 |
| `PYLON` | 塔架 | 80 | 固定炮台，可单独放置 |
| `WARD` | 护盾守卫 | 100 | 支援位，给最近友军套盾 |
| `CYCLER` | 循环引用 | 50 | 可重建强引用环 |
| `ALLOCATOR` | 分配者 | 70 | 会召唤小怪 |
| `QUANTIZER` | 量化者 | 100 | 压制画质 |
| `RUNNER` | 疾行体 | 20 | 高速追击，突进撞击，不发射子弹 |
| `BRUTE` | 重装体 | 96 | 高 HP、低机动，蓄力冲撞，撞墙硬直 |
| `MARKSMAN` | 狙击体 | 48 | 固定不动，瞄准线锁定后发射激光 |
| `SHORT` | 短路者 | 12 | 快速接近后自爆，命中损坏 1 个内存格；无 STRONG 入边，只能伤害击杀 |

### 精英敌人（3）

| kind | 中文名 | 默认 HP（暂定） | 说明 |
|---|---|---:|---|
| `SPLITTER` | 分裂体 | 96 | 1→2→4 分裂，所有阶段不可移动，弹幕攻击 |
| `GATE` | 双锁门 | 96 | 有两条锁 STRONG 边；2 锁 80% / 1 锁 30% / 0 锁 0% 减伤 |
| `LOH` | 大对象 | 320 | pinned 大对象；引用链不可 CUT / SWEEP / CLIP，只能伤害击杀 |

### 小BOSS（1）

| kind | 中文名 | 默认 HP（暂定） | 说明 |
|---|---|---:|---|
| `GC_CORE` | 回收核心 | 600 | 塔架阶段、召唤与全屏环；可被伤害击杀，但不能被一次 CUT 触发 GC 直接抹掉 |

本轮新增（v0.6）：`RUNNER` / `BRUTE` / `MARKSMAN` / `SHORT` /
`SPLITTER` / `GATE` / `LOH`。上方 HP、半径等数值均为暂定值，后续按
实际体验调整。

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
- `GATE` 节点可用 `gate_id` 标识，并用 `gate_locks` 指定两条锁边来源；
  两条都必须是 STRONG 入边，规则和例子见 [`ENEMIES.md`](ENEMIES.md)。

编辑器：

```text
python tools/level_editor.py
python tools/level_editor.py --load memory_run/content/levels/custom_01.json
python tools/level_editor.py --check
```

编辑器支持放置、拖动、删除、Boss 标记、手动 `STRONG` / `WEAK` 连边、
波次切换/新增/删除、保存/加载。

- 工具版 `tools/level_editor.py`：左列旧 7 种用 `1-7`，右列新增 7 种
  用 `Shift+1-7`；`L` 进入 GATE 锁边模式，点击 GATE 的 STRONG 入边
  切换锁。
- 游戏内编辑器通过背包选择当前全部 14 种敌人；从选关界面进入，也可以
  运行 `python run.py --editor`。

---

## 5. 经济 / 商店

- 当前自定义关卡不产出碎片。
- 商店只保留“卖手牌”的代码，不再生成模块/规则商品。
- 整备与商店入口暂时不接入自定义关卡流程。
- `make_module_rewards()` / `make_rule_rewards()` 保留空接口，方便以后接正常关卡。
- 运行层 Git 地图的 6 个事件槽、4 个奖励槽已接内容；6 个商店槽仍未接入，继续占位。
- 事件选项可让碎片收支（每次 ≤3）、当前生命/上限、移速、指定牌、随机牌、坏死格变化；奖励是纯收益，不给碎片。

### 运行层事件与奖励

- 事件数据：`memory_run/content/events/events.json`（schema 3，16 个选择事件 / 48 个选项，每篇 3 个；不再有固定无分支《歌词》）。
  - 按评审重写为人物交互版：13 篇 `mode: "npc"`（校验员老秦、修补匠阿错、检索员小满、插件贩子老K、叶补医生、摆渡人老渡、王婶、小更、牌匠余边、护盾匠阿盾、实习生小栖、掌柜阿蓄、教官阿锋）；3 篇 `mode: "solo"`（05 散热口、06 浅滩、12 栈桥）。
  - 全部 16 篇 `in_pool: true`，每局按 seed 不重复抽 6 个；唯一文案文件 [RUNTIME_EVENT_STORIES.md](RUNTIME_EVENT_STORIES.md)。每篇 4 列表格（选项/选择前代价/选择前收益/选择后反馈），不再写净值、略赚略亏。
- 奖励数据：`memory_run/content/rewards/rewards.json`（schema 2），保留旧 id/段位/形式，内容改为构筑向：`reward_link`三选一（随机牌/插件静态内联/插件名额+1）、`reward_backup`四选二（生命上限+8/升级一张牌/修复2格/护盾）、`reward_compile`三选一（插件内存整理/插件名额+1/压缩牌）、`reward_last`**三选二**（随机两张牌/插件时基调度/插件名额+1）。奖励纯收益、不给碎片。
- 插件目录：`memory_run/content/plugins/plugins.json` + `plugin_pool.py`（7 枚 v0.2 插件元数据）；事件/奖励通过 `grant_plugin` 入账 `RunState.plugins`，`plugin_capacity` 初始 4、上限 6；已进 `mapsave` 快照。触发运行时由 #175 的 B/Lead/A 落地后消费同一目录。
- 效果白名单与边界见 [EVENT_EFFECTS.md](EVENT_EFFECTS.md)：13 种允许改动全部被事件+奖励覆盖（含 `upgrade_card`、`grant_plugin`、`plugin_capacity`）。升级牌在 16-B 与奖励「备份」各一处；其余升级位已改插件。实现在 `memory_run/run/event_effects.py`，会话在 `runtime_flow.py`，内容池在 `content_pools.py`，面板在 `ui/runtime_rooms.py`。

---

## 6. 测试

当前 `python tools/run_all.py` 覆盖：

- 架构边界；
- 事件总线；
- 战斗反馈接线；
- 16 张卡牌的最终定义、与 v0.11 对齐的数值、五区卡池、商店与奖励抽样（`card_expansion_test.py`、`card_content_test.py` 等）；
- 自定义选卡界面展示全部 16 张并可配置数量（`card_ui_test.py`）；
- 自定义关卡格式；
- 新敌人的战斗行为与内容/编辑器接入（`enemy_v06_test.py`、`content_test.py`）；
- 标题 → 选关 → 选卡 → 战斗；
- 房间清空；
- 运行层事件/奖励内容、结算边界、原子回滚、抽取与 headless 面板流程（`event_content_test.py`、`event_runtime_test.py`、`mapgen_test.py`）；
- 音频与音效 cue。

已移除只适用于旧 22 房间、旧 16 卡牌和旧振刀机制的测试。

---

## 7. 维护提示

- 加卡牌：只改 `content/card_defs.py`、`content/pools.py` 和对应动作；同步本文件卡表、相关测试；不要恢复已删除的 key。
- 加敌人：先改 `battle/constants.py` 的 HP/颜色，再在 `battle/enemies.py` 加行为；内容层把 kind 加入 `level_schema.KEEP_ENEMIES`，同步默认半径/中文名、编辑器槽位和 [`ENEMIES.md`](ENEMIES.md)。
- 加关卡：用编辑器保存 JSON，运行 `python tools/level_editor.py --check` 和 `python tools/run_all.py`。
- 改事件/奖励：改 `content/events/events.json` / `content/rewards/rewards.json`，同步 `EVENT_EFFECTS.md`、对应文案文档与测试；效果只能使用 [EVENT_EFFECTS.md](EVENT_EFFECTS.md) 第 2 节白名单。
- 设计文档（`docs/worldbuilding`）不随本次内容删减修改。
