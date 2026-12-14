# -*- coding: utf-8 -*-
"""第一层 Git 地图界面（#131）：左侧图例 + 右侧路线图 + 顶部进度/货币。

参考图布局：深色圆角面板、左侧图例栏、右侧自下而上的路线、虚线连接、
顶部「层进度」与货币、左下角「图例详情」按钮。

只读 MapState，不写规则/内容；点击可达节点交给 App.map_enter_node。
"""
import math

import pygame

from memory_run.const import (
    W, H, WHITE, DIM, DIM2, CYAN, AMBER, GREEN, RED, GOLD, PURPLE, MAGENTA,
    blit_text, dim, panel,
)
from memory_run.platform import audio


# ------------------------------------------------------------------ 主题
PANEL_BG = (10, 12, 16)
PANEL_LINE = (42, 50, 62)
PILL_BG = (16, 18, 22)
TEXT_DIM = (150, 160, 172)
TEXT_MID = (198, 206, 216)

TYPE_META = {
    "start": ("起点", (140, 200, 255), "每层从 HEAD 开始"),
    "battle": ("战斗", (232, 120, 92), "普通战斗房间"),
    "boss": ("区 Boss", (226, 96, 200), "区段闸门，带增益池"),
    "guardian": ("守卫", GOLD, "层末守卫，通关进入下一层"),
    "event": ("偶遇事件", (110, 168, 232), "事件选择与代价"),
    "shop": ("商场", (236, 190, 92), "用碎片买卡/模块"),
    "reward": ("奖励", (118, 198, 130), "三选一奖励"),
    "punishment": ("代价之间", (176, 122, 232), "惩罚房"),
}
STATE_LABEL = {
    "head": "HEAD",
    "cleared": "已通关",
    "reachable": "可达",
    "visible": "视野内",
    "hidden": "未探索",
}


def _round_rect(screen, rect, color, radius=18, width=0):
    pygame.draw.rect(screen, color, rect, width, border_radius=radius)


def _dashed(screen, color, a, b, dash=10, gap=8, width=2):
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay)
    if length <= 0:
        return
    ux, uy = (bx - ax) / length, (by - ay) / length
    t = 0.0
    while t < length:
        e = min(length, t + dash)
        pygame.draw.line(screen, color, (ax + ux * t, ay + uy * t),
                         (ax + ux * e, ay + uy * e), width)
        t += dash + gap


class MapScene:
    """地图渲染与交互。"""

    def __init__(self, map_state, enter_fn=None, leave_fn=None):
        self.map = map_state
        self.enter_fn = enter_fn
        self.leave_fn = leave_fn
        self.hover = None
        self.selected = map_state.head if map_state else None
        self.legend_detail = False
        self.notice = ""
        self.notice_t = 0.0
        self.t = 0.0

    # ------------------------------------------------------------ 布局
    def _node_pos(self, cid):
        commit = self.map.commits[cid]
        lane = self.map._lane_index(commit["lane"])
        rank = int(commit["rank"])
        cx = 1544
        gap = 402
        x = cx + (lane - 1) * gap if lane >= 0 else cx
        y = 1180 - rank * 96
        return int(x), int(y)

    # ------------------------------------------------------------ 状态
    def _state_of(self, cid):
        m = self.map
        if cid == m.head:
            return "head"
        if cid in m.cleared:
            return "cleared"
        if cid in m.reachable():
            return "reachable"
        if cid in m.visible():
            return "visible"
        return "hidden"

    def _segment_progress(self):
        rank = self.map.rank_of(self.map.head)
        if rank <= 0:
            return 1
        if rank <= 3:
            return 1
        if rank <= 4:
            return 2
        if rank <= 6:
            return 2
        if rank <= 7:
            return 3
        return 3

    # ------------------------------------------------------------ 交互
    def handle(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                if self.legend_detail:
                    self.legend_detail = False
                    return None
                if self.leave_fn:
                    self.leave_fn()
                return "leave"
            if ev.key == pygame.K_TAB:
                self.legend_detail = not self.legend_detail
                audio.play("ui")
                return None
            if ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._try_enter(self.selected)
                return None
            if ev.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT,
                          pygame.K_RIGHT, pygame.K_a, pygame.K_d,
                          pygame.K_w, pygame.K_s):
                self._move_selection(ev.key)
                return None
        if ev.type == pygame.MOUSEMOTION:
            self.hover = self._node_at(ev.pos)
            return None
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if self._legend_button_rect().collidepoint(ev.pos):
                self.legend_detail = not self.legend_detail
                audio.play("ui")
                return None
            if self.legend_detail:
                self.legend_detail = False
                audio.play("ui")
                return None
            cid = self._node_at(ev.pos)
            if cid is None:
                return None
            self.selected = cid
            self._try_enter(cid)
            return None
        return None

    def _try_enter(self, cid):
        if cid is None:
            return
        if cid in self.map.reachable():
            audio.play("select")
            if self.enter_fn:
                self.enter_fn(cid)
            return
        audio.play("deny")
        self.notice = "不可到达：先沿路径前进"
        self.notice_t = 1.4

    def _move_selection(self, key):
        visible = [cid for cid in self.map.visible()]
        if not visible:
            return
        cur = self._node_pos(self.selected) if self.selected else (1544, 1150)
        best, best_score = None, None
        for cid in visible:
            if cid == self.selected:
                continue
            x, y = self._node_pos(cid)
            dx, dy = x - cur[0], y - cur[1]
            if key in (pygame.K_RIGHT, pygame.K_d):
                if dx <= 8:
                    continue
                score = dx + abs(dy) * 0.6
            elif key in (pygame.K_LEFT, pygame.K_a):
                if dx >= -8:
                    continue
                score = -dx + abs(dy) * 0.6
            elif key in (pygame.K_UP, pygame.K_w):
                if dy >= -8:
                    continue
                score = -dy + abs(dx) * 0.6
            else:
                if dy <= 8:
                    continue
                score = dy + abs(dx) * 0.6
            if best_score is None or score < best_score:
                best, best_score = cid, score
        if best is not None:
            self.selected = best
            audio.play("ui")

    def _node_at(self, pos):
        for cid in self.map.commits:
            x, y = self._node_pos(cid)
            if (pos[0] - x) ** 2 + (pos[1] - y) ** 2 <= 46 * 46:
                return cid
        return None

    # ------------------------------------------------------------ 绘制
    def draw(self, screen, t, dt=0.0):
        self.t = t
        if self.notice_t > 0:
            self.notice_t = max(0.0, self.notice_t - dt)
        self._bg(screen)
        self._top(screen)
        self._legend(screen)
        self._map_panel(screen)
        self._legend_button(screen)
        if self.legend_detail:
            self._legend_overlay(screen)
        if self.notice_t > 0 and self.notice:
            blit_text(screen, self.notice, (W // 2, H - 92), 16, AMBER,
                      anchor="midbottom")

    def _bg(self, screen):
        screen.fill((7, 9, 13))
        for i in range(0, W, 96):
            pygame.draw.line(screen, (11, 14, 19), (i, 0), (i, H), 1)
        for j in range(0, H, 96):
            pygame.draw.line(screen, (11, 14, 19), (0, j), (W, j), 1)

    def _top(self, screen):
        prog = self._segment_progress()
        # 层进度
        left = pygame.Rect(120, 36, 620, 104)
        _round_rect(screen, left, PILL_BG, 26)
        pygame.draw.rect(screen, PANEL_LINE, left, 1, border_radius=26)
        blit_text(screen, "层进度", (left.x + 34, left.centery - 14), 22,
                  TEXT_MID, bold=True, anchor="midleft")
        blit_text(screen, "%d/3" % prog, (left.right - 34, left.centery), 30,
                  WHITE, bold=True, anchor="midright")
        for i in range(3):
            bx = left.x + 200 + i * 120
            col = CYAN if i < prog else (36, 44, 54)
            pygame.draw.rect(screen, col, (bx, left.centery - 6, 96, 12),
                             border_radius=6)
        # 货币
        right = pygame.Rect(W - 660, 36, 540, 104)
        _round_rect(screen, right, PILL_BG, 26)
        pygame.draw.rect(screen, PANEL_LINE, right, 1, border_radius=26)
        pygame.draw.circle(screen, GOLD, (right.x + 52, right.centery), 22)
        pygame.draw.circle(screen, (90, 64, 20), (right.x + 52, right.centery),
                           22, 3)
        blit_text(screen, str(self.map.gop), (right.x + 96, right.centery), 30,
                  WHITE, bold=True, anchor="midleft")
        blit_text(screen, self.map.data.get("title", ""),
                  (right.right - 34, right.centery), 16, TEXT_DIM,
                  anchor="midright")

    def _legend(self, screen):
        rect = pygame.Rect(120, 180, 470, 1090)
        _round_rect(screen, rect, PANEL_BG, 24)
        pygame.draw.rect(screen, PANEL_LINE, rect, 1, border_radius=24)
        blit_text(screen, "· LEGEND ·", (rect.centerx, rect.y + 30), 16,
                  TEXT_DIM, anchor="midtop", mono=True)
        y = rect.y + 84
        for kind, (label, col, _desc) in TYPE_META.items():
            icon = pygame.Rect(rect.x + 34, y, 44, 44)
            self._icon(screen, kind, icon, col, 1.0)
            blit_text(screen, label, (rect.x + 100, icon.centery), 20,
                      TEXT_MID, anchor="midleft")
            y += 62
        y += 10
        pygame.draw.line(screen, PANEL_LINE, (rect.x + 30, y),
                         (rect.right - 30, y), 1)
        y += 26
        blit_text(screen, "状态", (rect.x + 34, y), 15, TEXT_DIM, mono=True)
        y += 34
        for state, col in (("head", CYAN), ("cleared", GREEN),
                           ("reachable", AMBER), ("visible", TEXT_MID),
                           ("hidden", DIM2)):
            pygame.draw.circle(screen, col, (rect.x + 48, y + 8), 9,
                               2 if state == "head" else 0)
            blit_text(screen, STATE_LABEL[state], (rect.x + 72, y), 16,
                      TEXT_MID if state != "hidden" else DIM2)
            y += 32
        y += 8
        pygame.draw.line(screen, PANEL_LINE, (rect.x + 30, y),
                         (rect.right - 30, y), 1)
        y += 26
        blit_text(screen, "操作", (rect.x + 34, y), 15, TEXT_DIM, mono=True)
        y += 34
        for text in ("点击可达节点进入", "方向键 / WASD 选择", "Enter 进入 · Tab 图例",
                     "Esc 返回标题"):
            blit_text(screen, text, (rect.x + 34, y), 15, DIM2)
            y += 30

    def _legend_button(self, screen):
        rect = self._legend_button_rect()
        _round_rect(screen, rect, (14, 16, 20), 20)
        pygame.draw.rect(screen, PANEL_LINE, rect, 1, border_radius=20)
        blit_text(screen, "图例详情", rect.center, 20, TEXT_MID,
                  anchor="center")

    def _legend_button_rect(self):
        return pygame.Rect(180, 1300, 350, 72)

    def _map_panel(self, screen):
        rect = pygame.Rect(640, 180, 1800, 1090)
        _round_rect(screen, rect, PANEL_BG, 24)
        pygame.draw.rect(screen, PANEL_LINE, rect, 1, border_radius=24)
        head = pygame.Rect(rect.x + 16, rect.y + 16, rect.w - 32, 56)
        _round_rect(screen, head, (13, 15, 19), 16)
        blit_text(screen, "· MAP ·", (head.centerx, head.centery), 16,
                  TEXT_DIM, anchor="center", mono=True)

        # 边
        for link in self.map._links():
            a, b = link.get("from"), link.get("to")
            if a not in self.map.commits or b not in self.map.commits:
                continue
            pa, pb = self._node_pos(a), self._node_pos(b)
            kind = link.get("kind")
            if kind == "rung":
                _dashed(screen, (70, 82, 96), pa, pb, 8, 7, 2)
            elif kind == "merge":
                pygame.draw.line(screen, GOLD, pa, pb, 3)
            else:
                done = (a in self.map.cleared) and (b in self.map.cleared)
                col = (58, 74, 88) if done else (38, 46, 56)
                _dashed(screen, col, pa, pb, 10, 8, 2)
        # 节点
        for cid in self.map.commits:
            self._node(screen, cid)

    def _node(self, screen, cid):
        commit = self.map.commits[cid]
        kind = commit.get("type", "battle")
        _label, col, _desc = TYPE_META.get(kind, ("未知", DIM, ""))
        x, y = self._node_pos(cid)
        state = self._state_of(cid)
        hover = cid == self.hover
        selected = cid == self.selected

        if state == "hidden":
            col = dim(col, 0.30)
        elif state == "visible":
            col = dim(col, 0.68)

        r = 36 if hover or selected else 32
        if state in ("reachable", "head", "cleared"):
            pulse = 0.55 + 0.25 * math.sin(self.t * 4 + (hash(cid) % 7))
            glow_s = pygame.Surface((r * 7, r * 7), pygame.SRCALPHA)
            pygame.draw.circle(glow_s, (*col, int(40 * pulse)),
                               (r * 3.5, r * 3.5), int(r * 3.0))
            screen.blit(glow_s, (x - r * 3.5, y - r * 3.5))

        # 圆形底 + 状态环（去掉方框，贴近参考图的图标感）
        pygame.draw.circle(screen, (13, 15, 19), (x, y), r + 6)
        ring_col = col if state in ("head", "reachable") else dim(col, 0.6)
        pygame.draw.circle(screen, ring_col, (x, y), r + 6,
                           3 if state == "head" else 1)
        icon_box = pygame.Rect(x - r, y - r, r * 2, r * 2)
        self._icon(screen, kind, icon_box, col,
                   0.72 if state == "hidden" else 1.0)

        if state == "reachable":
            pygame.draw.circle(screen, AMBER, (x, y), r + 11, 2)
        if selected:
            pygame.draw.circle(screen, WHITE, (x, y), r + 16, 2)
        if state == "cleared":
            pygame.draw.circle(screen, GREEN, (x + r * 0.78, y + r * 0.78), 12)
            pygame.draw.line(screen, (8, 20, 10),
                             (x + r * 0.78 - 6, y + r * 0.78),
                             (x + r * 0.78 - 2, y + r * 0.78 + 4), 3)
            pygame.draw.line(screen, (8, 20, 10),
                             (x + r * 0.78 - 2, y + r * 0.78 + 4),
                             (x + r * 0.78 + 5, y + r * 0.78 - 5), 3)
        if state == "head":
            blit_text(screen, "HEAD", (x, y - r - 16), 13, CYAN,
                      anchor="midbottom", mono=True)

        if hover:
            self._tooltip(screen, cid, x, y, r + 6)

    def _tooltip(self, screen, cid, x, y, r):
        commit = self.map.commits[cid]
        kind = commit.get("type", "battle")
        label, col, desc = TYPE_META.get(kind, ("未知", DIM, ""))
        state = STATE_LABEL[self._state_of(cid)]
        lines = [commit.get("name") or commit.get("id", "?"),
                 "%s · %s 段" % (label, self.map.rank_of(cid)),
                 "状态：%s" % state]
        if kind == "battle" and commit.get("level"):
            lines.append("关卡：%s" % commit["level"])
        if commit.get("status") == "placeholder":
            lines.append("占位房间")
        w, h = 360, 44 + 30 * len(lines)
        bx = min(max(20, x + r + 16), W - w - 20)
        by = min(max(20, y - h // 2), H - h - 20)
        rect = pygame.Rect(bx, by, w, h)
        _round_rect(screen, rect, (12, 14, 18), 12)
        pygame.draw.rect(screen, dim(col, 0.8), rect, 2, border_radius=12)
        for i, text in enumerate(lines):
            blit_text(screen, text, (rect.x + 18, rect.y + 14 + i * 30),
                      15 if i else 18, WHITE if i == 0 else TEXT_MID)

    def _icon(self, screen, kind, box, col, alpha_scale=1.0):
        """用简单几何图形画类型图标（终端风格，不依赖素材）。"""
        c = col
        cx, cy = box.center
        s = box.w * 0.28
        if kind in ("battle", "boss"):
            pygame.draw.line(screen, c, (cx - s, cy - s), (cx + s, cy + s), 4)
            pygame.draw.line(screen, c, (cx + s, cy - s), (cx - s, cy + s), 4)
            if kind == "boss":
                pygame.draw.circle(screen, c, (cx, cy), s * 1.5, 2)
        elif kind == "guardian":
            pts = [(cx, cy - s * 1.4), (cx + s * 1.2, cy - s * 0.4),
                   (cx + s * 0.8, cy + s * 1.2), (cx - s * 0.8, cy + s * 1.2),
                   (cx - s * 1.2, cy - s * 0.4)]
            pygame.draw.polygon(screen, c, pts, 3)
            pygame.draw.circle(screen, c, (cx, cy), 4)
        elif kind == "event":
            pygame.draw.rect(screen, c, (cx - s * 0.5, cy - s * 1.2,
                                         s, s * 1.8), 3, border_radius=4)
            pygame.draw.circle(screen, c, (cx, cy + s * 1.3), 3)
        elif kind == "shop":
            pygame.draw.rect(screen, c, (cx - s * 1.2, cy - s * 0.4,
                                         s * 2.4, s * 1.4), 3, border_radius=3)
            pygame.draw.arc(screen, c, (cx - s * 0.8, cy - s * 1.3,
                                        s * 1.6, s * 1.6), 0, math.pi, 3)
        elif kind == "reward":
            pygame.draw.line(screen, c, (cx - s, cy), (cx + s, cy), 4)
            pygame.draw.line(screen, c, (cx, cy - s), (cx, cy + s), 4)
            pygame.draw.circle(screen, c, (cx, cy), s * 1.5, 2)
        elif kind == "punishment":
            pts = [(cx, cy - s * 1.3), (cx + s * 1.3, cy + s),
                   (cx - s * 1.3, cy + s)]
            pygame.draw.polygon(screen, c, pts, 3)
            pygame.draw.line(screen, c, (cx, cy - s * 0.2), (cx, cy + s * 0.5), 3)
        else:  # start
            pygame.draw.circle(screen, c, (cx, cy), s * 1.1, 3)
            pygame.draw.circle(screen, c, (cx, cy), 5)

    def _legend_overlay(self, screen):
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((4, 6, 9, 210))
        screen.blit(ov, (0, 0))
        rect = pygame.Rect(480, 220, 1600, 960)
        _round_rect(screen, rect, PANEL_BG, 26)
        pygame.draw.rect(screen, PANEL_LINE, rect, 2, border_radius=26)
        blit_text(screen, "图例详情", (rect.x + 50, rect.y + 40), 34, WHITE,
                  bold=True)
        blit_text(screen, "· 节点类型 · 状态 · 操作 ·", (rect.right - 50,
                                                        rect.y + 52), 16,
                  TEXT_DIM, anchor="topright", mono=True)
        y = rect.y + 120
        for kind, (label, col, desc) in TYPE_META.items():
            icon = pygame.Rect(rect.x + 50, y, 44, 44)
            self._icon(screen, kind, icon, col)
            blit_text(screen, label, (rect.x + 116, y + 4), 22, TEXT_MID)
            blit_text(screen, desc, (rect.x + 300, y + 8), 17, TEXT_DIM)
            y += 58
        y += 10
        pygame.draw.line(screen, PANEL_LINE, (rect.x + 50, y),
                         (rect.right - 50, y), 1)
        y += 30
        tips = [
            ("状态", "HEAD 当前提交 / 已通关 / 可达 / 视野内 / 未探索"),
            ("点击", "点击可达节点进入；不可达会提示"),
            ("键盘", "方向键或 WASD 选择，Enter 进入，Tab 开关图例，Esc 返回"),
        ]
        for key, text in tips:
            blit_text(screen, key, (rect.x + 50, y), 18, AMBER, mono=True)
            blit_text(screen, text, (rect.x + 160, y), 18, TEXT_MID)
            y += 42
        blit_text(screen, "点击空白处 / Tab 关闭", (rect.centerx, rect.bottom - 40),
                  16, DIM2, anchor="midbottom")
