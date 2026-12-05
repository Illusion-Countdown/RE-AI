# Git 地图设计规范

> 版本：1.0
> 状态：定稿
> Owner：Lead
> 适用范围：战斗关卡之外的局外路线层（ROADMAP v0.7「Git 地图」）

---

## 摘要

本规范定义《悬垂：内存远征》战斗关卡之外的推进层：玩家在一棵预先写好的 Git 提交树中移动，节点是房间，通关即提交；分叉与 `merge` 决定路线，`revert` 提供带代价的回滚，最终抵达右端守卫完成本层。规则同时约束运行时、存档、界面与内容数据结构。

---

## 1. 术语

| 术语 | 定义 |
|---|---|
| **commit** | 地图上的一个节点，代表一个房间或事件 |
| **HEAD** | 玩家当前位置，全局唯一 |
| **lane** | 一层中的纵向路线，本作每层 3 条 |
| **rank** | 节点在层内的纵向进度，0 为起点、8 为守卫 |
| **rung** | 预先写好的 lane 间横向连接，可免费通行 |
| **分叉口** | 具有多个出边的 commit |
| **merge** | 玩家主动技能：消耗 GOP，在视野内新增一条横向连接 |
| **revert** | 玩家主动技能：消耗 GOP，回滚到之前某个已通关 commit |
| **guardian** | 每层右端的守卫 Boss，层结算点 |
| **GOP** | Git 操作点，merge 与 revert 的统一消耗品 |
| **快照** | 某个 commit 通关时的完整状态，revert 的目标 |
| **路线** | 任意一条 `start → guardian` 的路径 |
| **房间** | commit 承载的内容单元，类型见第 7 节 |

> 战斗引用图使用 `node / edge`；地图使用 `commit / link`，两者不复用命名。

---

## 2. 设计目标与原则

### 2.1 目标

1. 在战斗之外提供有路线取舍的推进层，替代线性选关。
2. 用 Git 语义（commit / branch / merge / revert）构成玩法，而非仅作视觉包装。
3. 所有结算复用现有资源：HP、碎片、手牌、画质、坏死格、工作内存。
4. 三层结构：运行时层、应用层、内核层；规则一致，内容不同。
5. 数据驱动、可校验、可存档、可回滚、可在 2K 与 1080p 下阅读。

### 2.2 非目标

- 账号永久养成或跨局 meta 进度。
- 程序化生成地图。
- 完整 Git 语义（任意 checkout、cherry-pick、rebase、reset 任意历史）。
- 联机、支付、移动端。
- 地图编辑器纳入首版实现范围。

### 2.3 设计原则

- **引用图语法优先**：地图结构本身是图，节点与连接可被校验、可被回滚。
- **不新增资源条**：GOP 是唯一例外，且只作为计数，不新增操作键或第二货币。
- **单局可解释**：任何状态变化都能对应到一次提交、一次 merge 或一次 revert。
- **内容与骨架分离**：骨架由 Lead 维护，房间内容由内容 Owner 填充，占位不阻塞流程。
- **失败不软锁**：任何节点内容缺失或异常，都回退为占位行为，玩家始终能继续。

---

## 3. 核心循环

```text
标题
  └─ 初始选卡/整备
       └─ 进入第一层地图
            ├─ 到达节点 → 进入房间
            │     ├─ 战斗 / 事件 / 商店 / 惩罚 / Boss
            │     └─ 结算 → 回到地图（提交）
            ├─ 到达节点 → revert（回滚到已通关 commit）
            ├─ 通关后 → 走到下一个可达节点
            └─ 通关后 → merge（新增横向连接）
                 └─ 抵达 guardian → 层结算 → 下一层
                      └─ 三层完成 → 本局结算
```

### 3.1 应用状态机

| 状态 | 说明 | 出口 |
|---|---|---|
| `map` | 地图界面，等待玩家决策 | 进入节点 / merge / revert / 层结算 |
| `battle` | 战斗房 | 结算回地图 / 死亡 |
| `event` | 事件房 | 选项结算回地图 |
| `shop` | 商店房 | 离开回地图 |
| `punishment` | 惩罚房 | 选择惩罚后回地图 |
| `boss` | 路线 Boss / 守卫 | 结算回地图或层结算 |
| `prep` | 初始选卡、层间整备 | 进入地图 / 下一层 |
| `run_end` | 本局结束 | 回标题 |

- 每次进入房间前保存「到达快照」；每次房间结算后保存「提交快照」。
- 战斗中退出：回到该节点进入前的状态。

---

## 4. 地图结构

### 4.1 拓扑

每层为「双段透镜」结构：起点散开为 3 条 lane，第一段结束后汇入共享 Boss 闸门，再散开为第二段，最终汇入守卫。

```text
rank0        start
rank1-3      L1 / L2 / L3  各 3 个节点
rank4        BOSS-A（三线汇合闸门）
rank5-7      L1 / L2 / L3  各 3 个节点（L2 rank6 为 BOSS-B）
rank8        guardian
```

```text
                 L1: o─o─o ╲
                 L2: o─o─o ─ BOSS-A ─ L1: o─o─o
                 L3: o─o─o ╱            L2: o─o─BOSS-B─o
                                        L3: o─o─o
start ────────────────────────────────────────────── guardian
```

- `BOSS-A` 是所有路线的必经闸门。
- `BOSS-B` 位于第二段 L2，只有经过该节点的路线才会遇到。
- 两段内部的 lane 之间各有 2–3 条预置 rung。

### 4.2 参数

| 项 | 值 |
|---|---|
| lane 数 | 3 |
| 段数 | 2 |
| 每段每 lane 节点 | 3 |
| 每层唯一 commit | 21（start 1 + 第一段 9 + BOSS-A 1 + 第二段 9 + guardian 1） |
| 每条路线长度 | 9 个节点 |
| 预置 rung | 每段 2–3 条 |
| 三层总 commit | 63 |
| 视野 N | 3 |

### 4.3 三层

| 顺序 | 层 | 主题 | 内容来源 |
|---|---|---|---|
| 1 | 运行时层 Runtime | 引用、GC、类型、画质 | 现有内容重组 |
| 2 | 应用层 Application | 服务、会话、API、版本契约 | Phase 3 |
| 3 | 内核层 Kernel | 权限、句柄、调度、页表 | Phase 3 |

- 三层共用本规范的全部规则。
- 每层独立地图文件、独立视野、独立已通关状态。
- 层与层之间只继承牌组、碎片、GOP 与角色状态，具体见第 11 节。

### 4.4 路径与视野

- 路线长度为 9：`start + 3 + BOSS-A + 3 + guardian`。
- 视野规则：
  - 已到达过的节点常亮。
  - 从 HEAD 沿当前 lane 向前显示 3 个节点。
  - 位于 rung 端点时，额外显示相邻 lane 的下一个节点。
  - 分叉口显示全部直接子节点，供玩家选择。
- 视野外节点不可见、不可选、不可作为 merge 目标。
- revert 后视野恢复到目标快照，期间点亮的节点重新隐藏。

---

## 5. 移动规则

### 5.1 边的类型

| 类型 | 方向 | 费用 | 来源 |
|---|---|---|---|
| `path` | 向前一个 rank；起点 / BOSS-A / guardian 处允许换 lane | 免费 | 地图数据 |
| `rung` | 相邻 lane 之间、同 rank 双向 | 免费 | 地图数据 |
| `merge` | HEAD → 目标；同 rank 或 rank +1 | 1 GOP | 玩家技能 |

- 所有 `path` 边只能向前，禁止沿 `path` 回头。
- `rung` 与同 rank 的 `merge` 边为横向连接，可双向通行。
- 跨 rank 的 `merge` 边只允许 HEAD → 目标方向。
- 守卫没有出边。

### 5.2 两个决策点

**到达节点时：**

1. 进入：展开房间内容。
2. revert：消耗 2 GOP，回滚到任意已通关 commit。

**通关节点后：**

1. 移动到下一个可达节点（`path` 或 `rung`）。
2. merge：消耗 1 GOP，新增横向连接。

### 5.3 禁止项

- 禁止沿 `path` 反向移动；回头只能使用 revert。
- 禁止跨越未显示的节点。
- 禁止跨层移动。
- 禁止绕过 guardian 结束本层。
- 禁止在战斗、事件、商店结算过程中使用 merge 或 revert。

---

## 6. Git 操作

### 6.1 分叉与 rung

- 分叉口由地图数据的多条出边构成，玩家免费选择。
- rung 是地图数据中写好的 lane 间连接，走到端点即可通行。
- rung 只连接相邻 lane：L1↔L2、L2↔L3；L1 与 L3 不直接相连。
- rung 不消耗资源，不受视野限制（但两端必须在视野内才可见）。

### 6.2 merge

**定义**：玩家主动在视野内新增一条横向连接，制造原本不存在的分岔。

| 项 | 规则 |
|---|---|
| 费用 | 1 GOP |
| 可用时机 | `map` 状态，到达节点后或通关后 |
| 目标范围 | 视野内、相邻 lane 的 commit |
| 目标 rank | 等于 HEAD 的 rank，或 HEAD 的 rank + 1 |
| 禁止目标 | `start`、`guardian`、`boss`、已通关节点、已有连接 |
| 禁止方向 | 不能指向祖先节点；不能产生回到低 rank 的边 |
| 连接范围 | 必须位于同一段内，不能跨 BOSS-A 闸门 |
| 效果 | 新增一条运行时 `merge` 边，HEAD 可沿其移动 |
| 持久性 | 保留到被 revert 回滚 |
| 失败处理 | 目标非法时不扣除 GOP，给出提示 |

- 允许多次使用，每次独立计费。
- 同一对节点之间不能重复建边。
- merge 边不写回地图文件，只存在于本局运行状态。

### 6.3 revert

**定义**：玩家回滚到之前某个已通关 commit，撤销该点之后的一切变化。

| 项 | 规则 |
|---|---|
| 费用 | 2 GOP |
| 可用时机 | `map` 状态，到达节点、进入房间前 |
| 目标 | 任意已通关 commit，包括 `start` |
| 恢复内容 | RunState、地图状态（HEAD / 已访问 / 已通关 / merge 边）、GOP、道具、RNG、视野 |
| 扣除方式 | 先恢复目标快照，再从恢复后的 GOP 中扣除 2 点 |
| 目标要求 | 目标快照的 GOP 必须 ≥ 2 |
| 禁止时机 | 战斗中；guardian 结算后 |

- 每个 commit 保存一份完整快照；`start` 也保存。
- RNG 随快照恢复：回滚后重打同一节点，随机结果与首次一致。
- revert 之后，目标点之后的所有通关、奖励、惩罚、merge 边、视野全部消失。
- 玩家可以从目标点重新选路，包括此前未走的 lane、rung 或新建 merge。
- 术语说明：本机制在 Git 语义上对应 `reset --hard`；玩家界面统一称「回滚 / revert」。

### 6.4 GOP（Git 操作点）

| 项 | 规则 |
|---|---|
| 初始值 | 3 |
| 上限 | 9 |
| 获取 | 商店购买、事件奖励 |
| 消耗 | merge 1 点；revert 2 点 |
| 显示 | 地图 HUD 计数 |
| 回滚 | 属于快照的一部分，随 revert 恢复 |

- GOP 是本作唯一新增的资源计数，属于对「不新增资源条」约束的显式例外。
- GOP 不设独立背包格，不新增操作键。
- GOP 不足时，对应操作按钮置灰并显示所需数量。

### 6.5 防绕过与防软锁

- **Boss 闸门**：BOSS-A 为三线共享节点，merge 禁止跨段，因此无法跳过。
- **守卫收束**：所有第二段末端节点都有指向 guardian 的边，不存在死路。
- **可达性**：任何 commit 都能从 start 到达，guardian 从任何节点都可到达。
- **内容异常**：房间数据缺失或加载失败时，按占位节点处理，玩家可继续。
- **资源耗尽**：GOP 为 0 时仍可沿既有边前进，不会卡死。

---

## 7. 房间

### 7.1 类型

| 类型 | 内容 | 结算 |
|---|---|---|
| `start` | 起点，无内容 | 直接提交 |
| `battle` | 普通战斗房 | 战斗胜利后提交 |
| `event` | 事件房，2–4 个选项 | 选择后提交 |
| `shop` | 商店房，购买卡牌 / GOP | 离开后提交 |
| `punishment` | 惩罚房，强制选择一项惩罚 | 选择后提交 |
| `boss` | 路线 Boss，战前 3 选 1 buff | 胜利后提交 |
| `guardian` | 层守卫，战前 3 选 1 buff | 胜利后本层结算 |

### 7.2 每层分配

21 个唯一节点中的 19 个内部节点分配如下：

| 类型 | 数量 |
|---|---:|
| battle | 8 |
| event | 5 |
| shop | 2 |
| punishment | 2 |
| boss | 2 |
| **合计** | **19** |

`start` 与 `guardian` 单独计算。具体摆位见 13.3 的基准布局。

### 7.3 战斗房

- 数据字段指向一张战斗关卡 JSON，复用现有 `content/levels/*.json`。
- 战斗规则、敌人、奖励与现有战斗层一致。
- 胜利后回地图并提交；失败进入 REF 重试流程。
- 内容未就绪时使用 `custom_01` 占位。

### 7.4 事件房

- 触发一个事件，展示标题、正文与 2–4 个选项。
- 每个选项必须写明代价与结果，不允许无代价纯收益。
- 事件可以影响卡牌、属性、规则、GOP、碎片、画质、坏死格。
- 具体内容由 Issue #81「局外模块与事件」提供，本规范只定义宿主与数据格式。

### 7.5 商店房

- 出售卡牌与 GOP，可复用现有商店代码与界面。
- 商品池按层配置，价格使用碎片。
- 允许卖出卡牌；不允许出售 GOP。
- 离开商店即提交。

### 7.6 惩罚房

**定义**：强制负面节点，不进行战斗。

流程：

1. 进入后展示 2–3 个惩罚选项，例如：
   - 画质上限 -10；
   - 新增 1 个坏死格；
   - 失去 20 碎片（碎片不足时按失去 1 张随机手牌结算）；
   - 本层下一场战斗工作内存回复 -1。
2. 玩家必须选择一项承受。
3. 每个选项提供一次「化解」机会，花费碎片或 GOP；化解后不承受该项惩罚。
4. 选择完成即提交。

设计约束：

- 惩罚必须作用于现有资源，不引入新负面状态条。
- 惩罚房通常位于高风险 lane，玩家可通过分叉或 rung 绕开。
- 惩罚不可导致直接死亡：HP 惩罚最低保留 1 点。

### 7.7 Boss 与守卫

- 每层 2 个路线 Boss：`BOSS-A` 为共享闸门，`BOSS-B` 位于第二段 L2。
- `guardian` 位于 rank8，所有路线终点，击败后本层结束。
- Boss 与守卫均使用现有战斗系统，复用敌人/Boss 机制。
- 守卫结算后禁止 revert，直接进入层间流程。

### 7.8 Boss buff

- 进入 Boss 或守卫房间前，从本层 buff 池中 3 选 1。
- 只对该场战斗生效，战斗结束即失效。
- 免费选择，不可 reroll，不可放弃。
- 同一场战斗只允许一个 buff。
- buff 属于战斗修正器，首版实现 3–5 个硬编码效果，例如：
  - 玩家移动速度 +20%；
  - 每第三次 CUT 不消耗工作内存；
  - 画质不会低于 30%。
- 数据字段：Boss 节点通过 `buff_pool` 指向本层 buff 池。

---

## 8. 事件系统

### 8.1 数据结构

```json
{
  "id": "dirty_merge",
  "title": "未提交的变更",
  "body": "工作区里有一段没有提交的修改……",
  "options": [
    {
      "id": "merge",
      "label": "合并",
      "cost": {"type": "quality_cap", "value": 10},
      "effects": [{"type": "add_card", "pool": "random"}]
    },
    {
      "id": "revert",
      "label": "回滚",
      "cost": {"type": "discard_card", "count": 1},
      "effects": [{"type": "add_shards", "value": 30}]
    }
  ]
}
```

### 8.2 事件类型

| 类型 | 特征 | 示例 |
|---|---|---|
| 交易 | 用资源换资源 | 用画质换卡牌 |
| 帮助 | 帮助 NPC，延迟结算 | 修好一个进程，下一层获得奖励 |
| 风险 | 概率成功/失败 | 赌一次 GC，成功得卡，失败掉血 |
| 叙事 | 展示世界观，附带小效果 | 读取旧日志，获得线索 |
| 规则 | 修改本层/本局规则 | 本层 GC 伤害减半 |

### 8.3 效果类型

| 效果 | 作用对象 |
|---|---|
| `add_card` | 手牌/牌组 |
| `special_card` | 获得唯一特殊卡 |
| `stat` | HP、速度、工作内存回复等 |
| `rule` | 本层或本局规则 |
| `gop` | Git 操作点 |
| `shards` | 碎片 |
| `quality` | 画质上限/当前值 |
| `necro` | 坏死格 |

- 所有效果必须能映射到现有资源。
- 不允许引入新货币或新资源条。

### 8.4 占位规则

- 节点可标记 `status: "placeholder"`。
- 进入占位节点时展示「内容待补」，确认后直接回地图，无奖励无惩罚。
- 占位节点必须能正常提交、存档、回滚。

---

## 9. 经济与奖励

| 资源 | 来源 | 用途 |
|---|---|---|
| 碎片 | 战斗、事件、商店卖出 | 商店、修复、惩罚化解 |
| 手牌 | 战斗奖励、事件、商店 | 构筑 |
| GOP | 商店、事件 | merge / revert |
| HP | 事件、层间恢复 | 生存 |
| 画质 / 坏死格 | 战斗、事件、惩罚 | 战斗状态 |

规则：

- 不新增货币。
- 商店同时出售卡牌与 GOP。
- GOP 不可卖出。
- 事件奖励与惩罚必须成对出现，不允许纯收益选项。

---

## 10. 存档

### 10.1 存档位

- 单存档位，不提供手动多存档。
- 路径：`save/run.json`。
- 文件不纳入版本控制，Phase 0 将其加入 `.gitignore`。

### 10.2 保存时机

- 到达节点时（到达快照）。
- 房间结算时（提交快照）。
- 返回地图、进入层间、退出游戏时。

### 10.3 存档内容

| 字段 | 说明 |
|---|---|
| `version` | 存档版本号 |
| `seed` | 本局种子 |
| `layer_index` | 当前层 |
| `run` | RunState 序列化数据 |
| `map` | HEAD、已访问、已通关、GOP、merge 边、全部快照 |
| `rng` | RNG 状态 |

- 快照数量上限等于层内 commit 数，单份体积很小，整体可控。
- 读档失败或版本不兼容时回标题并提示，不崩溃。
- 战斗中退出：恢复到该节点进入前。

---

## 11. 层间与死亡

### 11.1 层间

- 新局在进入第一层地图前进行一次初始选卡与整备；进入地图后不再全局重选，只在层间整备。
- 击败 guardian 后进入层间结算。
- 继承：牌组、碎片、GOP、角色状态。
- HP 恢复到最大值的 70%。
- REF 重置为 3。
- 层间提供一次整备与商店，玩家可重新编排牌组后进入下一层。
- 每层地图独立保存视野与已通关状态。

### 11.2 死亡

- HP 归零或 REF 耗尽时，本局结束。
- 本局结束后存档标记为结束，可回到标题开始新局。
- 不存在账号级永久成长或跨局继承。

---

## 12. REF 重试与 revert 对照

| 机制 | 触发 | 作用范围 | 代价 | 奖励处理 |
|---|---|---|---|---|
| REF 重试 | 战斗死亡 | 只重打当前房间 | 1 REF | 保留 |
| revert | 玩家主动 | 回滚到任意已通关 commit | 2 GOP | 全部撤销 |

- REF 重试保留地图位置与已获得内容。
- revert 撤销目标点之后的所有变化。
- 两者入口、提示与确认文案必须明确区分，避免误用。

---

## 13. 数据 schema

### 13.1 地图文件

路径：`memory_run/content/maps/<layer_id>.json`

以下为结构片段，完整文件包含 21 个 commit。

```json
{
  "schema": 1,
  "id": "layer_runtime",
  "layer": "runtime",
  "title": "运行时层",
  "start": "c00",
  "guardian": "g00",
  "lanes": ["L1", "L2", "L3"],
  "commits": [
    {"id": "c00", "type": "start", "lane": "L2", "rank": 0},
    {"id": "a1", "type": "battle", "lane": "L1", "rank": 1, "level": "custom_01"},
    {"id": "b1", "type": "event", "lane": "L2", "rank": 1, "event": "dirty_merge"},
    {"id": "a2", "type": "battle", "lane": "L1", "rank": 2, "level": "custom_01"},
    {"id": "a3", "type": "event", "lane": "L1", "rank": 3, "event": "dirty_merge"},
    {"id": "a4", "type": "boss", "lane": "L2", "rank": 4, "boss": "gc_core", "buff_pool": "runtime_boss"},
    {"id": "g00", "type": "guardian", "lane": "L2", "rank": 8, "boss": "runtime_guardian", "buff_pool": "runtime_boss"}
  ],
  "links": [
    {"from": "c00", "to": "a1", "kind": "path"},
    {"from": "c00", "to": "b1", "kind": "path"},
    {"from": "a1", "to": "b1", "kind": "rung"},
    {"from": "a1", "to": "a2", "kind": "path"},
    {"from": "a2", "to": "a3", "kind": "path"},
    {"from": "a3", "to": "a4", "kind": "path"}
  ]
}
```

### 13.2 字段约束

| 字段 | 类型 | 约束 |
|---|---|---|
| `schema` | int | 必填，当前为 1 |
| `id` | string | 层内唯一 |
| `layer` | string | `runtime` / `application` / `kernel` |
| `start` / `guardian` | string | 必须指向存在的 commit |
| `lanes` | string[] | 顺序即布局顺序 |
| `commits[].id` | string | 全图唯一 |
| `commits[].type` | enum | 见 7.1 |
| `commits[].lane` | string | 必须属于 `lanes` |
| `commits[].rank` | int | 0–8 |
| `commits[].status` | string | 可选，`placeholder` 表示占位 |
| `commits[].level` | string | `battle` 必填；`placeholder` 可省略 |
| `commits[].event` | string | `event` 必填 |
| `commits[].pool` | string | `shop` 必填 |
| `commits[].boss` | string | `boss` / `guardian` 必填 |
| `commits[].buff_pool` | string | `boss` / `guardian` 必填 |
| `links[].from` / `to` | string | 必须指向存在的 commit |
| `links[].kind` | enum | `path` / `rung` |

### 13.3 第一层基准布局

| rank | L1 | L2 | L3 |
|---:|---|---|---|
| 0 | | start | |
| 1 | battle | event | battle |
| 2 | battle | shop | event |
| 3 | event | battle | punishment |
| 4 | | BOSS-A | |
| 5 | battle | event | battle |
| 6 | battle | BOSS-B | shop |
| 7 | punishment | event | battle |
| 8 | | guardian | |

预置 rung：

- L1 rank2 ↔ L2 rank2
- L2 rank2 ↔ L3 rank2
- L1 rank5 ↔ L2 rank5
- L2 rank6 ↔ L3 rank6

### 13.4 运行时数据

merge 边只存在于运行状态，结构：

```json
{
  "created_links": [
    {"from": "a3", "to": "b3", "kind": "merge"},
    {"from": "c6", "to": "b7", "kind": "merge"}
  ]
}
```

---

## 14. 校验规则

`tools/map_test.py` 必须覆盖以下检查：

1. 所有 id 唯一，`start` 与 `guardian` 存在。
2. 所有 commit 可从 start 到达。
3. guardian 可从 start 到达，且是唯一终点。
4. 除 start 外每个 commit 至少一条入边。
5. 除 guardian 外每个 commit 至少一条出边。
6. 不存在孤立节点与死路。
7. `path` 边只能连接相邻 rank（rank +1）。
8. `rung` 边只能连接相邻 lane、相同 rank。
9. 任意 start → guardian 路径经过 1–2 个 `boss` commit。
10. `boss` / `guardian` 的 `buff_pool` 存在。
11. `placeholder` 节点允许存在且可结算。
12. 地图加载后能与存档、回滚正常协作。

---

## 15. 运行时接口

`RunState` 持有地图对象，字段与接口如下：

```python
run.map.head              # 当前 commit id
run.map.visited           # 已到达的 commit 集合
run.map.cleared           # 已通关的 commit 集合
run.map.gop               # 当前 GOP
run.map.created_links     # merge 边列表
run.map.snapshots         # commit id -> 快照
```

```python
run.map.reachable()            # 当前可走的 commit（path + rung + merge）
run.map.visible()              # 视野内的 commit
run.map.enter(cid)             # 到达节点，返回房间数据
run.map.complete(cid)          # 通关并保存提交快照
run.map.can_merge(target)      # 返回 bool 与原因
run.map.merge(target)          # 消耗 1 GOP，新增 merge 边
run.map.can_revert(target)     # 返回 bool 与原因
run.map.revert(target)         # 恢复快照并扣除 2 GOP
```

契约：

- `enter` 只能作用于 `reachable()` 中的节点。
- `complete` 之后 HEAD 才前移。
- `merge` 失败不得修改 GOP 与地图状态。
- `revert` 成功后，HEAD 回到目标 commit，`cleared` 与 `created_links` 与快照一致。
- 所有接口对非法输入返回失败并给出可读原因，不抛未捕获异常。

---

## 16. 地图界面

### 16.1 布局

- 逻辑画布 2560×1440；1080p 按 0.75 等比缩放，沿用现有显示底座。
- 自动布局：x 由 rank 决定，y 由 lane 决定；lane 之间等距纵向排开。
- BOSS-A 位于水平中线，作为视觉上的收束点。
- 不写死节点坐标；需要时用 `pos` 字段覆盖。

### 16.2 节点表现

| 状态 | 表现 |
|---|---|
| 当前 HEAD | 高亮、呼吸光、指针标记 |
| 已通关 | 实心、对勾、降低亮度 |
| 可到达 | 正常亮度，边框高亮 |
| 视野内不可达 | 暗色，降低透明度 |
| 视野外 | 不绘制 |

- 节点显示类型图标、短标签与颜色；颜色不作为唯一区分手段。
- 路线边为实线；rung 为虚线；merge 边为高亮虚线。
- 已通关路径与当前可选路径使用不同线宽。

### 16.3 HUD

- 左上：层名与层序号。
- 右上：HP、碎片、GOP。
- 底部：操作提示（进入 / revert / merge）。
- 房间内保留现有战斗 HUD 与结算界面。

### 16.4 交互

- 鼠标点击可达节点进入。
- 悬停显示节点类型、内容摘要与预计奖励。
- merge 先选择目标、预览连线，再确认；非法目标不高亮。
- revert 打开可回滚 commit 列表，显示目标点的 HP/碎片/GOP，确认后执行。
- 键盘：方向键切换可达节点，Enter 确认，Esc 返回。
- 所有按钮点击热区与视觉边界一致。

### 16.5 可访问性

- 类型区分同时使用图标、文字与颜色。
- 正文不小于 18px，标签不小于 14px。
- 关键操作有二次确认，避免误触 revert。

---

## 17. 内容生产与占位

- 骨架与接口由 Lead 维护；房间内容由对应 Owner 填充。
- 战斗房复用 `content/levels/*.json`；内容未就绪时统一指向 `custom_01`。
- 事件、商店池、Boss buff 以数据文件提供，代码只读数据。
- 占位节点标记 `status: "placeholder"`，行为见 8.4。
- 内容补齐不修改 schema 与运行时接口。
- 地图编辑器在 Phase 3 交付；Phase 1–2 使用手写 JSON + 校验器。

---

## 18. 分期与分工

| 阶段 | 交付 | Owner |
|---|---|---|
| Phase 0 | 地图 schema、校验器、`RunState` 地图状态、存档、快照、占位契约 | Lead |
| Phase 1 | 第一层 21 节点数据、地图界面、完整流程、2K 适配 | Lead + B + C |
| Phase 2 | 战斗关、事件、商店池、Boss buff 内容 | C / 需求方；A 提供战斗钩子 |
| Phase 3 | 第二、三层内容与地图编辑器 | 全员 |

依赖：

- 事件与模块内容：Issue #81。
- 战斗节点：现有 level JSON。
- Boss buff：战斗修正器接口，由 A 提供。

---

## 19. 测试与验收

### 19.1 自动化测试

| 测试 | 覆盖 |
|---|---|
| `tools/map_test.py` | schema、可达性、无死路、Boss 数量、rung 合法性 |
| `tools/flow_test.py` | 标题 → 地图 → 房间 → 回地图 → 守卫 |
| `tools/save_test.py` | 存档写入、读取、版本不兼容、损坏处理 |
| `tools/revert_test.py` | 快照恢复、GOP 扣除、视野与 merge 边回滚 |
| `tools/run_all.py` | 全量回归 |

### 19.2 Phase 1 验收

- [ ] 标题 → 初始选卡 → 第一层地图。
- [ ] start 到 guardian 可完整通关。
- [ ] 8 个战斗节点、5 个事件节点、2 个商店、2 个惩罚、2 个 Boss 均可进入并结算。
- [ ] 视野符合 4.4；rung 可免费切换 lane。
- [ ] merge 合法目标可建边并移动；非法目标不扣 GOP。
- [ ] revert 可回滚到任意已通关 commit，状态、奖励、惩罚、连接、视野全部恢复。
- [ ] 自动存档可续玩；读档失败不崩。
- [ ] 2K 下地图与文字不裁切；1080p 0.75 不破版。
- [ ] `tools/run_all.py` 全绿。

### 19.3 全量验收

- [ ] 三层可通，层间继承正确。
- [ ] 每层任意路线经过 1–2 个路线 Boss。
- [ ] Boss buff 只影响该场战斗。
- [ ] 所有房间内容替换占位后不需要改接口。

---

## 20. 风险与应对

| 风险 | 影响 | 应对 |
|---|---|---|
| 内容量过大 | 63 个 commit、约 30 场战斗 | Phase 1 只做第一层；占位 + 复用先跑通 |
| revert 实现复杂 | 状态不一致、存档膨胀 | 统一快照结构；单测覆盖每个 commit |
| merge 破坏路线约束 | 跳过 Boss 或产生死路 | 禁止跨段、禁止连 Boss；校验器兜底 |
| 2K 地图可读性 | 节点密集、文字裁切 | 自动布局 + 最小字号 + 缩放预览 |
| 事件内容缺失 | 流程卡住 | 占位节点 + 统一回退行为 |
| 存档损坏 | 玩家进度丢失 | 版本号、原子写入、失败回标题 |

---

## 21. 不做

- 程序化生成地图与房间。
- 完整 Git 操作（任意 checkout、cherry-pick、rebase、reset）。
- 账号永久成长、跨局 meta 进度。
- 新资源条、新操作键、第二货币。
- 4K 专用布局。
- 多存档位与云存档。
