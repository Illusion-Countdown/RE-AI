# 局外事件 · 交接说明（运行时层 v6）

> 作者：D ｜ 2026-12-08 ｜ 范围：**只有第一章 / 运行时层**
> 设计稿：`docs/worldbuilding/EVENT_SCENES.md`（脚本从 JSON 生成，与数据同源）
> 数据：`memory_run/assets/events/events.json`
> 场景：`memory_run/assets/scenes_2k/scene_ev_*.png`（**17 张，2560×1440**）
> 热区核对图：`D:\sdgen\v2\out\hotcheck2k\*.png`（每张画出了交互框）

---

## 1. 这一层的主题

**法则：无人引用即消失。这一章只回答：谁还引用你？**

17 个事件只谈「引用」：谁在等、谁还被指着、被清走的东西有没人记得。
**不涉及契约（第二章）、句柄（第三章）**。

---

## 2. 交互流程

```text
进事件节点 → 场景淡入 0.4s
  → 悬停物件：亮起 + 提示字
  → 点击 → 对话 2–5 句（立绘 + 名牌 + 分页）
  → 多热区：点的那个物件【就是】你的选择，直接进它自己的对话与选项
  → 单点：点主体 → 对话 → 框内出 3 个选项
  → 选择 → 结算 2 行（永远显示）→ 2s → 回地图
```

| mode | 数量 | 数据 | 说明 |
|---|---|---|---|
| `multi` | 5 | `targets:[{id,rect,hint,line,choice}×3]` | 点哪个物件 = 选哪个选项 |
| `single` | 7 | `enter:{rect,hint}` + `choices×3` | 点主体进入，选项在对话框 |
| `narrative` | 5 | `dialogue` + `gift` | 无选项，给信物 |

---

## 3. 数据结构

```jsonc
{
  "id": "EV_BUS_STOP",
  "title": "停运的线路",
  "mode": "multi",
  "scene": "scene_ev_bus_stop.png",
  "line": "钩子句（进场景时显示）",
  "revisit_line": "第二次遇到换这句",
  "require": null,
  "targets": [
    {
      "id": "t1",
      "rect": [x, y, w, h],       // 2K 坐标
      "hint": "看看",
      "line": "点上去她说的第一句",
      "choice": {
        "id": "c1",
        "text": "看看线路图",
        "effects": [ ... ],
        "result": ["第一行", "第二行"],
        "cost": "得：…｜耗：…"       // 由 effects 自动生成，不要手写
      }
    }
  ],
  "easter_egg": { "how": "先看站牌、再叫人影 → …" }
}
```

单点事件用 `enter` + `choices`；纯叙事事件用 `dialogue` + `gift`。

---

## 4. effects 词表（已对齐真实系统）

| type | 字段 | 说明 |
|---|---|---|
| `stat` | `key`, `delta`, `scope?` | key 见下表 |
| `card` | `id` | 只能是 `CUT` / `SWEEP` / `COMPRESS` / `ECC` / `LOSSY` |
| `card_random` | `alt?` | 随机卡；`alt` 表示可能遇敌 |
| `necrosis` | `cells` | 坏死格 |
| `reveal` | — | 揭示下一步 |
| `shop_discount` | `value` | 正数=打折，**负数=涨价** |
| `enemy_first_strike` | — | 下场敌人先手 |
| `upgrade_card_if_named` | — | 同名卡升级 |

### 4.0 stat key 与真实字段

| key | 真实字段 | 文案 | 换算 |
|---|---|---|---|
| `max_hp` | `run.max_hp` | 生命上限 | ×1 |
| `speed` | `run.speed` | 移速 | ×8（+1 文案 = +8 实际） |
| `work_regen` | `run.work_regen` | 工作内存回复 | ×1 |
| `refs` | `run.refs` | 引用数 | ×1 |
| `rd_cap` | `deck.rd_cap` | 码率上限 | ×5（+1 文案 = +5%） |
| `quality_mod` | **新增**（C 实现） | 画质 | 临时，本层有效 |

### 4.0.1 已移除的旧概念

| 旧 | 原因 | 现在 |
|---|---|---|
| `module` / `module_slot` | 模块系统未实现（`add_module()` 恒返回 False） | 改成 `refs` 或 `card_random` |
| 10 张事件专属卡 | 卡池只有 5 张 | 映射到现有 5 张（见 `docs/worldbuilding/CARD_REQUESTS.md`，留待扩池） |


**`cost` 字段由 `effects` 生成**，改数值请重跑 `rebuild_costs.py`，不要手改文字。

---

## 4.1 节奏与分层

| 层 | 事件 |
|---|---|
| 1 | 停运的线路 / 不收费的贩卖机 / 别人的工牌 |
| 2 | 消息积压 / 无主对象 / 还在转的磁带 |
| 3 | 没人给它们时间 / 弱引用 / 没关的门 |
| 4 | 空的票根 / 回收队列 / 不会回来的调用 |
| 5 | 七个名字 / 野指针 / 回收公告 |
| any | 磨掉的路（`route_repeat>=5`）/ 又开机了（`deaths>=3`） |

- 每层事件数：`[3,3,4,4,5]`
- 两个事件之间至少隔 **2 个节点**
- 同一事件 **2 层内不重复**

## 4.2 数值上限（单层）

| stat | 上限 |
|---|---|
| hp_max | +20 |
| atk | +3 |
| mem_max | +3 |
| context_max | +4 |
| quality 净变化 | −15 ~ +10 |

超过就改事件数值，不要堆事件数量。

## 4.3 需要存档支持的字段

| 字段 | 类型 | 用途 |
|---|---|---|
| `route_repeat` | `dict[route_id] -> int` | 走过次数（触发「磨掉的路」） |
| `deaths` | `int` | 死亡次数（触发「又开机了」） |
| `scene_dwell` | `float` | 在事件场景停留秒数（触发 whisper） |
| `flags` | `set[str]` | 已触发彩蛋 / 已见事件 |
| `event_history` | `list[{event_id, choice_id, floor}]` | 事件记录，供回看 |

**回滚**：事件被中断（切场景 / 异常退出）时回滚本次 effects；正常结算不回滚。
**重复卡**：同一事件重复遇到不再发同一张卡，改发画质 +3。


---

## 5. 术语提示（首次出现淡入一次）

| 术语 | 解释 |
|---|---|
| 线 | 一个东西记着另一个东西，就是一条线。线断了，另一头就没人知道它还在。 |
| 清走 | 没线的会被收走。收走以后，没人记得它来过。 |
| 指着 | 有线连着，就叫指着。她做的事，大部分是让东西重新被指着。 |

首次进入任意事件时，屏幕中央淡入一句「点击场景里的东西」（只出现一次）。

---

## 6. 防跳过

- 对话可按 E 加速，但**结算永远显示**（数值变化必须让玩家看到）
- 跳过不影响结果，但**彩蛋需要看到对应台词**才触发
- 事件记录可回看已读文本
- 每层 3–4 个事件，两个事件之间至少隔一个战斗或商店

---

## 7. 立绘接口

```text
目录：memory_run/assets/portraits/
命名：deepseek_<expr>.png       expr = neutral / smile / worry / serious
规格：原生 520 宽（2× 显示 1040 高），透明底
```

摆放：

```text
x = W - 立绘宽 - 140
y = 面板顶 - 立绘高 + 150
裁切：面板顶以下 alpha = 0
可选：投影 offset(14,18) blur 18 alpha 0.55
可选：左缘青色轮廓光 4px alpha 0.55
绘制顺序：场景 → 面板 → 阴影 → 立绘 → 面板边框
```

现状：`neutral` 已交付；其余三张待出图（见 `docs/worldbuilding/PORTRAIT_PROMPTS.md`）。

---

## 8. 已知需要 C 处理的两件事

1. 加载器 `_pet_strip()` 用 `smoothscale` 缩放帧 → 像素图会糊，应改最近邻
2. 帧缩放基准是整条帧高，不是角色高：我们帧画布 512、角色 454–460，
   传 `h=205` 实际只显示约 182px。要 205 就传 `h≈231`

---

## 9. 验收

| # | 检查 |
|---|---|
| 1 | 17 个事件都能进、都能出（不卡死） |
| 2 | 多热区点三个不同物件，对话与选项确实不同 |
| 3 | 结算显示与 `cost` 一致 |
| 4 | 彩蛋在"先 A 再 B"后可触发 |
| 5 | 立绘裁切正确，台词区没有半透明腿 |
