# -*- coding: utf-8 -*-
"""游戏内关卡编辑器：类似 Minecraft 的快捷栏 + 背包。

从关卡选择界面进入；左边是战场，底部快捷栏，按 E 打开背包。
左键放置/选中，右键删除，Tab 切换放置/连边，R 切换 STRONG/WEAK。
"""
import copy
import math

import pygame

from memory_run.const import (
    W, H, PLAY, BG, BG2, DIM, DIM2, WHITE, CYAN, AMBER, GREEN, RED,
    GOLD, PURPLE, blit_text, dim, panel, glow, vdist,
)
from memory_run.battle.constants import ENEMY_HP, ENEMY_COLORS
from memory_run.ui import layout as L
from memory_run.content.level_schema import (
    EDGE_TYPES, KEEP_ENEMIES, LevelError, ROOT_KIND, load_levels,
    new_level, node_hp, save_level, validate_level,
)


class LevelEditorScene:
    """关卡编辑状态；由 App 驱动 draw/handle，不自己跑主循环。"""

    def __init__(self, level):
        self.level = copy.deepcopy(level)
        # 快捷栏 9 格；默认只放一个 MINION，其余从背包里选。
        self.hotbar = [None] * 9
        self.hotbar[0] = "MINION"
        self.hot_index = 0
        self.wave_index = 0
        self.level.setdefault("extra_waves", [])
        self.inventory_open = False
        self.mode = "place"          # place / link
        self.edge_kind = "STRONG"
        self.edge_start = None
        self.selected = None
        self.dragging = False
        self.drag_off = (0.0, 0.0)
        self.status = "选择敌人 → 点击战场放置；E 打开背包"
        self.done = False
        self.reload = False
        self._levels_cache = None
        self._next_id = 1
        self._sync_next_id()

    @property
    def kind(self):
        return self.hotbar[self.hot_index]

    def _wave(self):
        if self.wave_index <= 0:
            self.level.setdefault("nodes", [])
            self.level.setdefault("edges", [])
            return self.level
        waves = self.level.setdefault("extra_waves", [])
        while len(waves) < self.wave_index:
            waves.append({"nodes": [], "edges": [], "wait": 1.5})
        waves[self.wave_index - 1].setdefault("nodes", [])
        waves[self.wave_index - 1].setdefault("edges", [])
        return waves[self.wave_index - 1]

    def _wave_count(self):
        return 1 + len(self.level.get("extra_waves", []))

    def _add_wave(self):
        self.level.setdefault("extra_waves", []).append(
            {"nodes": [], "edges": [], "wait": 1.5})
        self.wave_index = self._wave_count() - 1
        self.selected = None
        self.edge_start = None
        self.status = "新增波次 %d" % self._wave_count()

    def _copy_wave(self):
        src = self._wave()
        dst = {"nodes": [], "edges": [],
               "wait": float(src.get("wait", 1.5))}
        mapping = {}
        for node in src.get("nodes", []):
            new = copy.deepcopy(node)
            nid = "n%d" % self._next_id
            self._next_id += 1
            new["id"] = nid
            mapping[node.get("id")] = nid
            dst["nodes"].append(new)
        for edge in src.get("edges", []):
            a, b, kind = edge[0], edge[1], edge[2]
            if a in mapping and b in mapping:
                dst["edges"].append([mapping[a], mapping[b], kind])
        self.level.setdefault("extra_waves", []).append(dst)
        self.wave_index = self._wave_count() - 1
        self.selected = None
        self.edge_start = None
        self.status = "复制到第 %d 波（%d 个节点）" % (
            self.wave_index + 1, len(dst["nodes"]))

    def _delete_wave(self):
        if self.wave_index <= 0:
            self.status = "第一波不能删除"
            return
        self.level["extra_waves"].pop(self.wave_index - 1)
        self.wave_index = max(0, self.wave_index - 1)
        self.selected = None
        self.edge_start = None
        self.status = "已删除波次"

    # ------------------------------------------------------------ 坐标
    def _screen_pos(self, node):
        px, py = node["p"]
        return (int(PLAY.x + px * PLAY.w), int(PLAY.y + py * PLAY.h))

    def _world_p(self, pos):
        x = max(PLAY.x, min(PLAY.right - 1, pos[0]))
        y = max(PLAY.y, min(PLAY.bottom - 1, pos[1]))
        return ((x - PLAY.x) / PLAY.w, (y - PLAY.y) / PLAY.h)

    def _node_at(self, pos):
        best, best_d = None, L.ss(28)
        for n in self._wave()["nodes"]:
            d = vdist(pos[0], pos[1], *self._screen_pos(n))
            if d < best_d:
                best, best_d = n, d
        return best

    def _edge_at(self, pos):
        w = self._wave()
        by_id = {n["id"]: n for n in w["nodes"]}
        best, best_d = None, L.ss(9)
        for i, (a, b, _kind) in enumerate(w["edges"]):
            if a not in by_id or b not in by_id:
                continue
            d = _seg_dist(pos, self._screen_pos(by_id[a]),
                          self._screen_pos(by_id[b]))
            if d < best_d:
                best, best_d = i, d
        return best

    def _sync_next_id(self):
        nums = []
        for n in self._wave().get("nodes", []):
            nid = str(n.get("id", ""))
            if nid.startswith("n") and nid[1:].isdigit():
                nums.append(int(nid[1:]))
        self._next_id = max(nums + [0]) + 1

    # ------------------------------------------------------------ 编辑
    def _root(self):
        return next((n for n in self._wave()["nodes"]
                     if n["kind"] == ROOT_KIND), None)

    def _place(self, p):
        kind = self.kind
        if kind is None:
            self.status = "快捷栏是空的：按 E 打开背包选敌人"
            return
        for i in range(1):
            nid = "n%d" % self._next_id
            self._next_id += 1
            node = {
                "id": nid, "kind": kind,
                "p": [max(0.0, min(1.0, p[0])),
                      max(0.0, min(1.0, p[1]))],
                "name": "%s.%02d" % (kind, self._next_id),
                "hp": node_hp(kind),
            }
            if kind == "WARD":
                node["barrier"] = True
            if kind == "GC_CORE":
                node["boss"] = True
            w = self._wave()
            w["nodes"].append(node)
            root = self._root()
            if root is not None and root["id"] != nid:
                w["edges"].append([root["id"], nid, "STRONG"])
            self.selected = node
        self.status = "放置 %s" % kind

    def _delete_node(self, node):
        if node is None:
            return
        if node["kind"] == ROOT_KIND:
            self.status = "ROOT 不能删除"
            return
        nid = node["id"]
        w = self._wave()
        w["nodes"] = [n for n in w["nodes"] if n["id"] != nid]
        w["edges"] = [e for e in w["edges"] if e[0] != nid and e[1] != nid]
        if self.selected is node:
            self.selected = None
        self.status = "删除 " + nid

    def _delete_edge(self, idx):
        if idx is not None:
            self._wave()["edges"].pop(idx)
            self.status = "删除边"

    def _add_edge(self, a, b):
        if a is None or b is None or a is b:
            self.status = "不能连自己"
            return
        if a["id"] == b["id"]:
            self.status = "重复节点"
            return
        w = self._wave()
        if any(e[0] == a["id"] and e[1] == b["id"] for e in w["edges"]):
            self.status = "重复边"
            return
        w["edges"].append([a["id"], b["id"], self.edge_kind])
        self.status = "%s %s → %s" % (self.edge_kind, a["id"], b["id"])

    def _save(self):
        all_nodes = list(self.level.get("nodes", []))
        for wave in self.level.get("extra_waves", []):
            all_nodes.extend(wave.get("nodes", []))
        self.level["boss"] = any(bool(n.get("boss")) for n in all_nodes)
        errors = validate_level(self.level)
        if errors:
            self.status = "保存失败: " + "；".join(errors[:2])
            return False
        try:
            path = save_level(self.level)
        except LevelError as exc:
            self.status = str(exc)
            return False
        self.status = "已保存 " + path.name
        self.reload = True
        return True

    # ------------------------------------------------------------ 多关卡
    def _level_codes(self):
        if self._levels_cache is None:
            try:
                self._levels_cache = [lv.get("code", "?")
                                      for lv in load_levels()]
            except Exception:
                self._levels_cache = [self.level.get("code", "?")]
        return self._levels_cache

    def _level_pos(self):
        codes = self._level_codes()
        code = self.level.get("code")
        pos = codes.index(code) + 1 if code in codes else 0
        return pos, len(codes)

    def _load_level(self, lv, status=None):
        self.level = copy.deepcopy(lv)
        self.level.setdefault("extra_waves", [])
        self.wave_index = 0
        self.selected = None
        self.edge_start = None
        self.dragging = False
        self.mode = "place"
        self._sync_next_id()
        if status:
            self.status = status

    def _new_level(self):
        codes = set(self._level_codes())
        n = 1
        while ("custom_%02d" % n) in codes:
            n += 1
        if not self._save():
            self.status = "新建已取消：当前关卡保存失败"
            return
        code = "custom_%02d" % n
        lv = new_level(code=code, title="CUSTOM %02d" % n,
                       cn="自定义关卡 %02d" % n)
        try:
            save_level(lv)
        except LevelError as exc:
            self.status = "新建失败: " + str(exc)
            return
        self._levels_cache = None
        self._load_level(lv, "新建 %s（已保存）" % code)
        self.reload = True

    def _switch_level(self):
        if not self._save():
            self.status = "切换已取消：当前关卡保存失败"
            return
        try:
            levels = load_levels()
        except Exception as exc:
            self.status = "切换失败: %s" % exc
            return
        if not levels:
            self.status = "没有其它关卡"
            return
        codes = [lv.get("code") for lv in levels]
        cur = self.level.get("code")
        i = codes.index(cur) if cur in codes else -1
        nxt = levels[(i + 1) % len(levels)]
        self._levels_cache = codes
        self._load_level(nxt, "切换到 %s" % nxt.get("code"))
        self.reload = True

    # ------------------------------------------------------------ 输入
    def _button_rects(self):
        return {
            "save": L.rect(360, 14, 104, 36),
            "inventory": L.rect(468, 14, 92, 36),
            "mode": L.rect(564, 14, 150, 36),
            "edge": L.rect(718, 14, 124, 36),
            "wave_prev": L.rect(846, 14, 76, 36),
            "wave_next": L.rect(926, 14, 76, 36),
            "wave_add": L.rect(1006, 14, 76, 36),
            "wave_del": L.rect(1086, 14, 76, 36),
            "back": L.rect(1166, 14, 100, 36),
            "new": L.rect(1470, 14, 96, 36),
            "switch": L.rect(1576, 14, 96, 36),
        }

    def handle(self, ev):
        if ev.type == pygame.QUIT:
            self.done = True
            return False
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self.done = True
                return False
            if ev.key == pygame.K_e:
                self.inventory_open = not self.inventory_open
                return True
            if ev.key == pygame.K_TAB:
                self.mode = "link" if self.mode == "place" else "place"
                self.edge_start = None
                self.status = "模式: " + ("连边" if self.mode == "link" else "放置")
                return True
            if ev.key == pygame.K_c:
                self._copy_wave()
                return True
            if ev.key == pygame.K_r:
                self.edge_kind = "WEAK" if self.edge_kind == "STRONG" else "STRONG"
                self.status = "边类型: " + self.edge_kind
                return True
            if ev.key == pygame.K_b and self.selected:
                self.selected["boss"] = not bool(self.selected.get("boss"))
                self.status = "Boss: %s" % self.selected["boss"]
                return True
            if ev.key in (pygame.K_DELETE, pygame.K_BACKSPACE):
                self._delete_node(self.selected)
                return True
            if ev.key == pygame.K_s and (pygame.key.get_mods() & pygame.KMOD_CTRL):
                self._save()
                return True
            if pygame.K_1 <= ev.key <= pygame.K_9:
                self.hot_index = ev.key - pygame.K_1
                self.selected = None
                self.status = "当前: " + (self.kind or "空")
                return True
            if ev.key == pygame.K_LEFTBRACKET:
                if self.wave_index > 0:
                    self.wave_index -= 1
                    self.selected = None
                    self.edge_start = None
                    self.status = "波次 %d/%d" % (self.wave_index + 1,
                                                  self._wave_count())
                return True
            if ev.key == pygame.K_RIGHTBRACKET:
                if self.wave_index + 1 < self._wave_count():
                    self.wave_index += 1
                    self.selected = None
                    self.edge_start = None
                    self.status = "波次 %d/%d" % (self.wave_index + 1,
                                                  self._wave_count())
                return True
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN:
            if ev.button == 3:
                n = self._node_at(ev.pos)
                if n:
                    self._delete_node(n)
                else:
                    self._delete_edge(self._edge_at(ev.pos))
                return True
            if ev.button != 1:
                return True
            for key, r in self._button_rects().items():
                if r.collidepoint(ev.pos):
                    if key == "save":
                        self._save()
                    elif key == "inventory":
                        self.inventory_open = not self.inventory_open
                    elif key == "mode":
                        self.mode = "link" if self.mode == "place" else "place"
                        self.edge_start = None
                    elif key == "edge":
                        self.edge_kind = "WEAK" if self.edge_kind == "STRONG" else "STRONG"
                    elif key == "wave_prev" and self.wave_index > 0:
                        self.wave_index -= 1
                        self.selected = None
                        self.edge_start = None
                    elif key == "wave_next" and self.wave_index + 1 < self._wave_count():
                        self.wave_index += 1
                        self.selected = None
                        self.edge_start = None
                    elif key == "wave_add":
                        self._add_wave()
                    elif key == "wave_del":
                        self._delete_wave()
                    elif key == "new":
                        self._new_level()
                    elif key == "switch":
                        self._switch_level()
                    elif key == "back":
                        self.done = True
                        return False
                    return True
            if self.inventory_open:
                self._inventory_click(ev.pos)
                return True
            # 快捷栏
            for i in range(9):
                r = self._hotbar_rect(i)
                if r.collidepoint(ev.pos):
                    self.hot_index = i
                    self.selected = None
                    self.status = "当前: " + (self.kind or "空")
                    return True
            if not PLAY.collidepoint(ev.pos):
                return True
            n = self._node_at(ev.pos)
            if self.mode == "link":
                if n is not None:
                    if self.edge_start is None:
                        self.edge_start = n
                        self.status = "连边起点: " + n["id"]
                    else:
                        self._add_edge(self.edge_start, n)
                        self.edge_start = None
                return True
            if n is not None:
                self.selected = n
                self.dragging = True
                cx, cy = self._screen_pos(n)
                self.drag_off = (ev.pos[0] - cx, ev.pos[1] - cy)
            else:
                self._place(self._world_p(ev.pos))
            return True
        if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            self.dragging = False
            return True
        if ev.type == pygame.MOUSEMOTION and self.dragging and self.selected:
            px = (ev.pos[0] - self.drag_off[0] - PLAY.x) / PLAY.w
            py = (ev.pos[1] - self.drag_off[1] - PLAY.y) / PLAY.h
            self.selected["p"] = [max(0.0, min(1.0, px)),
                                  max(0.0, min(1.0, py))]
            return True
        return True

    def _hotbar_rect(self, i):
        return pygame.Rect(L.sx(24 + i * 112), H - L.sy(98), L.sx(104),
                           L.sy(74))

    def _inventory_rects(self):
        rects = []
        for i, kind in enumerate(KEEP_ENEMIES):
            col, row = i % 4, i // 4
            rects.append((kind, pygame.Rect(L.sx(340 + col * 230),
                                            L.sy(260 + row * 190),
                                            L.sx(210), L.sy(170))))
        return rects

    def _inventory_click(self, pos):
        for kind, r in self._inventory_rects():
            if r.collidepoint(pos):
                # 放进当前快捷栏槽位；7 种正好一一对应
                self.hotbar[self.hot_index] = kind
                self.inventory_open = False
                self.status = "背包选择: " + kind
                return
        if not L.rect(300, 210, 1000, 480).collidepoint(pos):
            self.inventory_open = False

    # ------------------------------------------------------------ 绘制
    def draw(self, screen):
        screen.fill(BG)
        self._draw_canvas(screen)
        self._draw_top(screen)
        self._draw_hotbar(screen)
        if self.inventory_open:
            self._draw_inventory(screen)
        self._draw_status(screen)

    def _draw_canvas(self, s):
        pygame.draw.rect(s, BG2, PLAY)
        step = L.sx(80)
        for x in range(0, W + 1, step):
            pygame.draw.line(s, (13, 18, 25), (x, PLAY.y), (x, PLAY.bottom), 1)
        for y in range(0, PLAY.h + 1, step):
            pygame.draw.line(s, (13, 18, 25), (0, y), (W, y), 1)
        pygame.draw.rect(s, (48, 64, 82), PLAY, 1)
        w = self._wave()
        by_id = {n["id"]: n for n in w["nodes"]}
        for a, b, kind in w["edges"]:
            if a not in by_id or b not in by_id:
                continue
            p1, p2 = self._screen_pos(by_id[a]), self._screen_pos(by_id[b])
            color = PURPLE if kind == "WEAK" else CYAN
            if kind == "WEAK":
                _dashed(s, color, p1, p2, dash=L.ss(8), gap=L.ss(6),
                        width=L.ss(2))
            else:
                pygame.draw.line(s, dim(color, 0.75), p1, p2, L.ss(2))
        for n in w["nodes"]:
            x, y = self._screen_pos(n)
            col = ENEMY_COLORS.get(n["kind"], WHITE)
            if n["kind"] == ROOT_KIND:
                col = (180, 196, 214)
            if self.selected is n:
                pygame.draw.circle(s, CYAN, (x, y), L.ss(24), L.ss(2))
            glow(s, x, y, L.ss(24), col, 0.12)
            if n["kind"] == ROOT_KIND:
                r = L.ss(16)
                pts = [(x, y - r), (x + r, y), (x, y + r), (x - r, y)]
                pygame.draw.polygon(s, dim(col, 0.7), pts, L.ss(2))
            else:
                pygame.draw.circle(s, dim(col, 0.8), (x, y), L.ss(15),
                                   L.ss(2))
                pygame.draw.circle(s, col, (x, y), L.ss(3))
            blit_text(s, n["id"], (x, y + L.sy(22)), L.ss(11), DIM2, mono=True,
                      anchor="center")
            if n.get("boss"):
                blit_text(s, "BOSS", (x, y - L.sy(26)), L.ss(9), GOLD,
                          mono=True, anchor="center")
        if self.edge_start is not None:
            p1 = self._screen_pos(self.edge_start)
            pygame.draw.line(s, GOLD, p1, pygame.mouse.get_pos(), L.ss(1))

    def _draw_top(self, s):
        panel(s, pygame.Rect(0, 0, W, L.sy(64)), (8, 12, 18), (40, 56, 70), 0,
              alpha=235)
        pos, total = self._level_pos()
        head = "关卡编辑  //  " + self.level.get("code", "?")
        if total and pos:
            head += "  (%d/%d)" % (pos, total)
        if str(self.level.get("type") or "battle").lower() == "shop":
            head += "  · SHOP"
        blit_text(s, head, (L.sx(20), L.sy(18)), L.ss(17), WHITE, bold=True)
        blit_text(s, self.level.get("cn", ""), (L.sx(20), L.sy(42)), L.ss(10),
                  DIM2)
        labels = {
            "save": "保存", "inventory": "背包 E",
            "mode": "连边" if self.mode == "link" else "放置",
            "edge": self.edge_kind,
            "wave_prev": "<", "wave_next": ">",
            "wave_add": "+波", "wave_del": "-波",
            "back": "返回 Esc",
            "new": "新建", "switch": "切换",
        }
        for key, r in self._button_rects().items():
            pygame.draw.rect(s, (12, 18, 26), r, border_radius=L.ss(4))
            pygame.draw.rect(s, CYAN if key != "back" else DIM2, r, 1,
                             border_radius=L.ss(4))
            blit_text(s, labels[key], r.center,
                      L.ss(14) if key.startswith("wave") else L.ss(15),
                      WHITE, mono=True, anchor="center")
        wavetxt = "WAVE %d/%d" % (self.wave_index + 1,
                                    self._wave_count())
        if self.wave_index > 0:
            wavetxt += "  WAIT %.1fs" % float(
                self._wave().get("wait", 1.5))
        blit_text(s, wavetxt, (L.sx(1280), L.sy(16)), L.ss(11),
                  AMBER, mono=True)

    def _draw_hotbar(self, s):
        panel(s, pygame.Rect(0, H - L.sy(112), W, L.sy(112)), (7, 10, 15),
              (36, 48, 62), 0, alpha=240)
        blit_text(s, "快捷栏  1-9 选择  ·  E 背包  ·  左键放置  ·  右键删除  ·  Tab 连边  ·  C 复制上一波",
                  (L.sx(24), H - L.sy(132)), L.ss(10), DIM2, mono=True)
        for i, kind in enumerate(self.hotbar):
            r = self._hotbar_rect(i)
            on = i == self.hot_index
            pygame.draw.rect(s, (18, 28, 38) if on else (10, 14, 20), r,
                             border_radius=L.ss(4))
            pygame.draw.rect(s, CYAN if on else (40, 52, 66), r,
                             L.ss(2) if on else 1, border_radius=L.ss(4))
            blit_text(s, str(i + 1), (r.x + L.sx(7), r.y + L.sy(5)), L.ss(9),
                      DIM2, mono=True)
            if kind is None:
                blit_text(s, "空", (r.centerx, r.y + L.sy(28)), L.ss(10), DIM2,
                          anchor="center")
                continue
            blit_text(s, kind, (r.centerx, r.y + L.sy(25)), L.ss(11),
                      ENEMY_COLORS.get(kind, WHITE), mono=True, anchor="center")
            blit_text(s, str(ENEMY_HP.get(kind, "?")),
                      (r.centerx, r.y + L.sy(47)), L.ss(9), DIM2, mono=True,
                      anchor="center")

    def _draw_inventory(self, s):
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((4, 6, 9, 190))
        s.blit(ov, (0, 0))
        panel(s, L.rect(300, 210, 1000, 480), (10, 14, 20), (60, 90, 110),
              L.ss(8), alpha=248)
        blit_text(s, "敌人背包", (L.sx(330), L.sy(228)), L.ss(26), WHITE,
                  bold=True)
        blit_text(s, "点击一种敌人 → 放入当前快捷栏槽位",
                  (L.sx(330), L.sy(260)), L.ss(11), DIM2)
        for kind, r in self._inventory_rects():
            pygame.draw.rect(s, (12, 18, 26), r, border_radius=L.ss(5))
            pygame.draw.rect(s, dim(ENEMY_COLORS.get(kind, WHITE), 0.6), r, 1,
                             border_radius=L.ss(5))
            blit_text(s, kind, (r.x + L.sx(12), r.y + L.sy(12)), L.ss(16),
                      ENEMY_COLORS.get(kind, WHITE), mono=True, bold=True)
            blit_text(s, "HP %s" % ENEMY_HP.get(kind, "?"),
                      (r.x + L.sx(12), r.y + L.sy(40)), L.ss(10), DIM,
                      mono=True)
            blit_text(s, "点击选择", (r.centerx, r.bottom - L.sy(20)),
                      L.ss(10), DIM2, anchor="center")

    def _draw_status(self, s):
        blit_text(s, self.status, (L.sx(24), H - L.sy(22)), L.ss(10), AMBER,
                  mono=True)


def _seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    if dx == dy == 0:
        return vdist(p[0], p[1], ax, ay)
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) /
                            (dx * dx + dy * dy)))
    return vdist(p[0], p[1], ax + t * dx, ay + t * dy)


def _dashed(s, color, a, b, dash=8, gap=6, width=2):
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay)
    if length <= 0:
        return
    ux, uy = (bx - ax) / length, (by - ay) / length
    t = 0.0
    while t < length:
        e = min(length, t + dash)
        pygame.draw.line(s, color, (ax + ux * t, ay + uy * t),
                         (ax + ux * e, ay + uy * e), width)
        t += dash + gap
