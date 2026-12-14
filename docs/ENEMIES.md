# 新增敌人（v0.6 运行时层）

> 范围：v0.6 运行时层新增的 7 种敌人及其内容层接入（#125 / #165）。
> 战斗行为与机制见 [`v0.6 运行时层敌人清单`](v0.6运行时层敌人清单.docx)，
> 角色分工见 [`v0.6 运行时层敌人分工`](v0.6运行时层敌人分工.docx)；
> 本文件记录内容、编辑器与关卡 JSON 的接入约定。
>
> **所有 HP、半径、伤害等数值均为暂定值**，后续按实际体验调整。

## 1. 新增 kind

普通敌人 4 种、精英敌人 3 种。旧 7 种（`MINION`、`PYLON`、`WARD`、
`CYCLER`、`ALLOCATOR`、`QUANTIZER`、`GC_CORE`）保持不变。

| kind | 中文名 | 分类 | 默认 HP（暂定） | 默认半径（暂定） | 编辑器快捷键 |
|---|---|---|---:|---:|---|
| `RUNNER` | 疾行体 | 普通 | 20 | 20 | 点击右列 / `Shift+1` |
| `BRUTE` | 重装体 | 普通 | 96 | 34 | 点击右列 / `Shift+2` |
| `MARKSMAN` | 狙击体 | 普通 | 48 | 24 | 点击右列 / `Shift+3` |
| `SHORT` | 短路者 | 普通 | 12 | 18 | 点击右列 / `Shift+4` |
| `SPLITTER` | 分裂体 | 精英 | 96 | 32 | 点击右列 / `Shift+5` |
| `GATE` | 双锁门 | 精英 | 96 | 32 | 点击右列 / `Shift+6` |
| `LOH` | 大对象 | 精英 | 320 | 56 | 点击右列 / `Shift+7` |

说明：

- 默认 HP 以 `memory_run/battle/constants.py` 的 `ENEMY_HP` 为准；
  `level_schema.py` 内置同一份兜底表，content 层不可用时仍能校验和编辑。
- 默认半径沿用 `battle/core.py` 的 1920 设计基准；编辑器按当前 2K 逻辑
  宽度等比换算后用于节点绘制和点击命中。
- 默认节点名继续使用 `KIND.nn`；编辑器中选中敌人时显示中文名和分类。
- `SHORT` 没有 STRONG 入边，只能伤害击杀；`LOH` 是 pinned 大对象，
  引用边不可 CUT / SWEEP / CLIP；`SPLITTER` 分裂出的子节点由战斗层生成。
- 归一化会给缺省节点补 `name` / `hp`，以及 `SPLITTER` 的 `split_gen=0`、
  `LOH` 的 `pinned=true`；这些字段会随保存/读取和 `extra_waves` 保留。

## 2. 编辑器

`tools/level_editor.py` 的敌人列表改为双列：

- 左列：旧 7 种，快捷键 `1-7`；
- 右列：v0.6 新增 7 种，快捷键 `Shift+1-7`，也可直接点击；
- 选中敌人后状态栏显示 `KIND / 中文名 / 普通|精英|小BOSS`；
- 节点圆环按默认半径绘制（例如 `LOH` 明显大于 `SHORT`）。

### GATE 双锁边配置

`GATE` 节点支持两个可选字段：

```json
{
  "id": "gate_1",
  "kind": "GATE",
  "p": [0.5, 0.5],
  "name": "GATE.01",
  "hp": 96,
  "gate_id": "gate_1",
  "gate_locks": ["scope", "runner_1"]
}
```

- `gate_id`：同一波次内唯一的 GATE 标识；缺省时归一化为节点 id。
- `gate_locks`：锁边来源节点 id，最多两条。显式给出时数量必须等于
  `min(2, 该 GATE 的 STRONG 入边数)`，与战斗层自动选锁的数量一致；
  指向不存在节点或非 STRONG 入边的失效来源（例如复制波次后旧 id）会在
  归一化时被过滤，并按当前边顺序补足。
- 编辑器按 `L` 进入锁边模式，点击 GATE 的 STRONG 入边切换锁；加边、
  删边、删节点后会自动补足/清理锁边，保存通过 `validate_level`。
- 战斗层固定取场上前两条 STRONG 入边作为锁（`gate_lock=True`），所以
  `normalize_level` 会把 `gate_locks` 指定的锁边排到边列表前面；
  不写 `gate_locks` 时按边顺序自动取前两条。自定义关卡会经过加载/归一化
  后再进入战斗，因此以上约定与战斗结果一致。
- 锁边被剪断后，剩余锁数决定减伤档位（2 锁 80% / 1 锁 30% / 0 锁 0%），
  没有 CUT 也可以靠伤害击杀。

## 3. 示例关卡

`memory_run/content/levels/enemy_showcase.json`（code：`enemy_showcase`）
包含全部 7 种新增敌人：

- `RUNNER` / `BRUTE` / `MARKSMAN` / `SPLITTER` / `LOH` 由 ROOT 强引用；
- `GATE` 由 ROOT 与 RUNNER 两条 STRONG 入边锁定（`gate_locks` 显式写出）；
- `SHORT` 不挂引用边，靠自爆；
- `SPLITTER` / `LOH` 显式写出 `split_gen` / `pinned` 默认字段。

该关卡会出现在选关列表中，可直接开战；`content_test.py` 会验证它包含
全部新敌人、能创建战斗并走到清场状态，同时旧 `custom_01.json` 继续可加载。

## 4. 验证

```powershell
python tools/level_editor.py --check
python tools/content_test.py
python tools/run_all.py
```

`content_test.py` 覆盖：7 种新 kind 的默认 HP / 名称 / 半径、编辑器双列
槽位与 `Shift+1-7` 快捷键、`gate_id` / `gate_locks` 的保存加载与运行时
锁边落点、含全部新 kind 的示例关卡与生成/清场、游戏内编辑器背包/快捷栏
选取与保存后开战，以及多波次字段保存读取。
