# -*- coding: utf-8 -*-
from .deps import *

class EnemiesMixin:
    def add_reinforcements(self, by_id):
        """提高压力但不堆小怪：给编队补 WARD/PYLON 支援，而不是塞 MINION。"""
        if self.room.get("tutorial") or self.room.get("boss"):
            self.wave_left = 1 if int(self.room.get("danger", 1)) >= 8 else 0
            return
        danger = int(self.room.get("danger", 1))
        parent = by_id.get("scope")
        for n in self.graph.nodes:
            if n.kind in ("SENTINEL", "ALLOCATOR"):
                parent = n
                break
        if parent is None:
            return
        has_ward = any(n.kind == "WARD" for n in self.graph.nodes)
        if danger >= 5 and not has_ward:
            x = PLAY.centerx + PLAY.w * 0.22
            y = PLAY.y + PLAY.h * 0.28
            w = Node("WARD", x, y, "SUPPORT.WARD",
                     hp=45 + danger * 6, r=18)
            w.data["barrier"] = True
            w.timers["atk"] = self.run.rng.uniform(0.8, 2.0)
            w.timers["special"] = 2.0
            w.hostile = True
            w.targetable = True
            w.spawn_t = 0.0
            w.born_anim = 0.45
            self.graph.add_node(w)
            self.graph.add_edge(parent, w, STRONG, unique=False)
            by_id["support_ward"] = w
        if danger >= 8:
            x = PLAY.centerx - PLAY.w * 0.24
            y = PLAY.y + PLAY.h * 0.30
            p = Node("PYLON", x, y, "SUPPORT.PYLON",
                     hp=35 + danger * 4, r=17)
            p.hostile = True
            p.targetable = True
            p.timers["atk"] = self.run.rng.uniform(0.8, 2.2)
            p.spawn_t = 0.0
            p.born_anim = 0.45
            self.graph.add_node(p)
            self.graph.add_edge(parent, p, STRONG, unique=False)
            by_id["support_pylon"] = p
        self.wave_left = 1 if danger >= 8 else 0
        self.wave_t = 8.0

    def spawn_wave(self):
        if self.wave_left <= 0 or self.room.get("tutorial"):
            return
        hubs = [n for n in self.graph.nodes if n.alive and
                n.kind in ("SENTINEL", "ALLOCATOR", "GC_CORE",
                           "AUDITOR", "KERNEL")]
        parent = hubs[0] if hubs else self.root
        if parent is None:
            return
        danger = int(self.room.get("danger", 1))
        # 协同增援：一个带辐条的 SENTINEL，而不是两隻小怪
        x = clamp(parent.x + self.run.rng.uniform(-90, 90),
                  PLAY.x + 30, PLAY.right - 30)
        y = clamp(parent.y + self.run.rng.uniform(60, 120),
                  PLAY.y + 30, PLAY.bottom - 30)
        e = Node("SENTINEL", x, y, "REINFORCE.ELITE",
                 hp=50 + danger * 6, r=20)
        e.hostile = True
        e.targetable = True
        e.timers["atk"] = self.run.rng.uniform(0.8, 2.0)
        e.spawn_t = 0.0
        e.born_anim = 0.45
        self.graph.add_node(e)
        self.graph.add_edge(parent, e, STRONG, unique=False)
        self.by_id[f"wave{self.wave_left}"] = e
        self.wave_left -= 1
        self.toast("敌方支援到位：SENTINEL 加入编队", 1.6)
        self.bus.emit(events.BATTLE_REINFORCEMENT, x=x, y=y)

    def update_waves(self, dt):
        if self.state != "playing" or self.wave_left <= 0:
            return
        self.wave_t -= dt
        if self.wave_t <= 0:
            self.spawn_wave()

    def _make_wave_node(self, spec, by_id):
        kind = spec["kind"]
        n = Node(kind, 0, 0, spec.get("name") or kind)
        hp = spec.get("hp")
        n.hp = n.max_hp = float(hp if hp is not None else DEFAULT_HP.get(kind, 40))
        n.data.update({k: v for k, v in spec.items()
                       if k not in ("id", "kind", "p", "name", "hp")})
        if kind == "ROOT":
            n.immortal = True
            n.collectible = False
            n.hostile = False
            n.targetable = False
            n.r = 15
        elif kind == "BOMB":
            n.r = 22
            n.data["destructor"] = True
        elif kind in ("GC_CORE", "AUDITOR", "KERNEL"):
            n.r = 40
            n.data["boss"] = n.data.get("boss", kind.lower())
            n.collectible = kind == "KERNEL"
            n.immortal = kind != "KERNEL"
        elif kind == "PYLON":
            n.r = 24
        elif kind == "CRAWLER":
            n.r = 26
            n.data["necro"] = True
        elif kind == "ERASER":
            n.r = 32
        else:
            n.r = 24 if n.max_hp < 100 else 28
        px, py = spec.get("p", (0.5, 0.5))
        n.x = PLAY.x + px * PLAY.w
        n.y = PLAY.y + py * PLAY.h
        n.timers["atk"] = self.run.rng.uniform(1.8, 3.0)
        n.timers["special"] = self.run.rng.uniform(2.0, 5.0)
        n.timers["phase"] = 0.0
        n.data["barrier_used"] = False
        n.born_anim = 0.45
        self.graph.add_node(n)
        by_id[spec["id"]] = n
        return n

    def spawn_extra_wave(self):
        if not self.extra_waves:
            return
        room = self.extra_waves.pop(0)
        by_id = {}
        for spec in room["nodes"]:
            self._make_wave_node(spec, by_id)
        for a, b, kind in room["edges"]:
            if a in by_id and b in by_id:
                self.graph.add_edge(by_id[a], by_id[b], kind, unique=False)
        self.by_id.update(by_id)
        self.root = by_id.get("scope", self.root)
        self.room = room
        self.wave_index += 1
        self.wave_wait = 0.0
        self.toast(f"WAVE {self.wave_index} / {self.wave_index + len(self.extra_waves)}", 1.6)

    def update_extra_wave(self, dt):
        if self.wave_wait <= 0:
            return
        self.wave_wait -= dt
        if self.wave_wait <= 0:
            self.spawn_extra_wave()

    def update_enemies(self, dt):
        for n in list(self.graph.nodes):
            if not n.alive or not n.hostile or n.kind == "ROOT":
                continue
            if n.stun > 0:
                continue
            held = self.graph.between(self.player_node, n, STRONG)
            if held:
                n.data["held"] = True
                continue
            n.data["held"] = False
            if n.data.get("cast_disable", 0) > 0:
                continue
            if n.data.get("boss"):
                self.update_boss(n, dt)
                continue
            if n.kind in ("LUNGER", "EXECUTOR"):
                self.update_melee(n, dt)
                continue
            if n.kind == "MINION":
                self.enemy_move(n, dt, 72.0, 175.0)
                self.enemy_attack(n, dt, 2.2, 180, 4.0, RED)
            elif n.kind == "SENTINEL":
                self.enemy_attack(n, dt, 2.6, 210, 5.0, AMBER)
            elif n.kind == "PYLON":
                self.enemy_attack(n, dt, 3.2, 190, 4.0, MAGENTA)
            elif n.kind == "CYCLER":
                self.cycler_tick(n, dt)
                self.enemy_attack(n, dt, 2.8, 220, 5.0, PURPLE)
            elif n.kind == "ALLOCATOR":
                self.enemy_attack(n, dt, 3.4, 160, 3.0, TEAL)
                n.timers["special"] -= dt
                if n.timers["special"] <= 0:
                    n.timers["special"] = 5.0
                    self.spawn_minion(n)
            elif n.kind == "WARD":
                # 支援位：周期性给最近友军套盾，而不是自己站桩
                n.timers["special"] = n.timers.get("special", 0.0) - dt
                if n.timers["special"] <= 0:
                    n.timers["special"] = 4.0
                    allies = [x for x in self.graph.hostiles()
                              if x.alive and x is not n and x.kind != "ROOT"]
                    if allies:
                        allies.sort(key=lambda x: vdist(n.x, n.y, x.x, x.y))
                        t = allies[0]
                        t.data["shield_t"] = 4.0
                        self.bus.emit(events.BATTLE_WARD, target=t)
            elif n.kind == "KERNEL":
                self.enemy_attack(n, dt, 2.0, 230, 6.0, CYAN)
            elif n.kind == "BOMB":
                self.enemy_move(n, dt, 60.0, 90.0)
            elif n.kind == "QUANTIZER":
                self.enemy_attack(n, dt, 3.0, 170, 4.0, GREEN)
            elif n.kind == "GLITCH":
                self.enemy_move(n, dt, 90.0, 140.0)
                self.enemy_attack(n, dt, 2.4, 180, 4.0, PURPLE)
            elif n.kind == "CRAWLER":
                self.enemy_move(n, dt, 110.0, 120.0)
                self.enemy_attack(n, dt, 2.8, 180, 5.0, AMBER, necro=True)
            elif n.kind == "ERASER":
                self.enemy_attack(n, dt, 2.2, 240, 6.0, WHITE)

    def update_melee(self, n, dt):
        cfg = {
            "LUNGER":   (150.0, 62.0, 0.45, 150.0, 10.0, 2.6),
            "EXECUTOR": (85.0, 90.0, 0.85, 205.0, 24.0, 3.6),
        }[n.kind]
        speed, keep, windup, reach, dmg, period = cfg
        edge = n.data.get("attack_edge")
        if edge is not None and edge.alive:
            n.data["attack_t"] = n.data.get("attack_t", 0.5) - dt
            if n.data["attack_t"] <= 0:
                self.graph.remove_edge(edge)
                n.data["attack_edge"] = None
                if self.state == "playing":
                    self.damage_player(n.data.get("melee_dmg", dmg), force=True)
                    self.bus.emit(events.BATTLE_MELEE_HIT, node=n,
                                  player=self.player_node)
            return
        n.data["attack_edge"] = None
        if n.data.get("windup", 0.0) > 0:
            n.data["windup"] -= dt
            if n.data["windup"] <= 0:
                e = self.graph.add_edge(n, self.player_node, PARRY,
                                        unique=False)
                if e is not None:
                    n.data["attack_edge"] = e
                    n.data["attack_t"] = 0.5
                    n.data["melee_dmg"] = dmg
                    self.bus.emit(events.BATTLE_MELEE_TELEGRAPH, node=n)
            return
        self.enemy_move(n, dt, speed, keep)
        n.timers["atk"] = n.timers.get("atk", 0.0) - dt
        d = vdist(n.x, n.y, self.player_node.x, self.player_node.y)
        if n.timers["atk"] <= 0 and d <= reach:
            n.data["windup"] = windup
            n.timers["atk"] = period * self.run.rng.uniform(0.9, 1.15)
            self.bus.emit(events.BATTLE_MELEE_WINDUP, node=n)

    def enemy_move(self, n, dt, speed, keep):
        dx = self.player_node.x - n.x
        dy = self.player_node.y - n.y
        d = math.hypot(dx, dy) or 1
        if d > keep:
            n.x += dx / d * speed * dt
            n.y += dy / d * speed * dt
        elif d < keep * 0.65:
            n.x -= dx / d * speed * 0.5 * dt
            n.y -= dy / d * speed * 0.5 * dt
        n.x = clamp(n.x, PLAY.x + n.r, PLAY.right - n.r)
        n.y = clamp(n.y, PLAY.y + n.r, PLAY.bottom - n.r)

    def enemy_attack(self, n, dt, period, speed, dmg, color, necro=False):
        n.timers["atk"] = n.timers.get("atk", 0.0) - dt
        if n.timers["atk"] > 0:
            return
        n.timers["atk"] = period * self.run.rng.uniform(0.85, 1.15)
        rank = int(self.room.get("danger", 1))
        shots = 1 + (1 if rank >= 3 else 0) + (1 if rank >= 6 else 0)
        if rank >= 9:
            shots += 1
        if self.room.get("boss"):
            shots = max(shots, 2)
        n.timers["atk"] *= max(0.62, 1.0 - 0.045 * rank)
        if n.data.get("weak_mark"):
            dmg *= 0.65
        dmg *= 1.0 + max(0, rank - 3) * 0.04
        ang0 = math.atan2(self.player_node.y - n.y, self.player_node.x - n.x)
        sp = speed * (0.65 if self.slow_t > 0 else 1.0) * 1.06
        for i in range(shots):
            ang = ang0 + (i - (shots - 1) / 2) * 0.14
            p = Projectile(n.x, n.y, math.cos(ang) * sp,
                           math.sin(ang) * sp,
                           5 if dmg < 5 else 7, dmg, color, necro=necro)
            self.projectiles.append(p)
        self.bus.emit(events.BATTLE_ENEMY_SHOT, node=n)

    def cycler_tick(self, n, dt):
        partner_id = n.data.get("partner")
        if not partner_id:
            return
        other = self.by_id.get(partner_id)
        if other is None or not other.alive:
            return
        if self.graph.between(n, other, WEAK):
            return
        if self.graph.between(n, other, STRONG):
            return
        n.timers["special"] -= dt
        if n.timers["special"] <= 0:
            n.timers["special"] = 1.6
            self.graph.add_edge(n, other, STRONG, unique=False)
            self.bus.emit(events.BATTLE_CYCLER_LINK, node=n, other=other)
            self.toast("CYCLER 重建了强引用环")

    def spawn_minion(self, parent):
        if not parent.alive:
            return
        alive = [n for n in self.graph.nodes if n.alive and n.kind == "MINION"]
        if len(alive) > 8:
            return
        ang = self.run.rng.uniform(0, math.tau)
        x = clamp(parent.x + math.cos(ang) * 80, PLAY.x + 24, PLAY.right - 24)
        y = clamp(parent.y + math.sin(ang) * 80, PLAY.y + 24, PLAY.bottom - 24)
        m = Node("MINION", x, y, "SPAWN.{}".format(len(alive) + 1))
        m.hp = m.max_hp = 22.0 + self.run.bosses_cleared * 8
        m.r = 20
        m.timers["atk"] = 1.8
        self.graph.add_node(m)
        self.graph.add_edge(parent, m, STRONG, unique=False)
        self.bus.emit(events.BATTLE_MINION_SPAWN, x=x, y=y)

    def gc_ring(self, n):
        """GC_CORE 的全屏/核心暴露环形弹幕。"""
        for i in range(10):
            ang = i * math.tau / 10 + self.time * 0.2
            self.projectiles.append(Projectile(
                n.x, n.y, math.cos(ang) * 150, math.sin(ang) * 150,
                7, 5.0, MAGENTA))
        self.bus.emit(events.BATTLE_BOSS_RING, node=n)

    def spawn_gc_pylons(self, n):
        """二阶段固定三角生成 3 根 80 HP 塔架。"""
        positions = ((0.20, 0.62), (0.50, 0.72), (0.80, 0.62))
        for i, (px, py) in enumerate(positions):
            p = Node("PYLON", PLAY.x + px * PLAY.w, PLAY.y + py * PLAY.h,
                     f"PHASE.PYLON.{i + 1}", hp=80)
            p.r = 24
            p.hostile = True
            p.targetable = True
            p.timers["atk"] = self.run.rng.uniform(1.8, 3.0)
            p.spawn_t = 0.0
            p.born_anim = 0.45
            self.graph.add_node(p)
            if self.root:
                self.graph.add_edge(self.root, p, STRONG, unique=False)
            self.graph.add_edge(n, p, STRONG, unique=False)
        n.data["pylons_up"] = True
        n.data["phase2"] = True
        n.data["exposed_announced"] = False
        n.data["invuln"] = True
        n.timers["special"] = 6.0
        n.timers["phase"] = 4.0
        self.clock.slow(0.4, 0.4)
        self.bus.emit(events.BATTLE_BOSS_PHASE, node=n)
        self.toast("核心进入第二阶段：三根塔架生成", 2.0)

    def update_boss(self, n, dt):
        boss = n.data.get("boss")
        if boss == "gc":
            alive_pylons = [p for p in self.graph.nodes if p.alive and p.kind == "PYLON"]
            if "pylons_up" not in n.data:
                n.data["pylons_up"] = bool(alive_pylons)

            # 半血：旧塔架理论上已被拆完；生成第二阶段 3 根塔架。
            if (not n.data.get("phase2") and n.hp <= n.max_hp * 0.5
                    and not alive_pylons):
                self.spawn_gc_pylons(n)
                return

            if alive_pylons:
                n.data["invuln"] = True
                n.data["pylons_up"] = True
                # 有塔架时持续召唤；GC_CORE 每 4 秒召唤 1 只。
                n.timers["phase"] = n.timers.get("phase", 0.0) - dt
                if n.timers["phase"] <= 0:
                    n.timers["phase"] = 4.0
                    self.spawn_minion(n)
                # 第二阶段 + 有塔架：周期性全屏弹幕。
                if n.data.get("phase2"):
                    n.timers["special"] -= dt
                    if n.timers["special"] <= 0:
                        n.timers["special"] = 6.0
                        self.gc_ring(n)
                return

            n.data["invuln"] = False
            if n.data.get("pylons_up", True):
                # 最后一根塔架断裂：一次短促的核心暴露爆发。
                n.data["pylons_up"] = False
                n.data["exposed_announced"] = True
                self.bus.emit(events.BATTLE_PYLON_DOWN, node=n)
                self.gc_ring(n)
                self.clock.slow(0.25, 0.35)
                self.toast("核心暴露爆发", 1.6)
                self.bus.emit(events.BATTLE_BOSS_EXPOSED, node=n)

            # 无塔架：低攻击欲，不召唤、不放周期性全屏。
            self.enemy_attack(n, dt, 3.2, 220, 6.0, MAGENTA)
        elif boss == "auditor":
            self.enemy_attack(n, dt, 2.4, 210, 6.0, AMBER)
            n.timers["special"] -= dt
            if n.timers["special"] <= 0:
                n.timers["special"] = 6.5
                corrupted = False
                if len(self.deck.grid.dead) - self.start_dead < 3:
                    if self.run.add_dead_cells(1):
                        corrupted = True
                        self.toast("审计员烧坏了 1 个空闲格｜用 ECC 修回来")
                self.bus.emit(events.BATTLE_AUDIT, node=n, corrupted=corrupted)
        elif boss == "kernel":
            self.enemy_attack(n, dt, 2.6, 230, 6.0, CYAN)
            n.timers["special"] -= dt
            if n.timers["special"] <= 0:
                n.timers["special"] = 3.5
                ang = math.atan2(self.player_node.y - n.y, self.player_node.x - n.x)
                for off in (-0.25, 0, 0.25):
                    self.projectiles.append(Projectile(
                        n.x, n.y, math.cos(ang + off) * 210,
                        math.sin(ang + off) * 210, 6, 5.0, CYAN))

    def update_projectiles(self, dt):
        slow = 0.7 if self.slow_t > 0 else 1.0
        for p in list(self.projectiles):
            p.x += p.vx * dt * slow
            p.y += p.vy * dt * slow
            p.life -= dt
            if p.life <= 0 or not PLAY.collidepoint(p.x, p.y):
                self.projectiles.remove(p)
                continue
            if vdist(p.x, p.y, self.player_node.x, self.player_node.y) < p.r + PLAYER_R:
                self.projectiles.remove(p)
                self.damage_player(p.dmg, force=True)
                if p.necro:
                    if len(self.deck.grid.dead) - self.start_dead < 3:
                        if self.run.add_dead_cells(1):
                            self.bus.emit(events.BATTLE_BAD_ACCESS,
                                          player=self.player_node)

    # ================================================================ 结算
