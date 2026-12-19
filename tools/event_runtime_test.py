# -*- coding: utf-8 -*-
"""事件 / 奖励运行时回归：效果边界、原子回滚、内容池、会话、headless UI 流程。"""
import copy
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from memory_run.run import event_effects as ee  # noqa: E402
from memory_run.run.runstate import RunState, CARD_DEFS  # noqa: E402
from memory_run.run.mapstate import MapState  # noqa: E402
from memory_run.run.runtime_flow import RuntimeSession  # noqa: E402
from memory_run.run import mapsave  # noqa: E402
from memory_run.content import content_pools as cp  # noqa: E402
from memory_run.content import mapgen  # noqa: E402

RUN_CARDS = set(CARD_DEFS)


def state(run):
    """用于比较“完全没有变化”的可序列化快照。"""
    return {
        "hp": float(run.hp), "max_hp": float(run.max_hp), "speed": float(run.speed),
        "shards": int(run.shards),
        "cards": [(c.key, getattr(c, "up", False), getattr(c, "anchor", None))
                  for c in run.deck.cards],
        "vault": [c.key for c in run.deck.vault],
        "dead": sorted(run.deck.grid.dead),
        "stats": copy.deepcopy(run.stats),
        "rng": run.rng.getstate(),
    }


def keys(run):
    return [c.key for c in run.deck.cards]


def test_effect_boundaries():
    run = RunState(seed=11, deck_keys=["CUT"])
    run.hp, run.max_hp = 2, 106
    log, errors = ee.apply_effects(run, [{"type": "hp", "delta": -999}])
    assert not errors and run.hp == 1.0, "扣血最低必须剩 1"
    log, errors = ee.apply_effects(run, [{"type": "hp", "delta": 999}])
    assert not errors and run.hp == float(run.max_hp), "回血不能超过上限"

    run = RunState(seed=12, deck_keys=["CUT"])
    run.hp, run.max_hp = 10, 10
    log, errors = ee.apply_effects(run, [{"type": "max_hp", "delta": -99}])
    assert not errors and run.max_hp == 1.0 and run.hp == 1.0, "生命上限最低为 1 并夹紧当前生命"

    run = RunState(seed=13, deck_keys=["CUT"])
    run.max_hp, run.hp = 10, 5
    log, errors = ee.apply_effects(run, [{"type": "max_hp", "delta": 5}])
    assert not errors and run.max_hp == 15.0 and run.hp == 10.0, \
        "上限 +N 先补当前生命并按旧上限截断"

    run = RunState(seed=14, deck_keys=["CUT"])
    run.speed = 42
    log, errors = ee.apply_effects(run, [{"type": "speed", "delta": -999}])
    assert not errors and run.speed == 40.0, "移速最低 40"

    run = RunState(seed=15, deck_keys=["CUT"])
    run.shards = 4
    assert ee.apply_effects(run, [{"type": "shards", "delta": -3}])[1] == []
    assert run.shards == 1
    before = state(run)
    log, errors = ee.apply_effects(run, [{"type": "shards", "delta": -2}])
    assert errors and log == [] and state(run) == before, "碎片不足必须失败且零变化"
    assert ee.apply_effects(run, [{"type": "shards", "delta": 3}])[1] == [] and run.shards == 4

    # 指定交牌：必须真有 ECC；只交一张；没 ECC 禁用且零变化。
    run = RunState(seed=16, deck_keys=["CUT"])
    before = state(run)
    opt = cp.get_event("EV_ECC_SWAP")["options"][0]
    res = ee.apply_option(run, opt)
    assert not res["ok"] and "ECC" in res["errors"][0] and state(run) == before

    run = RunState(seed=17, deck_keys=["CUT", "ECC", "ECC"])
    res = ee.apply_option(run, opt)
    assert res["ok"] and keys(run).count("ECC") == 1 and keys(run).count("LOSSY") == 1

    # 随机收回一张牌；空牌组时不报错也不变化。
    run = RunState(seed=18, deck_keys=["CUT", "SWEEP", "ECC"])
    res = ee.apply_option(run, {"cost": [{"type": "lose_card", "count": 1}], "gain": []})
    assert res["ok"] and len(keys(run)) == 2 and set(keys(run)) < {"CUT", "SWEEP", "ECC"}
    empty = RunState(seed=19, deck_keys=[])
    res = ee.apply_option(empty, {"cost": [{"type": "lose_card"}], "gain": []})
    assert res["ok"] and keys(empty) == [] and res["log"] == ["没有可收回的牌"]

    # 随机给牌 / 修坏死格 / 增加坏死格 / 给指定牌
    run = RunState(seed=20, deck_keys=[])
    log, errors = ee.apply_effects(run, [{"type": "card_random", "count": 1}])
    assert not errors and len(keys(run)) == 1 and keys(run)[0] in RUN_CARDS
    run = RunState(seed=21, deck_keys=["CUT"])
    run.add_dead_cells(2)
    assert len(run.deck.grid.dead) == 2
    log, errors = ee.apply_effects(run, [{"type": "repair_dead", "count": 1}])
    assert not errors and len(run.deck.grid.dead) == 1
    log, errors = ee.apply_effects(run, [{"type": "necro", "count": 1}])
    assert not errors and len(run.deck.grid.dead) == 2
    log, errors = ee.apply_effects(run, [{"type": "card", "key": "SHIELD"}])
    assert not errors and keys(run).count("SHIELD") == 1
    assert "upgrade_card" not in ee.KNOWN_TYPES


def test_atomic_rollback():
    # 代价已经扣了血，收益给了一张不存在的牌：整次失败必须把血和牌组全部还原。
    run = RunState(seed=31, deck_keys=["ECC", "CUT"])
    run.hp, run.shards = 60, 2
    before = state(run)
    bad = {"cost": [{"type": "hp", "delta": -5}, {"type": "shards", "delta": -1}],
           "gain": [{"type": "card", "key": "NO_SUCH_CARD"}]}
    res = ee.apply_option(run, bad)
    assert not res["ok"] and res["log"] == [] and state(run) == before, \
        "收益失败必须回滚已执行的代价"

    # 先交出 ECC，再给不存在的牌：牺牲的牌也得回来。
    bad2 = {"cost": [{"type": "remove_card", "key": "ECC", "count": 1}],
            "gain": [{"type": "card", "key": "NO_SUCH_CARD"}]}
    res = ee.apply_option(run, bad2)
    assert not res["ok"] and state(run) == before

    # 数据非法（未知类型）在事务前就被拦下。
    bad3 = {"cost": [{"type": "hp", "delta": -1}], "gain": [{"type": "upgrade_card"}]}
    before = state(run)
    res = ee.apply_option(run, bad3)
    assert not res["ok"] and state(run) == before
    print("原子回滚 OK：碎片不足/缺少指定牌/收益异常均零残留变化")


def test_all_options_and_rewards():
    seen = 0
    for event in cp.load_events():
        for i, opt in enumerate(event.get("options", [])):
            run = RunState(seed=100 + seen, deck_keys=["CUT", "SWEEP", "ECC"])
            run.hp, run.shards = 60, 8
            res = ee.apply_option(run, opt)
            assert res["ok"], "%s/%s 真实结算失败: %r" % (event["id"], opt["label"], res)
            assert 1 <= run.hp <= run.max_hp and run.shards >= 0 and run.speed >= 40
            assert run.max_hp >= 1
            seen += 1
    assert seen == 34, "应覆盖 34 个事件选项"

    for reward in cp.load_rewards():
        for i in range(len(reward["options"])):
            picks = [i] if reward["pick"] == 1 else [i, (i + 1) % len(reward["options"])]
            run = RunState(seed=500 + i, deck_keys=["CUT", "SWEEP", "ECC"])
            run.hp = 50
            run.add_dead_cells(2)
            res = ee.apply_reward(run, reward, picks)
            assert res["ok"], "%s/%r 领取失败: %r" % (reward["id"], picks, res)
            assert run.shards == 0 and 1 <= run.hp <= run.max_hp

    backup = cp.get_reward("reward_backup")
    run = RunState(seed=77)
    before = state(run)
    for bad in ([0], [0, 0], [0, 1, 2], [99], ["no_such"]):
        res = ee.apply_reward(run, backup, bad)
        assert not res["ok"] and state(run) == before, "非法 pick 不应修改状态: %r" % (bad,)
    fake = copy.deepcopy(cp.get_reward("reward_link"))
    fake["options"][0]["cost"] = [{"type": "hp", "delta": -1}]
    res = ee.apply_reward(run, fake, [0])
    assert not res["ok"] and state(run) == before, "奖励选项不允许带代价"
    print("全量结算 OK：34 个事件选项、4 个奖励全部选项在真实 RunState 上通过")


def test_content_pool():
    assert cp.content_ready()
    assert len(cp.event_ids()) == 16 and len(cp.pool_event_ids()) == 15
    assert "EV_LYRICS" not in cp.pool_event_ids()
    assert cp.get_exit_event()["id"] == "EV_LYRICS"
    ev = next(e for e in cp.load_events() if e["id"] == "EV_SHORTCUT")
    node = {"type": "event", "event": "EV_SHORTCUT"}
    assert cp.resolve_node(node) == ev
    a = cp.resolve_node({"type": "event", "event": "runtime_event_pool"}, seed=3)
    b = cp.resolve_node({"type": "event", "event": "runtime_event_pool"}, seed=3)
    assert a == b and a.get("in_pool", True) and a["structure"] == "choice"
    assert cp.resolve_node({"type": "reward", "reward": "runtime_reward"}) is None
    assert cp.resolve_node({"type": "reward", "reward": "reward_link"})["id"] == "reward_link"
    print("内容池 OK：16 事件 / 15 随机池 / 出口《歌词》固定解析")


def test_sessions():
    run = RunState(seed=42, deck_keys=["CUT", "SWEEP", "ECC"])
    run.hp, run.shards = 60, 0
    eve = copy.deepcopy(cp.get_event("EV_CAPTCHA"))
    s = RuntimeSession("c1", "event", eve)
    assert s.phase == "choose"
    assert not s.choose(run, 99) and s.phase == "choose"
    before = state(run)
    assert s.choose(run, 0) and s.phase == "preview" and state(run) == before, \
        "选择选项进入确认前预览时不能先改状态"
    assert s.cancel_preview() and s.phase == "choose" and state(run) == before
    assert s.choose(run, 0) and s.confirm_event(run) and s.phase == "feedback"
    assert state(run) != before and run.hp == 66.0 and run.speed == 264.0
    assert not s.confirm_event(run), "确认后不能再次结算同一个选项"
    assert s.can_finish and not s.advance_linear()

    # 付不起的选项：选不中、零变化；碎片不足同理。
    poor = RunState(seed=43, deck_keys=["CUT"])
    before = state(poor)
    swap = RuntimeSession("c1", "event", cp.get_event("EV_ECC_SWAP"))
    assert not swap.choose(poor, 0) and "ECC" in swap.error and state(poor) == before
    no_shards = RuntimeSession("c4", "event", cp.get_event("EV_FAST_INSTALL"))
    assert no_shards.choose(poor, 2) is False and "碎片" in no_shards.error and state(poor) == before

    lyric = RuntimeSession("g00", "event", cp.get_exit_event(), complete_node=False, exit_event=True)
    assert lyric.phase == "intro" and not lyric.can_finish
    assert lyric.advance_linear() and lyric.phase == "after" and lyric.can_finish

    run = RunState(seed=44, deck_keys=["CUT", "SWEEP", "ECC"])
    run.hp, run.shards = 60, 0
    reward = RuntimeSession("a1", "reward", cp.get_reward("reward_backup"))
    assert reward.phase == "choose" and reward.pick == 2 and not reward.reward_ready
    before = state(run)
    assert reward.toggle_reward(0) and reward.toggle_reward(1) and reward.reward_ready
    assert not reward.toggle_reward(2) and "最多选择 2 项" in reward.error, "四选二不能选第三项"
    assert reward.confirm_reward(run) and reward.phase == "feedback"
    assert state(run) != before, "选够 2 项确认后应真实发奖"
    after_reward = state(run)
    assert not reward.confirm_reward(run) and state(run) == after_reward, "已领取不能再次确认"

    run = RunState(seed=45, deck_keys=["CUT"])
    run.hp = run.max_hp
    r1 = RuntimeSession("a1", "reward", cp.get_reward("reward_link"))
    assert not r1.confirm_reward(run), "未选够不能领取"
    before = state(run)
    assert r1.toggle_reward(1) and r1.reward_ready
    assert r1.confirm_reward(run) and r1.phase == "feedback" and r1.can_finish
    assert run.max_hp == before["max_hp"] + 10 and run.hp == before["hp"]
    after_once = state(run)
    assert not r1.confirm_reward(run) and state(run) == after_once, "奖励不能重复领取"
    assert not r1.toggle_reward(0), "已领取后不能再改选项"
    print("会话 OK：预览不扣资源、确认只结算一次、四选二上限与奖励领取均正确")


def test_app_flows():
    from memory_run.ui.app import App
    old_save = mapsave.SAVE_PATH
    with tempfile.TemporaryDirectory() as folder:
        mapsave.SAVE_PATH = Path(folder) / "run.json"
        try:
            base = mapgen.generate(0)
            probe = MapState(copy.deepcopy(base))
            cid = probe.reachable()[0]

            def map_with(kind, **payload):
                data = copy.deepcopy(base)
                node = next(c for c in data["commits"] if c["id"] == cid)
                for key in ("event", "reward", "level", "pool", "status"):
                    node.pop(key, None)
                node["type"] = kind
                node.update(payload)
                return data

            # ---- 事件 UI：选选项 → 预览不改状态 → 返回重选 → 确认 → 反馈 → 完成 ----
            app = App(fullscreen=False, headless=True)
            app.run = RunState(level=app.levels[0], seed=5, deck_keys=["CUT", "SWEEP", "ECC"])
            app.run.hp, app.run.shards = 50, 2
            assert app.start_map(map_with("event", event="EV_CAPTCHA"))
            assert app.map_enter_node(cid) and app.state == "runtime_room"
            s = app.runtime_session
            assert s.kind == "event" and s.phase == "choose"
            app.draw()
            assert len(app.ui["options"]) == 2 and app.ui.get("confirm") is None
            before = state(app.run)
            app.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE}))
            assert app.state == "runtime_room" and s.phase == "choose" and state(app.run) == before, \
                "事件未结算前 Esc 不能跳回地图跳过节点"
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                               {"pos": app.ui["options"][0].center, "button": 1}))
            assert s.phase == "preview" and state(app.run) == before
            app.draw()
            assert app.ui["confirm"] is not None and app.ui["back"] is not None
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                               {"pos": app.ui["back"].center, "button": 1}))
            assert s.phase == "choose" and state(app.run) == before
            app.draw()
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                               {"pos": app.ui["options"][0].center, "button": 1}))
            app.draw()
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                               {"pos": app.ui["confirm"].center, "button": 1}))
            assert s.phase == "feedback" and app.run.hp == 56.0 and app.run.speed == 264.0
            assert "验证通过" in s.options[0]["feedback"]
            after_confirm = state(app.run)
            app.draw()
            assert not app.ui.get("options") and app.ui.get("continue") is not None, \
                "确认后只显示所选分支反馈与继续按钮"
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                               {"pos": app.ui["continue"].center, "button": 1}))
            assert app.state == "map" and app.runtime_session is None
            assert cid in app.map_state.cleared and state(app.run) == after_confirm
            assert not app.map_enter_node(cid) and state(app.run) == after_confirm, \
                "已通关节点不能再次进入重复领奖"

            # ---- 选项付不起：点击后不进入预览、零变化 ----
            app2 = App(fullscreen=False, headless=True)
            app2.run = RunState(level=app2.levels[0], seed=6, deck_keys=["CUT"])
            app2.run.hp, app2.run.shards = 60, 0
            assert app2.start_map(map_with("event", event="EV_ECC_SWAP"))
            assert app2.map_enter_node(cid) and app2.state == "runtime_room"
            app2.draw()
            before = state(app2.run)
            app2.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                                {"pos": app2.ui["options"][0].center, "button": 1}))
            s2 = app2.runtime_session
            assert s2.phase == "choose" and s2.error and state(app2.run) == before

            # ---- 奖励 UI：点击选项只改选择，确认才入账，继续后节点完成 ----
            app3 = App(fullscreen=False, headless=True)
            app3.run = RunState(level=app3.levels[0], seed=7, deck_keys=["CUT"])
            assert app3.start_map(map_with("reward", reward="reward_link"))
            assert app3.map_enter_node(cid) and app3.state == "runtime_room"
            r = app3.runtime_session
            assert r.kind == "reward" and r.phase == "choose" and len(r.options) == 3
            app3.draw()
            before = state(app3.run)
            app3.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                                {"pos": app3.ui["options"][1].center, "button": 1}))
            assert r.selected == [1] and state(app3.run) == before and r.reward_ready
            app3.draw()
            app3.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                                {"pos": app3.ui["confirm"].center, "button": 1}))
            assert r.phase == "feedback" and app3.run.max_hp == before["max_hp"] + 10
            assert app3.run.hp == before["hp"]
            after_reward = state(app3.run)
            app3.draw()
            app3.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                                {"pos": app3.ui["continue"].center, "button": 1}))
            assert app3.state == "map" and cid in app3.map_state.cleared and state(app3.run) == after_reward

            # ---- 出口《歌词》：无分支，继续后进入守卫战且守卫节点尚未通关 ----
            app4 = App(fullscreen=False, headless=True)
            app4.run = RunState(level=app4.levels[0], seed=8, deck_keys=["CUT", "SWEEP", "ECC"])
            assert app4.start_map(mapgen.generate(0))
            assert app4.map_state.commit("g00").get("event") == "EV_LYRICS"
            app4.map_state.head = "g00"
            assert app4.map_enter_node("g00") and app4.state == "runtime_room"
            lyr = app4.runtime_session
            assert lyr.kind == "event" and lyr.content["structure"] == "linear" and lyr.phase == "intro"
            before = state(app4.run)
            app4.draw()
            assert app4.ui.get("continue") is not None and not app4.ui.get("options")
            app4.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                                {"pos": app4.ui["continue"].center, "button": 1}))
            assert lyr.phase == "after" and state(app4.run) == before
            app4.draw()
            app4.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                                {"pos": app4.ui["continue"].center, "button": 1}))
            assert app4.state == "battle" and app4.runtime_session is None
            assert app4.battle is not None and "g00" not in app4.map_state.cleared
            assert (app4.run.hp, app4.run.max_hp, app4.run.speed, app4.run.shards,
                    keys(app4.run)) == (before["hp"], before["max_hp"], before["speed"],
                                        before["shards"], [c[0] for c in before["cards"]]), \
                "《歌词》不应有数值或牌组变化"
        finally:
            mapsave.SAVE_PATH = old_save
        pygame.quit()
    print("UI 流程 OK：事件预览/确认/反馈/完成、不可支付禁用、奖励领取、出口《歌词》无分支")


def main():
    test_effect_boundaries()
    test_atomic_rollback()
    test_all_options_and_rewards()
    test_content_pool()
    test_sessions()
    test_app_flows()
    print("\nEVENT RUNTIME OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
