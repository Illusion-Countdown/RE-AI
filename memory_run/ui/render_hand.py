# -*- coding: utf-8 -*-
"""手牌：左侧竖直排布 + 选中高亮 + 角色头顶手牌指示。"""
from .render_deps import *
from memory_run.ui import theme as T

# 2K 逻辑坐标（1920 基准 ×4/3）
CARD_W, CARD_H = 300, 173
LEFT_X = 44
GAP = 20
# 竖直居中：可用区间 = MEMORY_GRID 下沿 → 底部提示上方
STACK_H = 3 * CARD_H + 2 * GAP
TOP_MIN = 470
BOTTOM_MAX = H - 110
TOP_Y = TOP_MIN + max(0, (BOTTOM_MAX - TOP_MIN - STACK_H) // 2)
SELECT_SHIFT = 20          # 选中时向右挪一点，避免压住下一张


class HandMixin:
    def draw_hand(self, screen, b, mouse):
        order = b.hand_order()          # [选中, 下一张, 上一张]
        # 左侧竖直排布：从上到下 选中 / 下一张 / 上一张
        slots = (
            (order[0], LEFT_X, TOP_Y, True),
            (order[1], LEFT_X, TOP_Y + (CARD_H + GAP), False),
            (order[2], LEFT_X, TOP_Y + 2 * (CARD_H + GAP), False),
        )

        if self.hand_last_selected is None:
            self.hand_last_selected = b.selected
        elif b.selected != self.hand_last_selected:
            delta = (b.selected - self.hand_last_selected) % 3
            self.hand_switch_dir = 1 if delta == 1 else -1
            self.hand_last_selected = b.selected
            self.hand_switch_t0 = self.t
        p = clamp((self.t - self.hand_switch_t0) / 0.22, 0.0, 1.0)
        ease = math.sin(math.pi * p) if p < 1 else 0.0

        # 先画两张侧牌，再画选中的，保证选中压在上面
        for (idx, card), x, y, selected in sorted(slots, key=lambda s: s[3]):
            ox = SELECT_SHIFT * ease if selected else 0
            rect = pygame.Rect(int(x + ox), int(y), CARD_W, CARD_H)
            hover = bool(card) and rect.collidepoint(mouse)
            if card is None:
                T.dashed_rect(screen, rect, T.UI_AMBER_X)
                T.txt_px(screen, "EMPTY", (rect.centerx, rect.centery), 10,
                         T.UI_AMBER_X, anchor="center", mono=True)
            else:
                T.card_face(screen, rect, card, selected=selected, hover=hover)
                if selected:
                    T.txt_px(screen, "SELECTED",
                             (rect.right + 10, rect.y + 8), 8,
                             T.UI_AMBER, anchor="topleft", mono=True,
                             bloom=0.3)
                    if p < 1:
                        sx = (rect.x + int(rect.w * p) if self.hand_switch_dir > 0
                              else rect.right - int(rect.w * p))
                        pygame.draw.line(screen, T.UI_AMBER,
                                         (sx, rect.y + 10), (sx, rect.bottom - 10), 2)
                # 槽位编号（卡片左侧）
                bx, by = rect.x - 18, rect.y + 12
                pygame.draw.rect(screen, (9, 8, 6), (bx - 12, by - 11, 24, 22))
                pygame.draw.rect(screen, T.UI_AMBER if selected else T.UI_AMBER_L,
                                 (bx - 12, by - 11, 24, 22), 1)
                T.txt_px(screen, str(idx + 1), (bx, by), 10,
                         T.UI_WHITE if selected else T.UI_AMBER_M,
                         anchor="center", mono=True)
            self.hand_rects.append((rect, ("slot", idx), card))

        if p < 1:
            T.txt(screen, "↑" if self.hand_switch_dir < 0 else "↓",
                  (LEFT_X + CARD_W // 2, TOP_Y - 46), 17, T.UI_AMBER,
                  anchor="midtop", alpha=int(200 * (1 - p)))

        T.txt(screen, "1/2/3 选牌   SHIFT 上一张   SPACE 下一张   "
                      "左键划线 CUT   右键 WRITE",
              (W // 2, H - 64), 13, T.UI_AMBER_L, anchor="midtop")
        # FOCUS
        T.txt_px(screen, "FOCUS", (W - 381, H - 121), 13, T.UI_AMBER_L, mono=True)
        T.seg_bar(screen, W - 381, H - 96, 279, b.focus / max(1, b.focus_max),
                  PURPLE, segs=10, h=9)
        T.txt(screen, "中键减速  ·  E 冲刺", (W - 39, H - 64), 13, T.UI_AMBER_X,
              anchor="topright", mono=True)
