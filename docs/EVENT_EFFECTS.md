# 事件 / 奖励效果标准（人物交互重写 v2）

> 适用范围：`memory_run/content/events/events.json`、`memory_run/content/rewards/rewards.json`。
> 事实来源：`memory_run/run/event_effects.py`、`memory_run/content/plugin_pool.py` 与事件内容/运行时测试。
> 插件接口依据最新 main 的 `docs/PLUGIN_SYSTEM.md` v0.2（#175）：事件/奖励是纯数据效果；插件被授予后的触发效果属于插件运行时，不在事件 JSON 里直接写 `stat/buff/damage` 等。

## 1. 结算规则

- 事件选项用 `cost` / `gain` 数组；**代价必须非空**，收益可为空（当前 9 个选项为「无」）。奖励是纯收益，`cost` 必须为空。
- **原子事务**：数据非法、碎片不足、缺少指定牌、插件位满/重复插件、收益异常都整体回滚，零残留。
- 先执行全部代价，再执行全部收益。`hp`/`max_hp` 最低 1、回血不超上限；`speed` 最低 40；`shards` 不可为负；`plugin_capacity` 初始 4、上限 6；同一插件 ID 一局一枚。
- 事件/奖励直接可写的允许改动共 **13 种**：`hp / max_hp / speed / shards / card / card_random / upgrade_card / remove_card / lose_card / repair_dead / necro / grant_plugin / plugin_capacity`。当前 16 事件 + 4 奖励并集全覆盖（`event_content_test.py`）。

## 2. 效果表

| 类型 | JSON | 方向 | 说明 |
|---|---|---|---|
| `hp` | `{"type":"hp","delta":-4}` | 正负 | 当前生命；回血封顶，扣血最低 1。 |
| `max_hp` | `{"type":"max_hp","delta":5}` | 正负 | 上限；正数按旧上限补血再抬，负数夹紧当前生命，最低 1。 |
| `speed` | `{"type":"speed","delta":-4}` | 正负 | 移速，最低 40。 |
| `shards` | `{"type":"shards","delta":3}` | 正负 | 碎片；负数余额不足失败回滚。内容规定每次绝对值 ≤3。 |
| `card` | `{"type":"card","key":"ECC"}` | 收益 | 指定给一张现有基础牌；内容用到 `ECC/LOSSY/SWEEP/SHIELD/STRIKE/COMPRESS`。 |
| `card_random` | `{"type":"card_random","count":1}` | 收益 | 当前卡池随机 1–3 张直接入牌组。 |
| `upgrade_card` | `{"type":"upgrade_card"}`（可选 `key`） | 收益 | 把一张未升级牌设为 `Card.up=True`（++）。优先仓库/未落盘，其次牌组顺序；没有可升级牌时不产生变化。当前仅 16-B 与「备份」各用一次。 |
| `remove_card` | `{"type":"remove_card","key":"ECC","count":1}` | 代价 | 交出指定牌；优先仓库/未放置副本，不够失败回滚。 |
| `lose_card` | `{"type":"lose_card","count":1}` | 代价 | 随机收回拥有的牌；空牌组什么也不发生。 |
| `repair_dead` | `{"type":"repair_dead","count":1}` | 收益 | 免费修最多 N 个坏死格，不足浪费，修好尝试回填仓库牌。 |
| `necro` | `{"type":"necro","count":1}` | 代价 | 随机把最多 N 个空闲格变坏死格。 |
| `grant_plugin` | `{"type":"grant_plugin","id":"PLG_OPTIMIZER"}` 或 `{"pool":"runtime_plugin"}` | 收益 | v0.2 §4.2：一次授予 1 枚插件写入 `RunState.plugins`；未知/已装/池空/满位失败回滚。只许指定 `id` 或 `pool` 之一。 |
| `plugin_capacity` | `{"type":"plugin_capacity","delta":1}` | 收益 | v0.2 §4.4：`RunState.plugin_capacity` 加 N，初始 4、上限 6。 |

## 3. 插件目录与运行时边界

- `RunState.plugins`（有序已装 ID）与 `RunState.plugin_capacity` 已进 RunState、`mapsave` 快照与 `event_effects` 回滚快照。
- `memory_run/content/plugins/plugins.json`（schema 2）含 7 枚 v0.2 候选：`PLG_STATIC_INLINE 静态内联`、`PLG_MEM_DEFRAG 内存整理`、`PLG_CRON_WRITE 时基调度`、`PLG_COPY 复制`、`PLG_OPTIMIZER 编译器优化`、`PLG_OFFLINE_SYNC 离线同步`、`PLG_RECEIPT 事件回执`；`plugin_pool.py` 负责读取与 `grant_plugin` 候选解析。
- **边界**：v0.2 的插件触发运行时（passive/active/battle/time/event 等、复制、套装、换位、满位替换 UI）归 #175 的 B/Lead/A。本 PR 只交付 C 侧内容与入账接口；满位/重复时事件选项不可选；当前内容一局最多可授予 7 枚但只有选择扩容或替换才能全装，初始仍为 4。插件真实效果在 #175 合并后由运行时消费同一目录。
- `upgrade_card` 的 `Card.up`、存档、UI「++」已在 main 存在；当前 16 张牌的 ++ 战斗数值增强仍归 A/Lead 确认，事件层先按真实 API 设置 `up`，不伪造新卡。

## 4. 当前内容

- **16 个事件全部为三选一选择事件**，共 48 选项；无固定无分支《歌词》或 `exit_event`，16 篇全部进随机池，每局按 seed 不重复抽 6 个。
- 13 篇 `mode:"npc"`（`characters` 至少含「我」+有名有姓有目的的 NPC）；3 篇 `mode:"solo"`（05/06/12，不同风险回报）。
- 无净值列、无略赚/略亏字段；设计稿仅保留选项/选择前代价/选择前收益/选择后反馈。
- 同事件内各选项代价种类、收益种类（`card` 按牌名、`grant_plugin` 按插件 id）两两不同；碎片每次 ≤3；固定给牌只用现有牌。
- 奖励保留旧 id/段位/形式：`reward_link` 三选一（随机牌/插件静态内联/插件名额+1）；`reward_backup` 四选二（生命上限+8/升级一张牌/修复2格/护盾）；`reward_compile` 三选一（插件内存整理/插件名额+1/压缩牌）；`reward_last` **三选二**（随机两张牌/插件时基调度/插件名额+1；已移除有损爆发）。奖励纯收益、不给碎片。
- 卡牌升级仅保留两处：16「教官阿锋」的「请他开小灶，把一张牌锤炼到 ++」与「备份」的「升级一张已有的牌」；其余原升级位按要求改为插件奖励。
