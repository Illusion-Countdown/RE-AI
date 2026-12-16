# 最终 Boss · P1 Mark 内容配置

> 归属：C（#149）；Parent：[#145](https://github.com/Illusion-Countdown/RE-AI/issues/145)。
> 状态：**内容层配置已入库，战斗/UI 正式实现由 A/B 接入**。
> **本文与配置中的所有数值均为占位，待 A 接入和试玩调优。**

## 1. 数据位置与加载

| 文件 | 用途 |
|---|---|
| `memory_run/content/final_boss/p1_mark.json` | P1 正式遭遇数据：Boss 投影、四标记、唯一游标、回声配置、清场出口 |
| `memory_run/content/final_boss.py` | 只读加载 `load_p1_mark_encounter()` 与 `validate_p1_mark()` |

- 加载器每次返回独立副本；调用方修改遭遇运行态不会污染源数据。
- 节点类型为内部类型 `RUNTIME_FINAL` / `FINAL_MARK` / `FINAL_CURSOR`，不加入公开关卡编辑器的 `KEEP_ENEMIES`；编辑器公开的 BOSS 选项另行排期。
- 本配置**不是**普通自定义关卡，不放进 `content/levels/`，不会被选关或 `ROOM_BY_CODE` 当成公开房间。
- 接口来源：[#172](https://github.com/Illusion-Countdown/RE-AI/issues/172) 的 `memory_run/core/final_contract.py`。内容加载测试会逐项对齐 `default_final_p1_config()`，防止两套位置/角色漂移。

## 2. 阶段流程

```text
进入最终场景
→ Boss 投影出现（不可选、不可伤、不阻挡清场）
→ 召唤四枚基础标记（固定位置、休眠、不可交互）
→ 唯一游标基础小怪登场
→ 未回收债务生成债务回声（普通≤2、精英≤1、精英优先）
→ 玩家清理游标与所有回声
→ P1 清场 → 交给 P2 Sweep
```

- 无债务时只清游标即可结束，这是全清路线的快速通过，不是空阶段。
- 四枚基础标记不参与清场判定，清场后仍保留给 P2/P3 使用。
- 游标不承担正式奖励或剧情推进。

## 3. Boss 投影

| 字段 | 值（占位） | 说明 |
|---|---|---|
| id / kind | `runtime_final` / `RUNTIME_FINAL` | 最终 Boss 占位节点 |
| appearance | `projection` | P1 只显示投影，无正式血条 |
| p | `(0.50, 0.53)` | 相对 PLAY 的 0..1 坐标 |
| hostile / selectable / targetable / damageable | 全部 `false` | 不进入敌对清场计数，不可选中，不可受伤 |

## 4. 四枚基础标记

| 方位 | 槽位 | 角色 | Buff 身份 | 固定坐标（0..1） | P1 状态 |
|---|---|---|---|---|---|
| 上 | `top` | `REFILL` | 回血 / P3 寄存 30% | `(0.50, 0.34)` | 休眠 |
| 下 | `bottom` | `WRITE_PROTECT` | 防御 | `(0.50, 0.72)` | 休眠 |
| 左 | `left` | `SHORT_SPAWN` | 召唤 SHORT | `(0.18, 0.53)` | 休眠 |
| 右 | `right` | `OVERCLOCK` | 攻击力/攻击频率 | `(0.82, 0.53)` | 休眠 |

P1 共同规则：`dormant=true, linked=false`；`hostile/selectable/targetable/damageable/collectible` 全为 `false`；`immortal=true, gc_exempt=true`。不连 ROOT，不连 Boss，初始 `edges=[]`。没有正常 HP，不按普通敌人击杀。

> 坐标以 #172 合入接口为准。`test_boss1` 预览里下/左/右的旧坐标只属于测试预览，不进入正式配置。

## 5. 游标基础小怪

`id=final_cursor`、`kind=FINAL_CURSOR`、位置 `(0.50, 0.82)`，固定只出现一只。

| 参数 | 占位值 | 说明 |
|---|---:|---|
| hp | 24 | 基础小怪耐久，对应旧 MINION 占位量级 |
| radius_design | 18 | 1920 设计单位，战斗层按 `ws()` 换算 |
| move_speed_design | 100 | 接近玩家用的慢速，按 `wf()` 换算 |
| attack_range_design | 150 | 近身基础攻击触发距离 |
| attack_damage | 4 | 单次伤害 |
| attack_interval_s | 2.2 | 攻击间隔（秒） |

标记为 `hostile=true, targetable=true, selectable=true`，是 P1 保底的可清理敌对目标。具体寻路/攻击结算由 A 的 `FINAL_CURSOR` 分支实现。

## 6. 债务与回声明细

### 6.1 债务来源与回收入口

| 来源 | 何时记账 | 是否生成回声 |
|---|---|---|
| `unvisited` | 玩家没走过的战斗节点中，被标记敌人没有清理 | 是 |
| `damage_killed` | 已访问节点里用伤害击杀被标记的普通/精英，没有 CUT/GC 干净 | 是 |
| 已 CUT/GC 干净回收 | `cleared=true`，引用已处理干净 | 否，`exclude_cleared=true` 排除 |

### 6.2 回声选入

| 配置 | 值 | 说明 |
|---|---|---|
| `echo_caps.normal` | 2 | 普通回声最多 2 个 |
| `echo_caps.elite` | 1 | 精英回声最多 1 个 |
| `echo.priority` | `["elite", "normal"]` | 先精英，再普通 |
| `echo.reuse_enemy_kind` | `true` | 沿用原敌人 kind 与外形，不新增 ECHO kind |
| `echo.hp_ratio` | 0.35（占位） | 残影血量比例，不是原敌人满血复活 |
| `echo.attack_scale` | 0.50（占位） | 只保留一个核心攻击语言的强度缩放，待 A 按原 kind 接线 |
| `echo.overflow_policy` | `deferred_pressure` | 超出 2+1 的债务不额外生成回声，留给后续 Sweep 压力；具体结算由 A/P2/P3 接入，P1 不私自加数值 |

每个债务的节点 id、来源、是否精英、是否访问、是否清理以 `RunState.final_debt` 的 `FinalDebtRecord` 为准；内容层只提供上限、优先级和模板参数，不复制运行时记录。

## 7. 放置与交接

- 本阶段 **不产生** 普通关卡的刷怪/奖励/剧情事件；Boss 清场直接按最终场景状态机流转。
- `transitions.on_cleared.to_phase = "sweep"`：P1 清场后交给 P2。Boss 实体化、四标记连接和战斗行为由 P2 配置/A 逻辑接管。
- 不新增玩家资源条、按键或卡池；不实现正式数值平衡、音效与演出。

## 8. 验证

```powershell
python tools/final_boss_p1_content_test.py
python tools/final_boss_interface_test.py
python tools/content_test.py
python tools/architecture_test.py
```

回归覆盖：与 #172 接口模板逐字段一致、四标记固定坐标与角色、P1 休眠/不可伤/保活标志、唯一游标占位参数、回声 2+1 上限与优先级、加载隔离、坏配置拒绝。战斗状态机和实际加载进 Battle 仍由 A 的 #145 完成。
