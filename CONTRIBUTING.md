# 贡献指南 / CONTRIBUTING

感谢你愿意参与《悬垂：内存远征》。

这是一个单人实时卡牌肉鸽原型，当前目标是把“引用图 + 卡牌 + 资源”的核心循环做稳、做可玩、做可维护。请在提交代码前先读这份指南。

---

## 1. 先确认范围

当前**会做**：

- 单人模式
- PC / Windows 优先
- 新卡、新敌人、新房间、新 Boss
- 战斗规则、UI、音频、程序化内容
- 性能、测试、文档、打包

当前**不做**：

- 联机 / 匹配 / 服务器
- 移动端 / Web 端
- 账号 / 支付 / 商业化系统
- 外部商业素材
- 大型 Mod / 创意工坊

如果想法超出范围，请先开 Discussion/Issue 讨论，不要直接写大 PR。

---

## 2. 环境

- Python 3.10+
- pygame-ce
- Windows 10/11 是主要测试平台

```powershell
python -m pip install -r requirements.txt
python run.py --windowed
```

---

## 3. 提交前必做

```powershell
python tools/run_all.py
```

要求：

- 架构检查通过
- 事件命名/注册表检查通过
- 事件总线/监听器接线/旧表现等价检查通过
- 架构/事件/内容/流程/房间/音频测试通过
- 不新增 `crash.log`
- 不破坏 `memory_run/content/levels/*.json` 的加载
- 不破坏自定义关卡加载

如果只改文档，可以只跑相关检查，但仍建议跑一次 `run_all.py`。

---

## 4. 新功能流程

1. **先开 Issue**，标题写成 `[A/B] 简短标题`（`[]` 为大致分工，实际 Assignee 仍在 GitHub 右侧设置），正文写清楚：
   - 玩家在什么情况下使用
   - 触发条件、费用、目标
   - 成功/失败分别发生什么
   - 与 CUT / SWEEP / COMPRESS / ECC / LOSSY / GC / 画质等机制的交互
   - 验收标准
2. 维护者确认范围和优先级（标签规则见 [`docs/LABELS.md`](docs/LABELS.md)）。
3. 需要跨层时拆成 A/B/C/D 小任务（内容、战斗、UI、测试）。
   - 多角色需求开父 Issue + 子 Issue；父 Issue 不 @队友，子 Issue 用 Assignee 通知。
   - 父 Issue Assign 给提需求的人自己，加入 Project；子 Issue Assign 给 Owner，不加入 Project。
   - 不知道找谁就先问 Lead/AI；功能做不做、范围、优先级由 Lead 决定。
   - 分配的 Issue 无法独立完成，或需要别人同步改动但原 Issue 没写清：不要改别人的目录；开子 Issue 给对应 Owner，写清具体改动、接口/事件契约、验收和阻塞点。
   - 队友之间直接互提子 Issue，不需要通过 Lead 传话。
   - 完整模板见 [`docs/COLLABORATION.md`](docs/COLLABORATION.md)。
4. 需要改公共接口时，先由维护者冻结接口。
   - 例外：新增跨层事件名不需要事先审批；按 [`docs/EVENT_NAMING.md`](docs/EVENT_NAMING.md) 自己起名、写进 `memory_run/events.py`，在同一个 PR 里接线即可。
   - 只有事件总线、公共 API、跨 Owner schema 或语义冲突才 `@lead`。
5. 再提交 PR。

详细模板见 [`docs/FEATURE_REQUESTS.md`](docs/FEATURE_REQUESTS.md)。

不要：

- 先写几千行再问“能不能加”
- 一张 PR 同时改内容、战斗、UI、测试
- 为了过测试删除断言或跳过测试

---

## 5. Bug 报告

请提供：

- 版本 / commit
- 操作系统、Python、pygame-ce 版本
- 复现步骤
- 期望结果 / 实际结果
- `crash.log`（如果有）
- 截图或录屏
- 是否可稳定复现

使用 Issue 模板中的 **Bug report**。维护者会按 [`docs/LABELS.md`](docs/LABELS.md) 标注优先级。

---

## 6. 分支与提交

分支：

```text
main                 稳定可运行
feat/<short-name>    新功能
fix/<short-name>     修复
docs/<short-name>    文档
refactor/<short-name> 重构
```

提交信息建议：

```text
feat: 新增回滚卡
fix: 修复 WARD 支援节点计时器
docs: 补充内容清单
refactor: 拆分 battle 模块
test: 增加 ECC 回归
chore: 更新依赖
```

要求：

- 一个 PR 只做一件事
- 不直接 push `main`
- 不 force push
- 不提交 `crash.log`、`__pycache__`、临时截图
- 不提交未授权的图片/音频/字体

---

## 7. 代码结构

```text
memory_run/core/       引用图、卡牌、网格
memory_run/content/    内容数据
memory_run/run/        远征状态、经济
memory_run/battle/     战斗规则
memory_run/ui/         界面、渲染、整备
memory_run/platform/   音频、平台
tools/                 测试工具
```

分层约束：

- `battle` 不 import `ui`
- `content` 不 import `battle` / `ui`
- `ui` 只读 `battle` / `run` 状态
- `platform` 不 import 游戏逻辑
- `const.py` 只由维护者改

检查：

```powershell
python tools/architecture_test.py
```

---

## 8. 代码风格

- 4 空格缩进
- 文件名小写 + 下划线
- 公共函数写 docstring
- 不引入 numpy / 外部素材 / 网络依赖
- 不在 UI 的 `draw()` 里改状态
- 跨层事件名按 [`docs/EVENT_NAMING.md`](docs/EVENT_NAMING.md) 自己起名，只写在 `memory_run/events.py`
- 业务模块里不写事件裸字符串，统一用 `memory_run.events` 常量
- 不在内容数据里写 `if room.code == ...` 战斗分支
- 能进内容表的数值不要散落在逻辑里
- 新公开字段写进接口文档
- 使用原生 2560×1440 逻辑坐标；1080p 按 0.75 整画布等比缩放（见 [`docs/2K_MIGRATION.md`](docs/2K_MIGRATION.md)）

---

## 9. PR 要求

PR 描述必须包含：

```text
## 改了什么
## 为什么
## 事件契约（没有写“无”）
## 怎么测
## 影响范围
## 关联 Issue
## 截图 / 录屏（UI 改动必须）

Parent: #父
```

合并前：

- [ ] `python tools/run_all.py` 通过
- [ ] 没有新增 `crash.log`
- [ ] 没有跨领地大改
- [ ] 一个 PR 只做一个子 Issue
- [ ] 已写 `Parent: #父`（单点需求写 `Parent: 无`）
- [ ] 文档/注释同步
- [ ] UI 改动附截图
- [ ] 数值改动附数据或理由

维护者目标：

- 48 小时内确认收到
- 7 天内给出初步反馈
- 不保证所有 PR 都合并；不符合范围/质量的会礼貌拒绝

---

## 10. 内容贡献

新增卡/敌人/房间时，请同时更新：

- 数据文件
- 奖励池/商店池
- 测试
- [`docs/CONTENT.md`](docs/CONTENT.md)

新增美术/音频：

- 优先程序化绘制/合成
- 如引入第三方素材，必须写明来源和许可证
- 不接受来源不明的商业素材

---

## 11. 社区

- 遵守 [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)
- 技术问题用 Issue
- 设计讨论用 Discussion（如已开启）
- 安全漏洞不要公开，见 [`SECURITY.md`](SECURITY.md)
- 对事不对人；不要人身攻击、刷屏、政治/歧视内容

---

## 12. 许可证

提交代码即表示你同意以本仓库的 MIT License 发布你的贡献。

如果你不同意，请不要提交 PR。
