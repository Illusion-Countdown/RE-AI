# -*- coding: utf-8 -*-
"""Drag-and-drop regression: deck card -> grid, hand card -> edge."""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from memory_run.app import App
from memory_run.cards import Card


def down(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                              {"pos": pos, "button": 1})


def move(pos):
    return pygame.event.Event(pygame.MOUSEMOTION,
                              {"pos": pos, "rel": (0, 0),
                               "buttons": (1, 0, 0)})


def up(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONUP,
                              {"pos": pos, "button": 1})


def main():
    a = App(fullscreen=False, headless=True)
    a.new_run(False)
    a.draw()
    ed = a.editor
    # v0.6 初始牌组是 CUT / CLIP / SWEEP / LINK，不再有 WEAK
    card = next(c for c in ed.run.deck.cards if c.key == "LINK")
    r = next(r for r, c in ed.tray_rects if c is card)
    cell = (3, 4)
    target = (ed.grid_rect.x + int((cell[1] + 0.5) * ed.cell),
              ed.grid_rect.y + int((cell[0] + 0.5) * ed.cell))
    a.handle_event(down(r.center))
    a.handle_event(move(target))
    a.handle_event(up(target))
    assert card.anchor == cell, (card.anchor, cell)

    a.deck_start()
    for _ in range(150):
        a.update(1 / 60)
    a.draw()
    b = a.battle
    b.state = "playing"
    b.intro_t = 0
    cut = next((c for c in b.hand.slots if c and c.key == "CUT"), None)
    if cut is None:
        cut = Card("CUT")
        b.hand.slots[0] = cut
    a.draw()
    rr = next(r for r, w, c in a.renderer.hand_rects if c is cut)
    e = next((e for e in b.graph.edges
              if e.src.kind == "ROOT" and e.dst.name.startswith("SENTINEL")),
             None)
    assert e is not None, "drag_test needs a SENTINEL edge"
    p = e.points(18)[9]
    ps = a.renderer.world_to_screen(p)
    a.handle_event(down(rr.center))
    a.handle_event(move(ps))
    a.handle_event(up(ps))
    assert not e.alive, "CUT drag did not cut the target edge"
    # #72 起 R01 有第二波：清掉第一波后 state 仍是 playing，等 1.5 秒刷下一波。
    assert not any(n.alive and n.hostile for n in b.graph.nodes), "第一波应已清空"
    assert b.extra_waves, "R01 应还有后续波次待刷"

    # CUT++ 改为「使用次数升级」（CUT 2 次 / CUT++ 3 次），不再双剪：
    # 划过多条边时也只结算第一条。
    a.new_run(True)
    a.run.step = 1  # T2 的环
    a.start_battle()
    b = a.battle
    b.state = "playing"
    b.intro_t = 0
    cut_up = Card("CUT", up=True)
    b.hand.slots[0] = cut_up
    b.selected = 0
    b.aim_selected()
    a.draw()
    rr = next(r for r, w, c in a.renderer.hand_rects if c is cut_up)
    edges = [e for e in b.graph.edges if e.alive]
    root_edges = [e for e in edges if e.src.kind == "ROOT"]
    p1 = root_edges[0].points(18)[9]
    p2 = root_edges[1].points(18)[9]
    s1 = a.renderer.world_to_screen(p1)
    s2 = a.renderer.world_to_screen(p2)
    a.handle_event(down(rr.center))
    a.handle_event(move(s1))
    a.handle_event(move(s2))
    a.handle_event(up(s2))
    dead = [e for e in edges if not e.alive]
    assert len(dead) == 1, f"CUT++ 每次只剪 1 条边，实际剪掉 {len(dead)} 条"
    print("SINGLE DRAG + CUT++ OK")
    pygame.quit()


if __name__ == "__main__":
    main()
