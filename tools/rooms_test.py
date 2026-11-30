# -*- coding: utf-8 -*-
"""Clear every fixed room and both boss variants, checking result plumbing."""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.runstate import RunState
from memory_run.ui.battle_factory import create_battle
from memory_run.content import RUN_ROOMS, TUTORIAL_COUNT


def clear_room(step):
    r = RunState(seed=3, girl_id="deepseek")
    r.step = step
    r.begin_room()
    b = create_battle(r)
    b.state = "playing"
    b.intro_t = 0
    room = r.room
    inp = {"mouse": (800, 400), "mvx": 0, "mvy": 0}
    # #72 起 R01/R02/R03/B1 有第二波：逐帧清掉当前波，直到 finished。
    # 先清小怪再打 Boss（B1 一阶段 GC_CORE 有塔时无敌；GC_CORE 半血会再生成 3 座塔）。
    for _ in range(3600):
        for n in list(b.graph.nodes):
            if n.alive and n.hostile and n.kind not in ("GC_CORE", "AUDITOR", "KERNEL"):
                b.apply_damage(n, 99999, source="test")
        for n in list(b.graph.nodes):
            if n.alive and n.hostile:
                b.apply_damage(n, 99999, source="test")
        if b.state == "playing":
            b.check_clear()
        b.update(1 / 60, inp)
        if b.finished:
            break
    assert b.finished, (room["code"], b.state, b.wave_index,
                        [n.name for n in b.graph.nodes if n.alive])
    assert b.result and b.result.get("cleared"), (room["code"], b.result)
    print(room["code"], "ok", b.result["score"])


def main():
    pygame.init()
    pygame.display.set_mode((1600, 900))
    for i in range(TUTORIAL_COUNT, TUTORIAL_COUNT + len(RUN_ROOMS)):
        clear_room(i)
    print("ALL ROOMS OK")


if __name__ == "__main__":
    main()
