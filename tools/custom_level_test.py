# -*- coding: utf-8 -*-
"""自定义关卡：多关卡保存、多波次配置与商店型关卡回归。"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.content.level_schema import (
    load_level_file, load_levels, new_level, normalize_level, save_level,
    validate_level,
)
from memory_run.ui.app import App


def _level(code, **extra):
    level = new_level(code, code.upper(), "测试 " + code)
    level.update(extra)
    return level


def _wave_level():
    level = _level("custom_wave")
    level["nodes"].append({
        "id": "m1", "kind": "MINION", "p": [0.3, 0.4],
        "name": "M1", "hp": 24,
    })
    level["edges"].append(["scope", "m1", "STRONG"])
    level["extra_waves"] = [{
        "name": "WAVE 2",
        "wait": 2.0,
        "spawn": "sequence",
        "entrances": [[0.08, 0.5], [0.92, 0.5]],
        "nodes": [{
            "id": "m2", "kind": "MINION", "p": [0.5, 0.2],
            "name": "M2", "hp": 24,
        }],
        "edges": [],
    }]
    return level


def main():
    # 1. 多关卡：分别保存、都能重新加载、互不覆盖
    with tempfile.TemporaryDirectory() as folder:
        a = _level("custom_91")
        b = _level("custom_92")
        pa = save_level(a, Path(folder) / "a.json")
        pb = save_level(b, Path(folder) / "b.json")
        assert pa != pb
        levels = load_levels(Path(folder))
        assert [lv["code"] for lv in levels] == ["custom_91", "custom_92"]
        assert load_level_file(pa)["code"] == "custom_91"
        assert len(load_level_file(pa)["nodes"]) == 1

    # 2. 多波次：配置往返（name/wait/spawn/entrances 原样保留）
    wave = _wave_level()
    assert not validate_level(wave), validate_level(wave)
    with tempfile.TemporaryDirectory() as folder:
        path = save_level(wave, Path(folder) / "wave.json")
        loaded = load_level_file(path)
    item = loaded["extra_waves"][0]
    assert item["name"] == "WAVE 2"
    assert abs(float(item["wait"]) - 2.0) < 1e-9
    assert item["spawn"] == "sequence"
    assert item["entrances"] == [[0.08, 0.5], [0.92, 0.5]]
    assert loaded["nodes"][1]["id"] == "m1"

    # 旧关卡没有 extra_waves 时不受影响
    old = _level("custom_old")
    assert old["extra_waves"] == []

    # 3. 商店型关卡：type / shards 可保存与加载
    shop = {
        "code": "shop_test",
        "title": "SHOP TEST",
        "cn": "测试商店",
        "zone": 1,
        "type": "shop",
        "shards": 30,
        "nodes": [{"id": "scope", "kind": "ROOT", "p": [0.5, 0.08],
                   "name": "SCOPE"}],
        "edges": [],
    }
    assert not validate_level(shop), validate_level(shop)
    norm = normalize_level(shop)
    assert norm["type"] == "shop" and norm["shards"] == 30
    with tempfile.TemporaryDirectory() as folder:
        path = save_level(shop, Path(folder) / "shop.json")
        loaded_shop = load_level_file(path)
    assert loaded_shop["type"] == "shop"
    assert int(loaded_shop["shards"]) == 30

    # 4. App：选关点“开始”直接进商店，购买后 Esc 返回选关
    app = App(fullscreen=False, headless=True)
    app.levels = [shop]
    app.level_index = 0
    app.state = "level"
    app.ui = {"start": pygame.Rect(0, 0, 10, 10)}
    app.ev_level(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                    {"pos": (5, 5), "button": 1}))
    assert app.state == "shop", app.state
    assert app.shop_from == "level"
    assert app.run.shards == 30
    assert app.shop_items
    item = min(app.shop_items, key=lambda it: it["price"])
    before = app.run.shards
    assert before >= item["price"]
    ok, msg = app.run.buy_shop_item(item)
    assert ok, msg
    assert app.run.shards == before - item["price"]
    app.ev_shop(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE}))
    assert app.state == "level"
    pygame.quit()

    # 5. new_run(shop) 也走商店；战斗关卡仍正常进战斗
    app2 = App(fullscreen=False, headless=True)
    app2.levels = [shop]
    assert app2.new_run(shop)
    assert app2.state == "shop"
    battle_level = load_levels()[0]
    app2.levels = [battle_level]
    app2.new_run(battle_level, ["CUT"])
    assert app2.state == "battle"
    pygame.quit()

    print("CUSTOM LEVEL OK")


if __name__ == "__main__":
    main()
