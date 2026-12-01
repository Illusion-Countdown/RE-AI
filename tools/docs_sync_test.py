# -*- coding: utf-8 -*-
"""文档与代码数值一致性：#73 的验收项。

解析 docs/CONTENT.md 的卡牌表与敌人表，和代码里的真值对比；
任何一边改了另一边没跟，这里就会红。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from memory_run.battle.constants import DEFAULT_HP
from memory_run.content.card_defs import CARD_DEFS

DOC = os.path.join(ROOT, "docs", "CONTENT.md")

with open(DOC, encoding="utf-8") as f:
    lines = f.read().splitlines()

section = ""
card_rows, hp_rows = [], []
for ln in lines:
    if ln.startswith("## "):
        section = ln[3:].strip()
        continue
    if ln.startswith("### "):
        section = ln[4:].strip()
        continue
    if not ln.startswith("|"):
        continue
    cells = [c.strip() for c in ln.strip().strip("|").split("|")]
    if len(cells) < 3:
        continue
    m = re.match(r"^`([A-Z_]+)`$", cells[0])
    if not m:
        continue
    if section.startswith("3.2"):
        card_rows.append((m.group(1), cells))
    elif section.startswith("6.") or section.startswith("7.1"):
        hp_rows.append((m.group(1), cells))

errors = []

# ---------------------------------------------------------------- 敌人 HP
checked_hp = 0
for key, cells in hp_rows:
    raw = cells[1]
    if not raw.isdigit():
        continue
    want = int(raw)
    got = int(DEFAULT_HP[key])
    checked_hp += 1
    if want != got:
        errors.append(f"敌人 {key}: CONTENT.md 写 {want}，代码是 {got}")
print(f"[ok] 敌人 HP 表比对 {checked_hp} 行")

# ---------------------------------------------------------------- 卡牌数值
checked_card = 0
for key, cells in card_rows:
    # | Key | 名称 | 形状 | 目标 | 工作内存 | 次数（基础/++） | 稀有度 | 效果 |
    work_raw = cells[4]
    uses_raw = cells[5]
    if not work_raw.isdigit():
        errors.append(f"卡牌 {key}: 工作内存列不是数字（{work_raw}）")
        continue
    if not re.match(r"^\d+\s*/\s*\d+$", uses_raw):
        errors.append(f"卡牌 {key}: 次数列格式不对（{uses_raw}）")
        continue
    work = int(work_raw)
    uses = [int(x) for x in uses_raw.split("/")]
    d = CARD_DEFS[key]
    checked_card += 1
    if work != int(d["work"]):
        errors.append(f"卡牌 {key}: 工作内存写 {work}，代码是 {d['work']}")
    want = (int(d["uses"]), int(d["uses_up"]))
    if tuple(uses) != want:
        errors.append(f"卡牌 {key}: 次数写 {tuple(uses)}，代码是 {want}")
print(f"[ok] 卡牌数值比对 {checked_card} 行")

if errors:
    print("\n以下不一致：")
    for e in errors:
        print("  -", e)
    sys.exit(1)

print("DOCS SYNC OK")
