# -*- coding: utf-8 -*-
"""应用层 v0.8：服务条款、弹窗广告组、登录验证组与通用换皮怪的 A 回归。"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.const import PLAY
from memory_run.battle.constants import (
    APP_CLAUSE_BREACH_DAMAGE,
    APP_CLAUSE_BREACH_SHIELD,
    APP_LOGIN_CLAUSE_TIME,
    APP_POPUP_CLAUSE_TIME,
    APP_POPUP_SHIELD,
)
from memory_run.run.runstate import RunState
from memory_run.ui.battle_factory import create_battle


def make_battle(enemies, edges, code="application_enemies"):
    nodes = [{"id": "scope", "kind": "ROOT", "p": [0.5, 0.08],
              "name": "SCOPE"}]
    nodes.extend(enemies)
    level = {"code": code, "title": code, "cn": code, "zone": 0,
             "danger": 1, "boss": False, "nodes": nodes, "edges": edges}
    run = RunState(level=level, deck_keys=None)
    battle = create_battle(run)
    battle.state = "playing"
    battle.intro_t = 0.0
    return battle


def find(b, kind):
    return next(n for n in b.graph.nodes if n.alive and n.kind == kind)


def find_edge(b, flag, dst=None):
    return next(e for e in b.graph.edges
                if e.alive and getattr(e, flag, False)
                and (dst is None or e.dst is dst))


def idle():
    return {"mouse": (PLAY.centerx, PLAY.centery), "mvx": 0, "mvy": 0}


def popup_battle():
    return make_battle(
        [
            {"id": "server", "kind": "AD_SERVER", "p": [0.5, 0.25],
             "name": "AD_SERVER.01"},
            {"id": "loader", "kind": "AD_LOADER", "p": [0.5, 0.42],
             "name": "AD_LOADER.01"},
        ],
        [("scope", "server", "STRONG"), ("scope", "loader", "STRONG")],
    )


def login_battle():
    return make_battle(
        [
            {"id": "gate", "kind": "AUTH_GATE", "p": [0.5, 0.2],
             "name": "AUTH_GATE.01"},
            {"id": "login", "kind": "LOGIN", "p": [0.5, 0.4],
             "name": "LOGIN.01"},
            {"id": "captcha", "kind": "CAPTCHA", "p": [0.5, 0.6],
             "name": "CAPTCHA.01"},
        ],
        [("scope", "gate", "STRONG"), ("scope", "login", "STRONG"),
         ("scope", "captcha", "STRONG")],
    )


def test_popup_group_build_and_spawn():
    b = popup_battle()
    server = find(b, "AD_SERVER")
    loader = find(b, "AD_LOADER")
    c = b.contract
    assert c and c["active"] and c["id"] == "popup_ad", c
    assert c["text"] == "6 秒内关闭 1 个弹窗", c["text"]
    assert c["source"] is server and c["source_uid"] == server.uid
    assert find_edge(b, "ad_feed", loader).src is server
    assert find_edge(b, "clause_anchor").src is server
    assert not any(n.kind == "POPUP" for n in b.graph.nodes), \
        "弹窗由 AD_LOADER 首次 update 刷新，不要求关卡预放"

    b.update(1 / 60, idle())
    popup = find(b, "POPUP")
    assert popup.data["block_slot"] is not None
    assert b.slot_blocked(popup.data["block_slot"])
    assert b.selected != popup.data["block_slot"]
    assert server.data["shield_hp"] == APP_POPUP_SHIELD
    assert c["timer"] < APP_POPUP_CLAUSE_TIME
    print("popup build/spawn ok")


def test_popup_blocks_selection_and_closing_fulfills():
    b = popup_battle()
    b.update(1 / 60, idle())
    popup = find(b, "POPUP")
    block = popup.data["block_slot"]
    server = find(b, "AD_SERVER")
    before = b.selected
    b.select_slot(block)
    assert b.selected == before, "被遮挡手牌不能被选中"
    b.cycle_card(1)
    assert not b.slot_blocked(b.selected), "循环选牌不能停在遮挡槽"

    blocked_card = b.hand.slots[block]
    assert blocked_card is not None
    before_used = len(b.used)
    assert b.use_card(blocked_card, ("slot", block)) is False
    assert b.hand.slots[block] is blocked_card
    assert len(b.used) == before_used

    close_edge = find_edge(b, "ad_close")
    assert close_edge.src is popup
    before_shield = server.data["shield_hp"]
    assert b.cut_edge(close_edge)
    assert not popup.alive and not b.slot_blocked(block)
    assert server.data["shield_hp"] == max(0.0, before_shield - APP_POPUP_SHIELD)
    assert b.contract["active"] is False
    assert b.contract["state"] == "fulfilled"
    assert b.contract["last_result"] == "fulfill"
    assert server.data["exposed_t"] == 4.0
    assert b.contract["exposed_t"] == 4.0
    # 关掉遮挡后原槽可以重新被选中。
    b.select_slot(block)
    assert b.selected == block
    # 条款已履约后，条款源死亡不应把状态改回 source_dead。
    b.apply_damage(server, 1000.0, source="test")
    assert b.contract["state"] == "fulfilled"
    print("popup block/close/fulfill ok")


def test_popup_shield_absorbs_damage():
    b = popup_battle()
    b.update(1 / 60, idle())
    server = find(b, "AD_SERVER")
    hp = server.hp
    b.apply_damage(server, 10.0, source="test")
    assert server.hp == hp, "10 点伤害应被 15 点护盾完全吸收"
    assert server.data["shield_hp"] == APP_POPUP_SHIELD - 10.0
    b.apply_damage(server, 10.0, source="test")
    assert hp - server.hp == 5.0
    assert server.data["shield_hp"] == 0.0
    print("popup shield ok")


def test_popup_max_two_and_breach():
    b = popup_battle()
    server = find(b, "AD_SERVER")
    loader = find(b, "AD_LOADER")
    b.update(1 / 60, idle())
    assert sum(1 for n in b.graph.nodes if n.alive and n.kind == "POPUP") == 1
    loader.timers["popup_spawn"] = 0.0
    b.update_ad_loader(loader, 1 / 60)
    loader.timers["popup_spawn"] = 0.0
    b.update_ad_loader(loader, 1 / 60)
    assert sum(1 for n in b.graph.nodes if n.alive and n.kind == "POPUP") == 2
    assert server.data["shield_hp"] == APP_POPUP_SHIELD * 2

    hp = b.hp
    breaches = b.contract["breaches"]
    b.update_contract(APP_POPUP_CLAUSE_TIME + 0.01)
    assert b.contract["breaches"] == breaches + 1
    assert hp - b.hp == APP_CLAUSE_BREACH_DAMAGE
    assert server.data["shield_hp"] == APP_POPUP_SHIELD * 2 + APP_CLAUSE_BREACH_SHIELD
    assert b.contract["timer"] == APP_POPUP_CLAUSE_TIME
    print("popup cap/breach ok")


def test_popup_anchor_break_and_popup_closed_by_damage():
    b = popup_battle()
    b.update(1 / 60, idle())
    popup = find(b, "POPUP")
    server = find(b, "AD_SERVER")
    b.apply_damage(popup, 1000.0, source="test")
    assert not popup.alive
    assert b.contract["state"] == "fulfilled"

    # 另一个房间：直接 CUT 条款锚点，条款终止但条款源仍活着。
    b2 = popup_battle()
    b2.update(1 / 60, idle())
    server2 = find(b2, "AD_SERVER")
    anchor = find_edge(b2, "clause_anchor")
    assert b2.cut_edge(anchor)
    assert b2.contract["active"] is False
    assert b2.contract["state"] == "broken"
    assert server2.alive and server2.stun > 0
    print("popup anchor break/damage close ok")


def test_login_group_protection_verify_and_fulfill():
    b = login_battle()
    gate = find(b, "AUTH_GATE")
    login = find(b, "LOGIN")
    captcha = find(b, "CAPTCHA")
    c = b.contract
    assert c and c["active"] and c["id"] == "login_verify", c
    assert c["text"] == "8 秒内完成人机验证", c["text"]
    assert not gate.targetable, "未验证前 AUTH_GATE 不可选"
    assert not captcha.targetable, "有会话保护时 CAPTCHA 不可选"
    session = find_edge(b, "session", captcha)
    verify = find_edge(b, "verify")
    assert verify.src is captcha
    anchor = find_edge(b, "clause_anchor")
    assert session.src is login and anchor.src is gate

    assert b.cut_edge(session)
    assert captcha.targetable
    assert not gate.targetable
    assert c["active"] and c["state"] == "active"

    assert b.cut_edge(verify)
    assert captcha.data["verified"] is True
    assert gate.targetable
    assert c["active"] is False and c["state"] == "fulfilled"
    assert gate.data["exposed_t"] == 4.0
    assert c["exposed_t"] == 4.0
    print("login protection/verify/fulfill ok")


def test_login_breach_and_anchor():
    b = login_battle()
    gate = find(b, "AUTH_GATE")
    hp = b.hp
    b.update_contract(APP_LOGIN_CLAUSE_TIME + 0.01)
    assert b.contract["breaches"] == 1
    assert hp - b.hp == APP_CLAUSE_BREACH_DAMAGE
    assert gate.data["shield_hp"] == APP_CLAUSE_BREACH_SHIELD
    assert not gate.targetable

    b2 = login_battle()
    gate2 = find(b2, "AUTH_GATE")
    b2.cut_edge(find_edge(b2, "clause_anchor"))
    assert b2.contract["state"] == "broken"
    assert gate2.targetable, "破解条款后账号网关应转为可选"
    assert not find(b2, "CAPTCHA").targetable, "会话保护仍独立存在"
    print("login breach/anchor ok")


def test_login_captcha_death_and_logout():
    b = login_battle()
    gate = find(b, "AUTH_GATE")
    login = find(b, "LOGIN")
    captcha = find(b, "CAPTCHA")
    b.apply_damage(login, 1000.0, source="test")
    b.update_contract(0.0)
    assert not login.alive
    assert captcha.targetable, "杀掉 LOGIN 后会话保护应解除"
    assert not gate.targetable
    b.apply_damage(captcha, 1000.0, source="test")
    assert not captcha.alive
    assert gate.targetable
    assert b.contract["state"] == "fulfilled"
    print("login death path ok")


def test_generic_reskins_have_no_contract():
    b = make_battle(
        [
            {"id": "request", "kind": "REQUEST", "p": [0.2, 0.6],
             "name": "REQUEST.01"},
            {"id": "endpoint", "kind": "ENDPOINT", "p": [0.5, 0.3],
             "name": "ENDPOINT.01"},
            {"id": "worker", "kind": "WORKER", "p": [0.8, 0.6],
             "name": "WORKER.01"},
        ],
        [("scope", "request", "STRONG"), ("scope", "endpoint", "STRONG"),
         ("scope", "worker", "STRONG")],
    )
    assert b.contract is None
    request = find(b, "REQUEST")
    assert "dash_windup_time" in request.data
    assert "dash_cd" in request.data
    for _ in range(120):
        b.update(1 / 60, idle())
        if b.finished:
            break
    assert b.contract is None
    assert all(n.alive for n in b.graph.nodes if n.kind in ("REQUEST", "ENDPOINT", "WORKER")) or b.finished
    print("generic reskins ok")


def test_no_source_has_no_contract():
    b = make_battle(
        [{"id": "runner", "kind": "RUNNER", "p": [0.5, 0.6],
          "name": "RUNNER.01"}],
        [("scope", "runner", "STRONG")],
    )
    assert b.contract is None
    b.update(1 / 60, idle())
    assert b.contract is None
    print("no source/no contract ok")


def main():
    pygame.init()
    pygame.display.set_mode((64, 64))
    test_popup_group_build_and_spawn()
    test_popup_blocks_selection_and_closing_fulfills()
    test_popup_shield_absorbs_damage()
    test_popup_max_two_and_breach()
    test_popup_anchor_break_and_popup_closed_by_damage()
    test_login_group_protection_verify_and_fulfill()
    test_login_breach_and_anchor()
    test_login_captcha_death_and_logout()
    test_generic_reskins_have_no_contract()
    test_no_source_has_no_contract()
    print("APPLICATION ENEMIES OK")


if __name__ == "__main__":
    main()
