# -*- coding: utf-8 -*-
"""标题 → 选关 → 选卡 → 战斗的新流程烟测。"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from memory_run.ui.app import App


def main():
    app = App(fullscreen=False, headless=True)
    assert app.levels, "no custom levels"

    app.state = "level"
    app.draw()
    assert "start" in app.ui and "back" in app.ui

    app.state = "cards"
    app.draw()
    assert "plus_CUT" in app.ui and "minus_LOSSY" in app.ui

    app.state = "level"
    app.open_editor()
    assert app.state == "editor" and app.editor_scene is not None
    before = len(app.editor_scene.level["nodes"])
    app.editor_scene._place((0.35, 0.45))
    assert len(app.editor_scene.level["nodes"]) == before + 1
    app.editor_scene._add_wave()
    assert app.editor_scene.wave_index == 1
    app.editor_scene._place((0.45, 0.45))
    assert len(app.editor_scene.level["extra_waves"][0]["nodes"]) == 1
    app.editor_scene.draw(app.screen)

    app.card_counts["CUT"] = 2
    app.card_counts["LOSSY"] = 1
    app.new_run(app.levels[0],
                [k for k, n in app.card_counts.items() for _ in range(n)])
    assert app.state == "battle"
    assert app.battle is not None
    assert [c.key for c in app.run.deck.cards] == ["CUT", "CUT", "LOSSY"]

    # 允许一张都不选：空牌组也要能进入战斗。
    app.new_run(app.levels[0], [])
    assert app.state == "battle"
    assert app.run.deck.cards == []

    print("FLOW OK")


if __name__ == "__main__":
    main()
