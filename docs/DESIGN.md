# 设计归档

> 原始设计稿已归档到 Git 历史。
> 当前实现以代码和 [`CONTENT.md`](CONTENT.md) 为准，本文件不再维护旧版规则。

## 保留的设计核心

- 引用图 / refcount / GC 级联
- 卡牌作为网格实体，占格 = 内存占用
- 空闲格 = 工作内存
- 画质是资源，不是单纯滤镜
- CUT / SWEEP / COMPRESS / ECC / LOSSY 五种手牌动作
- 自定义关卡 + 自由选卡；商店/整备代码保留，暂不接入口

## 不再作为当前规格的内容

- 旧 5 区 / 22 房间：当前只有 `content/levels/*.json` 自定义关卡。
- 旧 16 张卡牌：当前只保留 5 张。
- 旧模块 / Boss 规则 / 商店非手牌商品：已删除。
- 旧碎片产出、Boss 奖励、网格扩容、通关回血：当前自定义关卡不接。
- 振刀 / `PARRY`：已删除。

## 当前文档

- 代码结构/分工 → [`DEVELOPMENT.md`](DEVELOPMENT.md)
- 当前内容清单 → [`CONTENT.md`](CONTENT.md)
- 新功能需求 → [`FEATURE_REQUESTS.md`](FEATURE_REQUESTS.md)
- 路线图 → [`../ROADMAP.md`](../ROADMAP.md)
