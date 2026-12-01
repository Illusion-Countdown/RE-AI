# 协作 Issue 与通知规范

> 适用：A / B / C / D、Lead，以及替他们工作的 AI agent。
> 目标：需求直接找 Owner，不经过 Lead 传话；父 Issue 管契约，子 Issue 管执行和通知。

---

## 0. 三条硬规则

1. **父 Issue 不 @A/B/C/D**。父 Issue Assign 给提需求的人自己，并加入 Project；队友的通知下沉到子 Issue。
2. **只有公共接口、事件总线、跨 Owner 决策、功能做不做、Owner 路由才 @lead**。事件名按 [`EVENT_NAMING.md`](EVENT_NAMING.md) 自己定，不需要 Lead 审批。
3. **一个子 Issue = 一个 Owner + 一个目录 + 一个 PR**。子 Issue Assign 给 Owner，不加入 Project；需要别人配合时，再开一个子 Issue。

---

## 1. 角色

| 标记 | 成员 | 负责 | 典型目录 |
|---|---|---|---|
| **A 战斗与测试** | ZxYxFz0721 | 引用图、GC、卡牌动作、敌人/Boss 机制、房间刷怪逻辑、战斗测试 | `battle/`、`core/`、`content/encounters.py`、`tools/` 战斗测试 |
| **B UI 与表现** | Aemeath-Y | 渲染、HUD、整备、商店界面、FX、音频、UI/音频测试 | `ui/`、`platform/audio.py` |
| **C 内容与经济** | wzy071226 | 卡牌数据、房间排布、事件、商店/经济、关卡编辑器 | `content/`、`run/runstate.py`、`tools/level_editor.py` |
| **D 角色与叙事** | mikusukia | 角色形象、美术、视觉规范、角色技能概念、世界观/剧情 | `assets/`、`docs/worldbuilding/` |
| **Lead 接口与验收** | Illusion-Countdown | 文档、公共接口、事件总线、架构、CI、合并顺序、最终验收 | `app.py`、`const.py`、`docs/`、根文档 |

实际 GitHub 用户名以仓库协作者为准；正文写 `Owner: B`，通知用 GitHub 右侧的 **Assignees** 指派，不要靠正文 @。

- **父 Issue**：Assign 给**提需求的人自己**，加入 **Project**；父 Issue 不放执行 Owner。
- **子 Issue**：Assign 给**执行 Owner**，**不加入 Project**。

### 1.1 Issue 标题格式

统一写成：

```text
[A/B] 简短标题
```

规则：

- `[]` 是**大致分工**，不是 Assignee 的替代。
- 主 Owner 写在最前：`[B/C]` 表示 B 主、C 协助。
- 跨角色最多列 2–3 个；跨全队的 Epic 用 `[A/B/C/D]`。
- 实际 Assignee 仍然在 GitHub 右侧设置。
- 标题里不要 @ 人；标题里的 @ 不会触发通知。
- 标题只写“谁大致负责”，具体任务、验收和依赖写在正文。

示例：

```text
[B] 分裂逻辑与事件发送
[A/B] 扩展战斗卡：优先改变引用图结构
[B/C] 局外 Git 提交图：路线、分支与合流
[C/B] DeepSeek：战斗形象与特殊机制
[A/B/C/D] 应用层垂直切片
```

---

## 2. 先判断用哪种 Issue

```text
只动一个角色（A/B/C/D 之一）
  → 直接开一个子 Issue，Assign 给 Owner
  → 不需要父 Issue

动两个以上角色
  → 先开父 Issue
  → 再给每个角色开一个子 Issue
  → 父 Issue 只放链接和验收，不 @队友
```

单点需求没有父 Issue 时，子 Issue 写：

```text
Parent: 无（单点需求）
Assignee: Owner
Project: 不加入
```

---

## 3. 父 Issue 模板

```text
标题：[A/B/C] 新敌人：<名字>

Assignee: 你自己（提需求的人）
Project: 加入

## 目标
敌人死亡时 20% 分裂成 2 个最大生命 30% 的小怪；被击中不分裂。

## 非目标
不做 Boss 分裂；不做小怪连锁分裂。

## 事件契约
事件名：ENEMY_SPLIT_ON_DEATH
发送方：B
监听方：C（特效）/ D（音效）
payload：source_id, x, y, child_count
注册人：B，只改 memory_run/events.py

事件总线已存在，按每场战斗独立创建；
事件叫什么名字，B 按 docs/EVENT_NAMING.md 自己定，不用问 Lead；
只有改总线接口/公共 API 才 @lead。

## 子任务
只写编号和 Owner，不写 @。
子 Issue 创建后 Assign 给对应 Owner，不加入 Project：
- [ ] #子1 [A] 数值与内容（Owner: A）
- [ ] #子2 [B] 逻辑与事件（Owner: B）
- [ ] #子3 [C] 粒子与飘字（Owner: C）
- [ ] #子4 [D] 测试与音频（Owner: D）

## 验收
- [ ] 死亡触发，击中不触发
- [ ] 小怪可攻击、可死亡、不连锁
- [ ] 事件只发一次；没有监听方时不报错
- [ ] python tools/run_all.py 通过

## 需要 Lead 决策
没有就删掉本节；有才写：
@lead 本次是否引入事件总线？不引入的话 B 先用直接回调。
```

父 Issue 由提需求的人自己持有：**Assignee 填你自己，加入 Project**。不要指派给 Lead 当实现者；执行 Owner 只在子 Issue 被 Assign，子 Issue 不进 Project。

---

## 4. 子 Issue 模板

```text
标题：[B] 分裂逻辑与事件发送

Parent: #父
Assignee: B
Project: 不加入

## 具体实现
1. 敌人死亡时掷 20% 概率。
2. 成功生成 2 个小怪，最大生命为原敌人 30%。
3. 发送 ENEMY_SPLIT_ON_DEATH。

## 事件契约
事件名：ENEMY_SPLIT_ON_DEATH
角色：发送方
payload：source_id, x, y, child_count
注册：memory_run/events.py

没有事件就写：无。

## 验证
- 概率改 100% 连续击杀，每次生成 2 只
- 概率改 0%，从不生成
- 监听方断开时不崩

## 不做
不改 UI 特效，不改音频，不做 Boss。
```

规则：

- 一个子 Issue 一个 Owner、一个目录、一个 PR。
- 在 GitHub 右侧 Assign 给 Owner；`Assignee` 本身就是通知，不要再在正文 `@B`。
- 子 Issue 需要别人 review，才在**子 Issue**里 @ 那个人。
- 需要另一个角色配合：另开子 Issue，不在当前子 Issue 里顺手改。

仓库提供了子 Issue 表单：新建 Issue 时选择 **“协作子任务”**。

---

## 5. 事件契约

每个涉及跨层通信的子 Issue 都写：

| 字段 | 写什么 |
|---|---|
| 事件名 | 按 `DOMAIN_ACTION[_STATE]`，例如 `ENEMY_SPLIT_ON_DEATH` |
| 发送方 | 谁产生这个事实，例如 B |
| 监听方 | 谁消费，例如 C / D |
| payload | 字段名和含义，例如 `source_id, x, y, child_count` |
| 注册人 | 通常就是发送方，只改 `memory_run/events.py` |

规则：

- 事件名由发送方按 [`EVENT_NAMING.md`](EVENT_NAMING.md) 自己定，**不需要 Lead 审批**。
- 监听方不要自己轮询状态；监听同一个事件。
- 总线已存在：`App.start_battle()` 每场创建独立 `EventBus`；不要新增全局总线。
- 只有修改总线接口/公共 API 才 `@lead`，不是决定名字。
- 没有跨层通信就写 `无`，不要为了凑模板硬造事件。

---

## 6. @lead 的边界

### 不知道找谁

1. 先看上面的角色表和 [`DEVELOPMENT.md`](DEVELOPMENT.md) 的文件所有权。
2. 还是不确定：**找 Lead 或 AI 助手帮你路由**，不要猜 Owner，也不要把子 Issue 空着。
3. 属于“这个功能到底做不做、值不值得做、优先级多高”：`@lead`，由 Lead 决定。

### 应该 @lead

- 功能做不做、范围、优先级
- 不知道该找哪个 Owner，需要路由
- 新增/修改事件总线、公共 API、跨层数据结构
- A/B/C 三个目录都要改的 schema
- 两个 Owner 对语义有冲突
- 范围、优先级、合并顺序冲突
- 子 Issue 被阻塞，且 Owner 之间无法决定

### 不应该 @lead

- 事件叫什么名字
- 子 Issue 内部怎么实现
- UI 用哪种粒子、音效音量
- 测试怎么写
- 单个 Owner 自己目录里的普通改动

`@lead` 必须写清：

```text
@lead 需要决定：<具体问题>
选项：A / B
阻塞点：<不决定的话谁做不了什么>
```

不要只写“@lead 看一下”。

---

## 7. 队友互相提 Issue 的流程

```text
1. 提需求的人先搜现有 Issue，确认不重复。

2. 判断单角色还是多角色：
   - 单角色：直接开子 Issue，Assign 给 Owner，不进 Project。
   - 多角色：先开父 Issue，再开子 Issue。

3. 父 Issue 写目标、非目标、事件契约、验收；
   Assign 给你自己，加入 Project。
   子任务只放子 Issue 编号和 Owner，不放 @。

4. 每个子 Issue 写 Parent、具体实现、事件契约、验证、不做；
   Assign 给对应 Owner，不加入 Project。
   事件名由发送方自己定。

5. Owner 在自己分支实现，PR 写 Parent: #父。
   一个 PR 只做一件事。

6. PR 合并后关子 Issue；
   所有子 Issue 关闭后，关父 Issue。

7. 代码合并后，由父 Issue Owner 给 D 开文档 Issue；
   单点需求由代码作者开；父 Owner 不在时，由最后一个合并的子任务 Owner 兜底。
   Lead 只在没人持有父 Issue 或跨多个父任务时兜底，不默认代写。
```

互相提需求的例子：

```text
B 要 C 做分裂特效：
B 直接开 [C] 子 Issue，Assign 给 C，不需要通过 Lead。

C 发现需要 B 暴露事件：
C 直接开 [B] 子 Issue，Assign 给 B。

只有要改事件总线、公共接口、跨 Owner schema 时，才 @lead。
```

---

## 8. PR 规则

PR 描述至少包含：

```text
## 改了什么
## 为什么
## 事件契约
## 怎么测
## 影响范围
## 关联 Issue

Parent: #父
```

要求：

- 一个 PR 只做一件事；子 Issue 的 PR 只改这个子 Issue 的范围。
- UI 改动附截图。
- 代码改动跑 `python tools/run_all.py`。
- 不在 PR 里顺手改别人的目录。
- 作者和 agent 都不自行合并；合并由用户决定。

---

## 9. 完成与 D 的文档 Issue

代码 PR 合并后再开 D 的文档 Issue。

**谁开：优先父 Issue Owner。Lead 不默认代写。**

- 有父 Issue：父 Owner 在所有子 PR 合并后，汇总成**一个** D Issue，不要每个子 PR 各开一个。
- 单点需求（无父 Issue）：由代码作者开。
- 父 Owner 不在：由最后一个合并的子任务 Owner 兜底。
- Lead 只在两种情况下兜底：父 Issue 没人持有，或这次改动跨多个父 Issue、需要统一收口。
- 如果文档必须和代码同一个 PR 合并，就把 D 作为**合并前**的子 Issue，而不是合并后补。

```text
标题：[D] 整理分裂者相关文档

Parent/PR: #父 / #PR
Assignee: D
Project: 不加入

## 改了什么
- 新增敌人“分裂者”
- 死亡 20% 分裂，小怪最大生命 30%
- 新增事件 ENEMY_SPLIT_ON_DEATH

## 需要更新
- docs/CONTENT.md：敌人、房间、事件
- CHANGELOG.md：新增内容
- README.md：如果玩法说明受影响

## 验收
- 文档与合并后的代码一致
- 不写 CSV 之类当前仓库不存在的实现
```

---

## 10. Assignee、Project 与通知矩阵

| 对象 | Assignee | Project | 通知方式 |
|---|---|---|---|
| 父 Issue | 提需求的人自己 | **加入** | 不 @队友；用 Project 跟踪进度 |
| 子 Issue | 对应的执行 Owner | **不加入** | Assignee 就是通知；权限不够才在子 Issue 里 @ |
| Lead | 不默认 Assign | 不默认加入 | 只在需要决策时 `@lead`，写清问题、选项、阻塞点 |
| A/B/C/D | 只在子 Issue 被 Assign | 子 Issue 不进 Project | 不靠父 Issue 群 @ |

---

## 11. Agent 执行清单

替队友工作的 agent 在创建/修改 Issue、PR 前：

```text
[ ] 已读 AGENTS.md、docs/COLLABORATION.md、docs/EVENT_NAMING.md
[ ] 人类明确要求创建/修改 Issue 或 PR
[ ] 已搜索重复 Issue
[ ] 标题有 [A/B] 大致分工，不使用 @ 人
[ ] 单角色 → 一个子 Issue；多角色 → 父 + 子
[ ] 父 Issue Assign 给提需求的人自己，并加入 Project
[ ] 父 Issue 没有 @A/B/C/D，只写链接和 Owner
[ ] 子 Issue 有 Parent、Owner、事件契约、验证、不做
[ ] 子 Issue Assign 给 Owner，不加入 Project
[ ] 不知道找谁时先问 Lead/AI；功能做不做由 Lead 决定
[ ] 事件名按规范自助注册，没有为名字 @lead
[ ] 只有公共接口/事件总线/跨 Owner 决策/功能取舍才 @lead
[ ] 无法独立完成或需要未写明的跨人改动时，已开子 Issue 给具体 Owner，并写清细节/验收/阻塞点
[ ] 一个子 Issue 一个目录一个 PR
[ ] 代码 PR 合并后，由父 Issue Owner 创建 D 文档 Issue；单点需求由代码作者开，不推给 Lead 代写
[ ] 不自行合并 PR
```

---

## 12. 反例

- 父 Issue 里 `@A @B @C @D` → 队友被父、子同时通知。
- 父 Issue 没有 Assign 给自己、没有进 Project → 没人跟踪进度。
- 子 Issue 被加进 Project → 看板被执行任务淹没，父 Issue 反而看不清。
- 父 Issue 指派给 Lead 写代码 → Lead 又变成瓶颈。
- 不知道 Owner 就随便猜 → 任务做错人，最后还要重开。
- 功能做不做还没定就先拆子 Issue → 白做。
- 子 Issue 没有 `Parent:` → 完成后无法关父任务。
- C 自己轮询敌人死亡，不监听 B 的事件 → 两边逻辑漂移。
- 为了事件名 `@lead` → 起名机器回归。
- 代码 PR 还没合并就让 D 写“已完成”文档 → 文档描述未合并行为。
- 一个 PR 同时改 A/B/C/D → 无法 review，也无法回滚。
- 需要另一个角色配合时，在原子 Issue 里顺手改 → 范围失控。

---

## 13. 无法独立完成 / 需要未写明的跨人改动

这条是硬要求，人和 agent 都一样：

> 如果分配给你的 Issue 你无法单独完成，或者需要另一个队友同步改动，但已有 Issue 没写清，**必须去通知那个队友，并把需要他完成的具体细节写成新的子 Issue**。

不要：

- 默默改别人的目录
- 在原子 Issue 里顺手扩大范围
- 只留一句“帮忙看下”“这里要改一下”
- 假设对方知道上下文
- 因为 Issue 没写清就自己猜一个接口

正确流程：

1. 先确认这件事到底归谁；不确定就找 Lead 或 AI 助手路由。
2. 已有相关子 Issue：在原子 Issue 里评论并 Assign 给 Owner，补全细节。
3. 没有相关子 Issue：新开一个子 Issue 给 Owner，并把当前 Issue 标成阻塞。
4. 在新 Issue 里写清：
   - 需要对方改什么（文件/行为/接口）
   - 为什么必须由对方做（目录/所有权/依赖）
   - 事件名、payload、输入输出契约
   - 验收方法和不做的范围
   - 当前 Issue 被什么阻塞
5. 父 Issue 的任务列表补上这个新 Issue 的编号和 Owner。
6. 如果涉及公共 API、事件总线、跨 Owner schema，按第 6 节 `@lead`；只是普通局部改动不要 @lead。

跨人同步子 Issue 模板：

```text
标题：[C] <需要对方完成的具体改动>

Parent: #父
当前 Issue: #当前
需要 Owner: C

## 需要改什么
<文件、函数、行为、事件名、payload、输入输出>

## 为什么必须由你做
<目录所有权 / 依赖方向 / 当前 Issue 不能碰的范围>

## 验收
<可执行的检查或测试>

## 我这边的阻塞点
<没有这个改动，我无法完成哪一步>

## 不做
<明确不扩大范围>
```

一句话：**Issue 是契约，不是传话；需要别人做事，就把“做什么、为什么、怎么验收、卡在哪”写进分配给对方的 Issue。**

---

## 14. 一句话

> 父 Issue 定契约和验收，子 Issue 定 Owner 和通知；队友之间直接互提 Issue，Lead 只接公共接口决策。
