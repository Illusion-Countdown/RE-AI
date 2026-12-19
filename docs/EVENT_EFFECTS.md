# 事件 / 奖励效果标准

> 适用范围：`memory_run/content/events/events.json` 的事件选项、`memory_run/content/rewards/rewards.json` 的奖励选项。
> 事实来源：`memory_run/run/event_effects.py` 与 `tools/event_content_test.py` / `tools/event_runtime_test.py`。
> 说明：`docs/PLUGIN_SYSTEM.md` 里的插件效果是另一套尚未接入的设计，不是事件系统能用的东西。

## 1. 数据格式与结算规则

- 事件选项和奖励选项都用 `cost`（代价）和 `gain`（收益）两个效果数组。
- **事件选项 `cost` 必须非空**；`gain` 可以为空数组（收益为「无」）。奖励是纯收益，`cost` 必须为空。
- 结算顺序：**先执行全部代价，再执行全部收益**。
- **原子结算**：先校验数据与可支付性（碎片余额、指定牌数量），再冻结状态执行；任何一步失败都回滚到结算前，不会扣了代价没给收益。
- 边界：`hp` / `max_hp` 最低 1，回血不超过上限；`speed` 最低 40；`shards` 不允许扣成负数。
- 升级效果 `upgrade_card` 已退役：不在注册表里，新内容不得使用。
- 奖励 `options` 里的每个选项只有 `gain`；`pick` 表示必须从 `options` 里选几个不同选项（一/二），选够才能领取且只能领取一次。

## 2. 能做的效果（10 种）

| 类型 | JSON 写法 | 方向 | 说明与边界 |
|---|---|---|---|
| `max_hp` | `{"type":"max_hp","delta":5}` | 正收益 / 负代价 | `delta` 整数。正数：当前生命先 +N、按**旧上限**截断（溢出浪费），再抬上限；负数：降上限并把当前生命夹到新上限。最低 1。 |
| `hp` | `{"type":"hp","delta":-4}` | 正负皆可 | `delta` 整数。正数回血不超上限；负数扣当前生命，最低剩 1（事件扣血杀不死玩家）。 |
| `speed` | `{"type":"speed","delta":-4}` | 正负皆可 | `delta` 整数。移速最低 40。 |
| `shards` | `{"type":"shards","delta":3}` | 正收益 / 负代价 | `delta` 非零整数。正数得碎片；负数付碎片，余额不足整个选项失败且不扣任何东西。当前内容规定：**碎片奖励与碎片代价每次都不超过 3**。 |
| `card` | `{"type":"card","key":"ECC"}` | 收益 | 指定给一张拥有的基础形态牌。`key` 必须是当前 `CARD_DEFS` 里存在的牌；当前运行层事件内容只用 `ECC / LOSSY / COMPRESS / SWEEP / SHIELD / STRIKE` 这些现有牌。 |
| `card_random` | `{"type":"card_random","count":1}` | 收益 | 从当前卡池随机给 `count` 张（1–3），直接入牌组。 |
| `repair_dead` | `{"type":"repair_dead","count":1}` | 收益 | 免费修复最多 N 个坏死格；不足则浪费；修好会尝试把仓库里的牌放回网格。 |
| `lose_card` | `{"type":"lose_card","count":1}` | 代价 | 从拥有的牌里**随机**收回 `count` 张（网格/仓库都可能）；没有牌时什么也不发生。 |
| `remove_card` | `{"type":"remove_card","key":"ECC","count":1}` | 代价 | 交出指定牌 `key` ×`count`（当前内容只用交出「纠错码」×1）。优先扣仓库/未放置的副本；牌不够时选项不可执行且零变化。 |
| `necro` | `{"type":"necro","count":1}` | 代价 | 随机把最多 N 个空闲格变成坏死格。 |

> `card`、`card_random` 的牌都来自现有 16 张牌，不新增卡牌定义。旧事件里的 `upgrade_card` 空壳已不再保留。

## 3. 不能做的效果

| 想做的效果 | 现状 |
|---|---|
| 升级卡 / `++` / 单卡升格 | ❌ 不能，`upgrade_card` 已退役 |
| 免伤、无敌、直接加护盾值、减伤、格挡 | ❌ 没有对应效果类型；可以给 `SHIELD` 牌让玩家在战斗里自己用 |
| 增伤、攻速、暴击、回能加速、时间停止等临时 Buff / Debuff | ❌ 没有持续时间/状态系统；只能给对应卡牌 |
| 直接回满工作内存、加恢复速度、加格子上限 | ❌ 没有对应效果类型 |
| 商店折扣、改商品价格 | ❌ 没有对应效果 |
| 自选移除某张牌（非指定 key 的自由选择） | ❌ 只有随机 `lose_card` 与指定 key 的 `remove_card` |
| 概率触发、条件分支、多回合持续代价/收益 | ❌ 效果都是即时结算 |
| 直接伤害/秒杀敌人、改 Boss 状态、传送、跳过战斗 | ❌ 事件效果只改玩家数值、牌组和坏死格 |

## 4. 当前内容的写法约定

- **16 个事件**：01–06 来自 #167 原文；07–16 是补充稿。15 个选择事件（34 个选项）进入随机池，每局按 seed 不重复抽 6 个；06《歌词》`in_pool: false`，固定在层出口（守卫 `g00`）前触发，无分支无数值效果。
- **每个选择事件恰好 1 个略赚选项**，其余全部略亏（按内容侧价值口径，见 `docs/RUNTIME_EVENT_STORIES_EXTRA.md` / PR 说明）。
- **代价全部非空**；收益可以为空（当前 6 个选项收益为「无」）。
- **同一事件内，各选项的代价种类两两不同、收益种类两两不同**（`card` 按具体牌名区分）。
- 同一张具体牌允许跨事件流转：`纠错码 ECC` 在 02「成交！」是代价，在 03「搜索『纠错码』」是收益；碎片、当前生命、生命上限、移速也都在不同事件里既可支出也可获得。
- **旧 4 个奖励**按 #142 基线恢复在 `rewards.json`：段 2/1/1，形式三选一 / 四选二 / 三选一 / 三选二；奖励没有代价、不给碎片。

## 5. 维护约定

- 新增/修改事件或奖励：只改 `memory_run/content/events/events.json`、`memory_run/content/rewards/rewards.json`，效果类型必须在第 2 节内。
- 想新增一种效果：不是改 JSON 就行，需要同时在 `memory_run/run/event_effects.py` 注册并实现、补对应运行时状态（若涉及战斗）、补测试，并更新本文件。
- 改完跑 `tools/event_content_test.py`、`tools/event_runtime_test.py`、`tools/mapgen_test.py` 和 `tools/run_all.py`。
