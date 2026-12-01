# -*- coding: utf-8 -*-
"""底部手牌：弧形排布 + 选中高亮 + 角色头顶手牌指示。"""
from .render_deps import *
from memory_run.ui import theme as T

CARD_W, CARD_H = 226, 130
SIDE_X = 281
BASE_Y = 845


class HandMixin:
    def draw_hand(self, screen, b, mouse):
        cx = W // 2
        order = b.hand_order()          # [选中, 下一张, 上一张]
        # 屏幕位置：中、右、左
        slots = (
            (order[0], cx, BASE_Y - 29, True),
            (order[1], cx + SIDE_X, BASE_Y + 29, False),
            (order[2], cx - SIDE_X, BASE_Y + 29, False),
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

        # 先画两侧，再画选中，保证选中压在其余牌上
        for (idx, card), x, y, selected in sorted(
                slots, key=lambda s: s[3]):
            ox = self.hand_switch_dir * 19 * ease if selected else 0
            rect = pygame.Rect(int(x - CARD_W // 2 + ox), int(y), CARD_W, CARD_H)
            hover = bool(card) and rect.collidepoint(mouse)
            if card is None:
                T.dashed_rect(screen, rect, T.UI_AMBER_X)
                T.txt_px(screen, "EMPTY", (rect.centerx, rect.centery), 10,
                      T.UI_AMBER_X, anchor="center", mono=True)
            else:
                T.card_face(screen, rect, card, selected=selected, hover=hover)
                if selected:
                    T.txt_px(screen, "SELECTED",
                             (rect.centerx, rect.bottom + 7), 8,
                             T.UI_AMBER, anchor="midtop", mono=True,
                             bloom=0.3)
                    if p < 1:
                        sx = (rect.x + int(rect.w * p) if self.hand_switch_dir > 0
                              else rect.right - int(rect.w * p))
                        pygame.draw.line(screen, T.UI_AMBER,
                                         (sx, rect.y + 10), (sx, rect.bottom - 10), 2)
                # 槽位编号
                bx, by = rect.x + 19, rect.y - 24
                pygame.draw.rect(screen, (9, 8, 6), (bx - 12, by - 11, 24, 22))
                pygame.draw.rect(screen, T.UI_AMBER if selected else T.UI_AMBER_L,
                                 (bx - 12, by - 11, 24, 22), 1)
                T.txt_px(screen, str(idx + 1), (bx, by), 10,
                      T.UI_WHITE if selected else T.UI_AMBER_M,
                      anchor="center", mono=True)
            self.hand_rects.append((rect, ("slot", idx), card))

        if p < 1:
            T.txt(screen, "←" if self.hand_switch_dir < 0 else "→",
                  (cx, BASE_Y - 103), 17, T.UI_AMBER,
                  anchor="midtop", alpha=int(200 * (1 - p)))

        T.txt(screen, "1/2/3 选牌   SHIFT 上一张   SPACE 下一张   "
                      "左键划线 CUT   右键 WRITE",
              (cx, H - 48), 10, T.UI_AMBER_L, anchor="midtop")
        # FOCUS
        T.txt_px(screen, "FOCUS", (W - 286, H - 91), 10, T.UI_AMBER_L, mono=True)
        T.seg_bar(screen, W - 286, H - 72, 209, b.focus / max(1, b.focus_max),
                  PURPLE, segs=10, h=7)
        T.txt(screen, "中键减速 · E 冲刺", (W - 29, H - 48), 10, T.UI_AMBER_X,
              anchor="topright", mono=True)
