# -*- coding: utf-8 -*-
"""战斗 HUD：终端风格。

- 顶部只保留区域/房间、计时、进度、HP/WORK/QUAL/REF
- 左侧是内存网格（形态不变，只换外框与文字）
- 右侧是卡牌详情/提示浮窗
- 用牌时左上角浮现牌面；大字用像素字
"""
from .render_deps import *
from memory_run.ui import theme as T
from memory_run.content import TUTORIAL_COUNT, RUN_ROOMS


class HudMixin:
    def draw_ui(self, screen, b, mouse):
        self.draw_top(screen, b)
        self.draw_memory(screen, b)
        self.draw_hand(screen, b, mouse)
        self.draw_hint(screen, b, mouse)
        self.draw_last_cast(screen, b)
        self.draw_banner(screen, b)

    # ------------------------------------------------------------ 顶部

    def draw_top(self, screen, b):
        r = b.room
        zone = b.run.zone_name
        T.txt_px(screen, "> ZONE.%02d" % max(1, b.run.zone), (28, 4), 7,
              T.UI_AMBER_L, mono=True)
        T.txt(screen, zone, (28, 20), 12, T.UI_AMBER, bloom=0.3)
        T.txt(screen, f"{r['code']} · {r['title']}", (28, 52), 8, T.UI_AMBER_M)

        # 计时
        mm = int(b.time // 60)
        ss = int(b.time % 60)
        T.txt_px(screen, "RUN", (W // 2 - 100, 2), 7, T.UI_AMBER_L, mono=True)
        T.txt(screen, f"{mm:02d}:{ss:02d}", (W // 2 - 100, 24), 17,
              T.UI_AMBER_H, mono=True, bloom=0.45)

        # 进度
        total = max(1, TUTORIAL_COUNT + len(RUN_ROOMS))
        cur = max(1, min(total, b.run.step + 1))
        px = W // 2 + 66
        T.txt_px(screen, "STEP", (px, 18), 8, T.UI_AMBER_L, mono=True)
        T.seg_bar(screen, px, 34, 124, cur / total, T.UI_AMBER, segs=10, h=8)
        T.txt(screen, f"{cur:02d}/{total}", (px + 132, 30), 8, T.UI_AMBER_M,
              mono=True)

        # 右上：HP / WORK / QUAL / REF
        free = max(1, b.deck.grid.free_count())
        q = b.quality()
        qcol = T.UI_GREEN if q >= 75 else (T.UI_AMBER if q >= 50 else T.UI_RED)
        hp_col = T.UI_RED if b.hp < b.max_hp * 0.35 else (255, 120, 74)
        rows = (
            ("HP", b.hp / max(1, b.max_hp), f"{int(b.hp)}/{int(b.max_hp)}", hp_col, 12),
            ("WORK", 1 - b.work_used / free, f"{int(b.work_used)}/{free}", T.UI_CYAN, 10),
            ("QUAL", q / 100.0, f"{int(q)}%", qcol, 10),
        )
        for i, (label, frac, val, col, segs) in enumerate(rows):
            y = 6 + i * 24
            T.txt_px(screen, label, (1302, y + 2), 8, T.UI_AMBER_L, mono=True)
            T.seg_bar(screen, 1356, y, 140, frac, col, segs=segs, h=8)
            T.txt(screen, val, (1572, y), 8, T.UI_WHITE, mono=True,
                  anchor="topright")
        T.txt_px(screen, "REF", (1302, 80), 8, T.UI_AMBER_L, mono=True)
        for i in range(3):
            cx = 1372 + i * 18
            on = i < b.run.refs
            if on:
                pygame.draw.rect(screen, T.UI_AMBER, (cx - 4, 78, 8, 10))
            else:
                pygame.draw.rect(screen, T.UI_AMBER_X, (cx - 4, 78, 8, 10))
                pygame.draw.rect(screen, T.UI_AMBER_L, (cx - 4, 78, 8, 10), 1)
        if b.erase_streak:
            T.txt(screen, f"CASCADE x{b.erase_streak}", (1572, 94), 8,
                  T.UI_GREEN, mono=True, anchor="topright")

        # Boss 血条
        boss = next((n for n in b.graph.nodes
                     if n.alive and n.data.get("boss")), None)
        if boss:
            bw = 560
            bx = W // 2 - bw // 2
            T.txt(screen, boss.name, (bx, 104), 8, T.UI_AMBER_M, mono=True)
            T.seg_bar(screen, bx, 118, bw, clamp(boss.hp / max(1, boss.max_hp), 0, 1),
                      MAGENTA, segs=24, h=6)
            if boss.data.get("boss") == "gc" and boss.data.get("invuln"):
                label = "IMMUNE · 拆掉三根塔架"
            else:
                label = f"{int(boss.hp)}/{int(boss.max_hp)}"
            T.txt(screen, label, (bx + bw, 104), 8, T.UI_WHITE, mono=True,
                  anchor="topright")

    # ------------------------------------------------------------ 左侧内存块

    def draw_memory(self, screen, b):
        x, y, w, h = 26, 126, 232, 244
        T.panel_block(screen, (x, y, w, h), (8, 7, 6, 168), T.UI_AMBER_X)
        T.txt_px(screen, "> MEMORY_GRID", (x + 12, y + 10), 8, T.UI_AMBER_M,
              mono=True)
        total_cells = b.deck.grid.w * b.deck.grid.h
        used = sum(1 for c in b.deck.cards if c.anchor)
        T.txt(screen, f"{used}/{total_cells}", (x + w - 12, y + 10), 8,
              T.UI_AMBER_M, mono=True, anchor="topright")
        self.mini_grid(screen, pygame.Rect(x + 12, y + 28, w - 24, 118),
                       b.deck.grid)
        free = max(1, b.deck.grid.free_count())
        T.txt(screen, f"WORK {int(b.work_used)}/{free}", (x + 12, y + 158), 8,
              T.UI_CYAN, mono=True)
        T.seg_bar(screen, x + 12, y + 174, w - 24, 1 - b.work_used / free,
                  T.UI_CYAN, segs=10, h=6)
        T.txt(screen, f"PILE {len(b.pile)}   RECYCLE {b.returned}   "
                      f"USED {len(b.used)}", (x + 12, y + 190), 8,
              T.UI_AMBER_M, mono=True)
        T.txt(screen, f"HAND {b.hand.total()}/3", (x + 12, y + 208), 8,
              T.UI_AMBER_L, mono=True)
        if b.run.modules:
            names = " ".join(m["name"] for m in b.run.modules[-3:])
            T.txt(screen, names, (x + 12, y + 226), 8, T.UI_AMBER_L)

    def mini_grid(self, screen, rect, grid):
        cw = rect.w / grid.w
        ch = rect.h / grid.h
        pygame.draw.rect(screen, (10, 8, 6), rect)
        for r in range(grid.h):
            for c in range(grid.w):
                cell = pygame.Rect(rect.x + c * cw + 1, rect.y + r * ch + 1,
                                   max(1, cw - 2), max(1, ch - 2))
                if (r, c) in grid.dead:
                    pygame.draw.rect(screen, (58, 18, 16), cell)
                    pygame.draw.line(screen, T.UI_RED,
                                     (cell.x + 4, cell.y + 4),
                                     (cell.right - 4, cell.bottom - 4), 1)
                    pygame.draw.line(screen, T.UI_RED,
                                     (cell.right - 4, cell.y + 4),
                                     (cell.x + 4, cell.bottom - 4), 1)
                elif (r, c) in grid.owner:
                    card = grid.owner[(r, c)]
                    pygame.draw.rect(screen, dim(card.color, 0.30), cell)
                    pygame.draw.rect(screen, dim(card.color, 0.80), cell, 1)
                else:
                    pygame.draw.rect(screen, (40, 30, 16), cell, 1)
        pygame.draw.rect(screen, T.UI_AMBER_X, rect, 1)

    # ------------------------------------------------------------ 右侧提示

    def draw_hint(self, screen, b, mouse):
        hovered = None
        for rect, _where, card in self.hand_rects:
            if card and rect.collidepoint(mouse):
                hovered = card
                break
        card = hovered
        if b.aim and (b.aim.get("stage", 0) > 0 or b.edge_drag):
            card = b.aim["card"]
        if card:
            self.draw_card_detail(screen, card,
                                  pygame.Rect(W - 402, 96, 372, 236))
            return

        msg = b.toast_msg if b.toast_t > 0 else b.room.get("hint", "")
        if b.state == "clear":
            msg = "这一页内存干净了。"
        elif b.state == "dead":
            msg = "进程没了。回滚快照，别停在原地。"
        if not msg:
            return
        x, y = W - 402, 124
        T.txt_px(screen, "> GUIDE", (x, 96), 8, T.UI_AMBER_M, mono=True)
        pygame.draw.line(screen, T.UI_AMBER_X, (x, 114), (x + 372, 114), 1)
        lines = wrap(msg, 20, 358)
        for i, ln in enumerate(lines[:4]):
            T.txt(screen, ln, (x, y + i * 28), 10, T.UI_AMBER_M)
        if b.toast_t > 0:
            pygame.draw.line(screen, dim(CYAN, 0.5), (x - 10, y),
                             (x - 10, y + 28 * len(lines[:4])), 2)

    def draw_card_detail(self, screen, card, rect):
        d = card.d
        T.panel_block(screen, rect, (10, 8, 6, 216), T.UI_AMBER_X)
        pygame.draw.rect(screen, d["color"], (rect.x, rect.y, rect.w, 3))
        T.txt_px(screen, "> CARD_DETAIL", (rect.x + 14, rect.y + 12), 8,
              T.UI_AMBER_L, mono=True)
        T.txt_px(screen, "WORK " + str(d["work"]), (rect.right - 14, rect.y + 10),
              8, T.UI_AMBER, mono=True, anchor="topright")
        T.txt(screen, d["cn"] + ("++" if card.up else ""),
              (rect.x + 14, rect.y + 30), 16,
              GOLD if card.up else T.UI_WHITE, bloom=0.3)
        T.txt(screen, d["en"], (rect.x + 14, rect.y + 72), 8, d["color"],
              mono=True)
        T.dotted(screen, (rect.x + 14, rect.y + 94),
                 (rect.right - 14, rect.y + 94), T.UI_AMBER_X, 8, 3)
        y = rect.y + 104
        lines = wrap(d["desc"], 18, rect.w - 28)
        for i, ln in enumerate(lines[:3]):
            T.txt(screen, ln, (rect.x + 14, y + i * 26), 9, T.UI_AMBER_M)
        if card.up:
            T.txt(screen, "++ " + d["up"], (rect.x + 14, rect.bottom - 44), 8,
                  GOLD)
        T.txt(screen, "目标：" + {"edge": "划一条边", "two": "拖两个对象",
                                "node": "点一个对象", "area": "点一块区域",
                                "self": "自己", "dead": "自动修复"}[d["target"]],
              (rect.x + 14, rect.bottom - 24), 8, T.UI_AMBER_L)

    # ------------------------------------------------------------ 用牌时左上角牌面

    def draw_last_cast(self, screen, b):
        card = getattr(b.fx, "last_cast_card", None)
        ms = getattr(b.fx, "last_cast_ms", None)
        if card is None or ms is None:
            return
        age = (pygame.time.get_ticks() - ms) / 1000.0
        if age < 0 or age > 1.6:
            return
        a = 255 if age < 0.9 else int(255 * (1.6 - age) / 0.7)
        r = pygame.Rect(26, 100, 190, 124)
        s = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
        T.card_face(s, pygame.Rect(0, 0, r.w, r.h), card)
        s.set_alpha(a)
        screen.blit(s, r.topleft)
        T.txt_px(screen, "> LAST_CAST", (26, 80), 8, T.UI_AMBER_M, mono=True,
              alpha=a)

    # ------------------------------------------------------------ 过渡与提示

    def draw_banner(self, screen, b):
        if b.banner_t > 0 and b.banner:
            a = int(255 * min(1.0, b.banner_t / 0.5))
            # 房间开场提示：长句子自动折行并缩小，避免压住右侧 GUIDE
            lines = wrap(b.banner, 12, 760)
            for i, line in enumerate(lines[:2]):
                T.txt(screen, line, (W // 2, 170 + i * 26), 12, T.UI_WHITE,
                      anchor="midtop", alpha=a, bloom=0.35)
        if b.state == "clear":
            T.txt(screen, "ROOM CLEARED", (W // 2, 300), 34, T.UI_GREEN,
                  anchor="center", bloom=0.45)
            if b.result:
                T.txt(screen, f"SCORE {b.result.get('score', 0)}",
                      (W // 2, 356), 12, T.UI_WHITE, anchor="center")
        if b.state == "dead":
            T.txt(screen, "SEGFAULT", (W // 2, 300), 36, T.UI_RED,
                  anchor="center", bloom=0.45)
            T.txt(screen, "引用还在，进程没了。", (W // 2, 360), 11,
                  T.UI_AMBER_M, anchor="center")
