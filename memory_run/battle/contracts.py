# -*- coding: utf-8 -*-
"""Application-layer service contracts and the two first enemy groups.

Owner: A.  The contract is a small per-room state machine.  UI keeps reading
the plain ``Battle.contract`` dict; no extra resource bar or event is needed.
"""
from .deps import *


class ContractsMixin:
    # ------------------------------------------------------------ lifecycle
    def init_contract(self):
        """Build the single room contract after nodes/edges are in the graph."""
        self.contract = None
        source = next(
            (n for n in self.graph.nodes
             if n.alive and n.kind in ("AD_SERVER", "AUTH_GATE")),
            None,
        )
        if source is None:
            self._refresh_contract_targets()
            return
        if source.kind == "AD_SERVER":
            cid = "popup_ad"
            duration = APP_POPUP_CLAUSE_TIME
            text = "6 秒内关闭 1 个弹窗"
        else:
            cid = "login_verify"
            duration = APP_LOGIN_CLAUSE_TIME
            text = "8 秒内完成人机验证"
        source.data["clause_source"] = True
        source.data.setdefault("exposed_t", 0.0)
        source.data.setdefault("shield_hp", 0.0)
        self.contract = {
            "active": True,
            "state": "active",       # active / fulfilled / broken / source_dead
            "id": cid,
            "title": "服务条款",
            "text": text,
            "timer": duration,
            "duration": duration,
            "source": source,
            "source_uid": source.uid,
            "breaches": 0,
            "last_result": None,
            "exposed_t": 0.0,
            "anchor": None,
        }
        self._ensure_contract_links(source, cid)
        self._assign_popup_slots()
        self._refresh_contract_targets()

    def update_contract(self, dt):
        c = self.contract
        if c is None:
            return
        src = c.get("source")
        if c.get("active") and (src is None or not src.alive):
            self._end_contract("source_dead")
        if c.get("exposed_t", 0.0) > 0:
            c["exposed_t"] = max(0.0, c["exposed_t"] - dt)
        if src is not None and src.alive and src.data.get("exposed_t", 0.0) > 0:
            src.data["exposed_t"] = max(0.0, src.data["exposed_t"] - dt)
        if c.get("active"):
            c["timer"] = max(0.0, c.get("timer", 0.0) - dt)
            if c["timer"] <= 0.0:
                self._breach_contract()
        self._refresh_contract_targets()

    # ------------------------------------------------------------ outcomes
    def _fulfill_contract(self, reason="fulfill"):
        c = self.contract
        if c is None or not c.get("active"):
            return
        c["active"] = False
        c["state"] = "fulfilled"
        c["last_result"] = "fulfill"
        c["timer"] = 0.0
        src = c.get("source")
        if src is not None and src.alive:
            src.data["exposed_t"] = max(
                float(src.data.get("exposed_t", 0.0)), APP_CONTRACT_EXPOSE_TIME)
            c["exposed_t"] = max(c.get("exposed_t", 0.0),
                                 APP_CONTRACT_EXPOSE_TIME)
        self.toast("履约：条款已满足", 1.8)
        self._refresh_contract_targets()

    def _breach_contract(self):
        c = self.contract
        if c is None or not c.get("active"):
            return
        c["breaches"] = int(c.get("breaches", 0)) + 1
        c["last_result"] = "breach"
        c["timer"] = c.get("duration", 0.0)
        src = c.get("source")
        if src is not None and src.alive:
            src.data["shield_hp"] = (
                float(src.data.get("shield_hp", 0.0) or 0.0)
                + APP_CLAUSE_BREACH_SHIELD
            )
        self.damage_player(APP_CLAUSE_BREACH_DAMAGE, force=True)
        self.toast("违约：服务条款惩罚", 1.8)
        self._refresh_contract_targets()

    def _break_contract(self):
        c = self.contract
        if c is None or not c.get("active"):
            return
        c["active"] = False
        c["state"] = "broken"
        c["last_result"] = "broken"
        c["timer"] = 0.0
        src = c.get("source")
        if src is not None and src.alive:
            src.stun = max(src.stun, 2.0)
            src.data["exposed_t"] = max(
                float(src.data.get("exposed_t", 0.0)), 2.0)
            c["exposed_t"] = max(c.get("exposed_t", 0.0), 2.0)
        self.toast("破解：条款锚点已断开", 1.8)
        self._refresh_contract_targets()

    def _end_contract(self, state):
        c = self.contract
        if c is None:
            return
        c["active"] = False
        c["state"] = state
        c["timer"] = 0.0
        if state == "source_dead":
            c["last_result"] = "source_dead"
        self._refresh_contract_targets()

    # ------------------------------------------------------------ links
    def _ensure_action_edge(self, src, dst, flag):
        """Return a WEAK edge src→dst carrying a functional flag.

        These edges do not count toward refcount and are never GC links;
        CUT only invokes the group transition handled in ActionsMixin.
        """
        if src is None or dst is None or not src.alive or not dst.alive:
            return None
        for e in self.graph.edges:
            if e.alive and e.src is src and e.dst is dst and e.kind == WEAK:
                setattr(e, flag, True)
                e.functional = True
                return e
        e = self.graph.add_edge(src, dst, WEAK, unique=False)
        if e is not None:
            setattr(e, flag, True)
            e.functional = True
        return e

    def _ensure_popup_close_edge(self, popup):
        root = self.root
        if root is None:
            root = next((n for n in self.graph.nodes if n.kind == "ROOT"), None)
        if root is None or root is popup:
            return None
        return self._ensure_action_edge(popup, root, "ad_close")

    def _ensure_contract_links(self, source, cid):
        root = self.root
        if root is None:
            root = next((n for n in self.graph.nodes if n.kind == "ROOT"), None)
        if cid == "popup_ad":
            for loader in [n for n in self.graph.nodes
                           if n.alive and n.kind == "AD_LOADER"]:
                self._ensure_action_edge(source, loader, "ad_feed")
            for popup in [n for n in self.graph.nodes
                          if n.alive and n.kind == "POPUP"]:
                self._ensure_popup_close_edge(popup)
        elif cid == "login_verify":
            logins = [n for n in self.graph.nodes
                      if n.alive and n.kind == "LOGIN"]
            captchas = [n for n in self.graph.nodes
                        if n.alive and n.kind == "CAPTCHA"]
            for login in logins:
                for captcha in captchas:
                    self._ensure_action_edge(login, captcha, "session")
            for captcha in captchas:
                if root is not None and root is not captcha:
                    self._ensure_action_edge(captcha, root, "verify")
        if root is not None and root is not source:
            e = self._ensure_action_edge(source, root, "clause_anchor")
            if self.contract is not None:
                self.contract["anchor"] = e

    # ------------------------------------------------------------ targetability
    def _has_session(self, captcha):
        return any(
            e.alive and getattr(e, "session", False)
            and e.dst is captcha and e.src.alive
            and e.src.kind == "LOGIN"
            for e in self.graph.edges
        )

    def _refresh_contract_targets(self):
        """Keep session lock / AUTH_GATE lock in sync with live state."""
        c = self.contract
        login_active = bool(
            c is not None and c.get("active")
            and c.get("id") == "login_verify"
        )
        for n in self.graph.nodes:
            if not n.alive:
                continue
            if n.kind == "AUTH_GATE":
                n.targetable = (not login_active) or bool(
                    n.data.get("verified", False))
            elif n.kind == "CAPTCHA":
                protected = (not n.data.get("verified", False)
                             and self._has_session(n))
                n.targetable = not protected

    # ------------------------------------------------------------ popup group
    def slot_blocked(self, idx):
        return any(
            n.alive and n.kind == "POPUP" and n.data.get("block_slot") == idx
            for n in self.graph.nodes
        )

    def _assign_popup_slots(self):
        for n in list(self.graph.nodes):
            if not n.alive or n.kind != "POPUP":
                continue
            if n.data.get("block_slot") is not None:
                continue
            n.data["block_slot"] = self._pick_popup_slot()

    def _pick_popup_slot(self):
        """Deterministic blocked hand slot; never blocks the only playable card."""
        blocked = {n.data.get("block_slot") for n in self.graph.nodes
                   if n.alive and n.kind == "POPUP"}
        occupied = [i for i, card in enumerate(self.hand.slots)
                    if card is not None and i not in blocked]
        if len(occupied) >= 2:
            for i in occupied:
                if i != self.selected:
                    return i
            return occupied[0]
        empty = [i for i in range(len(self.hand.slots))
                 if self.hand.slots[i] is None and i not in blocked]
        if empty:
            return empty[0]
        return None

    def _popup_source(self, popup):
        uid = popup.data.get("popup_source_uid")
        n = self.graph.node_by_uid(uid) if uid is not None else None
        if n is not None and n.alive and n.kind == "AD_SERVER":
            return n
        c = self.contract
        if c is not None:
            src = c.get("source")
            if src is not None and src.alive and src.kind == "AD_SERVER":
                return src
        return None

    def _spawn_popup(self, loader):
        if sum(1 for n in self.graph.nodes
               if n.alive and n.kind == "POPUP") >= APP_POPUP_MAX:
            return None
        source = None
        for e in self.graph.incoming(loader, WEAK):
            if e.alive and getattr(e, "ad_feed", False) \
                    and e.src.alive and e.src.kind == "AD_SERVER":
                source = e.src
                break
        if source is None:
            source = next((n for n in self.graph.nodes
                           if n.alive and n.kind == "AD_SERVER"), None)
        if source is None:
            return None
        offset = ws(55) if sum(1 for n in self.graph.nodes
                               if n.alive and n.kind == "POPUP") % 2 == 0 \
            else -ws(55)
        popup = Node("POPUP",
                     clamp(loader.x + offset, PLAY.x + ws(25),
                           PLAY.right - ws(25)),
                     clamp(loader.y + ws(55), PLAY.y + ws(25),
                           PLAY.bottom - ws(25)),
                     "POPUP",
                     hp=APP_POPUP_HP, r=ws(APP_ENEMY_RADIUS["POPUP"]))
        popup.name = "POPUP.%d" % popup.uid
        popup.immortal = True
        popup.collectible = False
        popup.hostile = True
        popup.targetable = True
        popup.born_anim = 0.45
        popup.data["popup_source_uid"] = source.uid
        popup.data["block_slot"] = None
        popup.data["_popup_closed"] = False
        popup.data["barrier_used"] = False
        popup.timers["atk"] = 999.0
        self.graph.add_node(popup)
        self._ensure_popup_close_edge(popup)
        source.data["shield_hp"] = (
            float(source.data.get("shield_hp", 0.0) or 0.0)
            + APP_POPUP_SHIELD
        )
        self._assign_popup_slots()
        if self.slot_blocked(self.selected):
            self.normalize_selection()
            self.aim_selected()
        return popup

    def _on_popup_closed(self, popup):
        if popup.data.get("_popup_closed"):
            return
        popup.data["_popup_closed"] = True
        source = self._popup_source(popup)
        if source is not None:
            source.data["shield_hp"] = max(
                0.0,
                float(source.data.get("shield_hp", 0.0) or 0.0)
                - APP_POPUP_SHIELD,
            )
        c = self.contract
        if c is not None and c.get("active") and c.get("id") == "popup_ad":
            self._fulfill_contract("popup_closed")

    def update_ad_loader(self, n, dt):
        n.timers["popup_spawn"] = max(
            0.0, n.timers.get("popup_spawn", 0.0) - dt)
        if n.timers["popup_spawn"] > 0:
            return
        n.timers["popup_spawn"] = APP_POPUP_INTERVAL
        if not any(e.alive and getattr(e, "ad_feed", False)
                   and e.dst is n and e.src.alive
                   and e.src.kind == "AD_SERVER"
                   for e in self.graph.edges):
            return
        if sum(1 for x in self.graph.nodes
               if x.alive and x.kind == "POPUP") >= APP_POPUP_MAX:
            return
        self._spawn_popup(n)

    # ------------------------------------------------------------ login group
    def _complete_verification(self, captcha, source="verify"):
        if captcha is None or captcha.kind != "CAPTCHA" or not captcha.alive:
            return
        if captcha.data.get("verified"):
            return
        captcha.data["verified"] = True
        captcha.targetable = True
        c = self.contract
        if c is not None and c.get("active") \
                and c.get("id") == "login_verify":
            self._fulfill_contract("verify")
        self._refresh_contract_targets()
        self.toast("人机验证通过", 1.4)
