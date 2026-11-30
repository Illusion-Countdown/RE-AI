# -*- coding: utf-8 -*-
# ---------------------------------------------------------------- 房间节点
def N(id, kind, p, name=None, hp=None, **kw):
    d = {"id": id, "kind": kind, "p": p, "name": name, "hp": hp}
    d.update(kw)
    return d


def E(a, b, kind="STRONG"):
    return (a, b, kind)


def _room(code, title, cn, zone, nodes, edges, danger=1, **kw):
    d = {"code": code, "title": title, "cn": cn, "zone": zone,
         "danger": danger, "nodes": nodes, "edges": edges}
    d.update(kw)
    return d


ROOMS = [
    # ------------------------------------------------------------ 教程
    _room("T1", "FIRST CUT", "第一次剪断", 0, [
        N("scope", "ROOT", (0.50, 0.10), "SCOPE"),
        N("s", "SENTINEL", (0.50, 0.42), "SENTINEL.01", 54),
        N("m1", "MINION", (0.30, 0.70), "MINION.02", 20),
        N("m2", "MINION", (0.70, 0.70), "MINION.03", 20),
    ], [E("scope", "s"), E("s", "m1"), E("s", "m2")],
        tutorial=True, tut="cut",
        intro="我是 DeepSeek。你看到的不是血条，是一张引用图。",
        hint="按 1 选「单剪」，从 SCOPE 划向 SENTINEL 的线。引用归零，它会连同子节点一起被 GC 擦除。",
        tips=["CUT 划边", "GC 级联"]),

    _room("T2", "BREAK THE CYCLE", "破环", 0, [
        N("scope", "ROOT", (0.50, 0.10), "SCOPE"),
        N("a", "CYCLER", (0.34, 0.48), "CYCLER.A", 48, partner="b"),
        N("b", "CYCLER", (0.66, 0.48), "CYCLER.B", 48, partner="a"),
    ], [E("scope", "a"), E("scope", "b"), E("a", "b"), E("b", "a")],
        tutorial=True, tut="weak",
        intro="强引用环里，两个对象的 refcount 永远不会归零。",
        hint="按 1 选「弱观测」，从 A 拖到 B。然后先剪 B 的根引用（B 会归零并带走 B→A），再剪 A 的根引用。",
        tips=["WEAK 破环", "refcount"]),

    _room("T3", "OWNERSHIP", "所有权", 0, [
        N("scope", "ROOT", (0.50, 0.10), "SCOPE"),
        N("brute", "MINION", (0.50, 0.40), "BRUTE.04", 150),
        N("m1", "MINION", (0.30, 0.72), "MINION.05", 24),
        N("m2", "MINION", (0.70, 0.72), "MINION.06", 24),
    ], [E("scope", "brute"), E("brute", "m1"), E("brute", "m2")],
        tutorial=True, tut="link",
        intro="你可以把敌人链接到自己身上：它停火，并替你分摊 15% 伤害；每多一条 +15%，上限 45%。",
        hint="按 1 选「硬链」，从自己拖到 BRUTE；再剪 SCOPE→BRUTE 的根引用，BRUTE 会直接归零并 GC。玩家自己的边不计 refcount。",
        tips=["LINK 争夺", "承伤"]),

    _room("T4", "DESTRUCTOR", "析构器", 0, [
        N("scope", "ROOT", (0.50, 0.10), "SCOPE"),
        N("elite", "SENTINEL", (0.50, 0.40), "DESTRUCTOR.07", 120,
          destructor=True),
        N("m1", "MINION", (0.30, 0.72), "MINION.08", 26),
        N("m2", "MINION", (0.70, 0.72), "MINION.09", 26),
    ], [E("scope", "elite"), E("elite", "m1"), E("elite", "m2")],
        tutorial=True, tut="cast",
        intro="红色虚线环代表析构器：死亡时会爆炸。",
        hint="按 1 选「截断」，点掉析构器，再剪。没有 CAST 牌时，用 WRITE 远程磨血。",
        tips=["CAST 剥析构", "先剥再剪"]),

    # ------------------------------------------------------------ 第一区
    _room("R01", "HELLO, WORLD", "你好，世界", 1, [
        N("scope", "ROOT", (0.50, 0.08), "SCOPE"),
        N("hub", "SENTINEL", (0.50, 0.33), "SENTINEL.10", 70, owned=1),
        N("m1", "MINION", (0.28, 0.58), "MINION.11", 24),
        N("m2", "MINION", (0.50, 0.68), "MINION.12", 24),
        N("m3", "MINION", (0.72, 0.58), "MINION.13", 24),
    ], [E("scope", "hub"), E("hub", "m1"), E("hub", "m2"),
        E("hub", "m3")],
        danger=1, hint="找枢纽：三个子节点都挂在它身上。",
        extra_waves=[_room("R01-W2", "HELLO AGAIN", "再次握手", 1, [
            N("scope", "ROOT", (0.50, 0.06), "SCOPE"),
            N("s1", "SENTINEL", (0.32, 0.30), "SENTINEL.14", 48),
            N("s2", "SENTINEL", (0.68, 0.30), "SENTINEL.15", 48),
            N("w", "WARD", (0.50, 0.50), "WARD.16", 100),
            N("m1", "MINION", (0.22, 0.74), "MINION.17", 24),
            N("m2", "MINION", (0.50, 0.80), "MINION.18", 24),
            N("m3", "MINION", (0.78, 0.74), "MINION.19", 24),
        ], [E("scope", "s1"), E("scope", "s2"), E("scope", "w"),
            E("scope", "m1"), E("scope", "m2"), E("scope", "m3"),
            E("w", "s1"), E("w", "s2"), E("w", "m1"),
            E("s1", "m2"), E("s2", "m3")],
            danger=2, hint="第二波：护盾守卫把两个哨兵连起来。")]),
    _room("R02", "THE CYCLE", "环", 1, [
        N("scope", "ROOT", (0.50, 0.08), "SCOPE"),
        N("a", "CYCLER", (0.34, 0.40), "CYCLER.A", 64, partner="b"),
        N("b", "CYCLER", (0.66, 0.40), "CYCLER.B", 64, partner="a"),
        N("m1", "MINION", (0.24, 0.74), "MINION.14", 24),
        N("m2", "MINION", (0.76, 0.74), "MINION.15", 24),
    ], [E("scope", "a"), E("scope", "b"), E("a", "b"), E("b", "a"),
        E("a", "m1"), E("b", "m2")],
        danger=2, hint="先破环，否则剪掉一条，另一条会重建。",
        extra_waves=[_room("R02-W2", "DOUBLE CYCLE", "双环", 1, [
            N("scope", "ROOT", (0.50, 0.06), "SCOPE"),
            N("a", "CYCLER", (0.28, 0.34), "CYCLER.C", 64, partner="b"),
            N("b", "CYCLER", (0.72, 0.34), "CYCLER.D", 64, partner="a"),
            N("w", "WARD", (0.50, 0.54), "WARD.20", 100),
            N("m1", "MINION", (0.20, 0.76), "MINION.21", 24),
            N("m2", "MINION", (0.50, 0.82), "MINION.22", 24),
            N("m3", "MINION", (0.80, 0.76), "MINION.23", 24),
        ], [E("scope", "a"), E("scope", "b"), E("scope", "w"),
            E("a", "b"), E("b", "a"),
            E("scope", "m1"), E("scope", "m2"), E("scope", "m3"),
            E("w", "a"), E("w", "b")],
            danger=2, hint="第二波：双环 + 护盾守卫，先弱化再拆环。")]),
    _room("R03", "ALLOCATOR", "分配器", 1, [
        N("scope", "ROOT", (0.50, 0.08), "SCOPE"),
        N("al", "ALLOCATOR", (0.50, 0.32), "ALLOCATOR.16", 90, owned=1),
        N("m1", "MINION", (0.26, 0.62), "MINION.17", 24),
        N("m2", "MINION", (0.74, 0.62), "MINION.18", 24),
        N("ward", "WARD", (0.50, 0.52), "WARD.19", 50),
        N("l1", "LUNGER", (0.18, 0.76), "LUNGER.19", 45),
    ], [E("scope", "al"), E("al", "m1"), E("al", "m2"),
        E("al", "ward"), E("scope", "l1")],
        danger=2, hint="它每 4 秒申请一个新子对象。先剪入边。",
        extra_waves=[_room("R03-W2", "ALLOCATION STORM", "分配风暴", 1, [
            N("scope", "ROOT", (0.50, 0.06), "SCOPE"),
            N("al", "ALLOCATOR", (0.50, 0.28), "ALLOCATOR.24", 80, owned=1),
            N("w", "WARD", (0.24, 0.50), "WARD.25", 100),
            N("s", "SENTINEL", (0.76, 0.50), "SENTINEL.26", 48),
            N("m1", "MINION", (0.20, 0.76), "MINION.27", 24),
            N("m2", "MINION", (0.50, 0.82), "MINION.28", 24),
            N("m3", "MINION", (0.80, 0.76), "MINION.29", 24),
        ], [E("scope", "al"), E("scope", "w"), E("scope", "s"),
            E("al", "w"), E("al", "s"),
            E("al", "m1"), E("al", "m2"), E("al", "m3")],
            danger=3, hint="第二波：分配器 + 护盾守卫 + 哨兵，先断支援再清小怪。")]),
    _room("B1", "GC CORE", "垃圾回收者", 1, [
        N("scope", "ROOT", (0.50, 0.06), "SCOPE"),
        N("m1", "MINION", (0.18, 0.72), "MINION.30", 24),
        N("m2", "MINION", (0.50, 0.78), "MINION.31", 24),
        N("m3", "MINION", (0.82, 0.72), "MINION.32", 24),
        N("s1", "SENTINEL", (0.33, 0.48), "SENTINEL.33", 24),
        N("s2", "SENTINEL", (0.67, 0.48), "SENTINEL.34", 24),
        N("w", "WARD", (0.50, 0.26), "WARD.35", 100),
    ], [E("scope", "w"), E("scope", "s1"), E("scope", "s2"),
        E("scope", "m1"), E("scope", "m2"), E("scope", "m3"),
        E("w", "s1"), E("w", "s2"), E("w", "m1"),
        E("s1", "m1"), E("s1", "m3"), E("s2", "m2")],
        danger=2, boss=True,
        intro="第一波是核心的守卫编队；清完后 GC_CORE 才会出现。",
        hint="先拆护盾守卫的支援，再清哨兵和游标。",
        extra_waves=[_room("B1-BOSS", "GC CORE", "垃圾回收者", 1, [
            N("scope", "ROOT", (0.50, 0.05), "SCOPE"),
            N("core", "GC_CORE", (0.50, 0.30), "GC.CORE", 600,
              boss="gc", pylon=True),
            N("p1", "PYLON", (0.28, 0.76), "PYLON.01", 80),
            N("p2", "PYLON", (0.72, 0.76), "PYLON.02", 80),
        ], [E("scope", "p1"), E("scope", "p2"),
            E("p1", "core"), E("p2", "core")],
            danger=3, boss=True,
            intro="两条根引用托着核心。先拆塔架，再谈核心。",
            hint="核心在塔架全死前免疫。剪断 PYLON 的根引用，或直接打掉它们。")]),

    # ------------------------------------------------------------ 第二区
    _room("R04", "DEADLOCK", "死锁", 2, [
        N("scope", "ROOT", (0.50, 0.07), "SCOPE"),
        N("a", "WARD", (0.32, 0.36), "LOCK.A", 120, owned=2, barrier=True),
        N("b", "WARD", (0.68, 0.36), "LOCK.B", 120, owned=2, barrier=True),
        N("m1", "MINION", (0.28, 0.70), "MINION.20", 36),
        N("m2", "MINION", (0.72, 0.70), "MINION.21", 36),
    ], [E("scope", "a"), E("scope", "a"), E("scope", "b"),
        E("scope", "b"), E("a", "b"), E("b", "a"),
        E("a", "m1"), E("b", "m2")],
        danger=3, hint="两把锁互相引用。屏障会免疫第一次剪断。"),
    _room("R05", "LIVELOCK", "活锁", 2, [
        N("scope", "ROOT", (0.50, 0.07), "SCOPE"),
        N("g1", "GLITCH", (0.34, 0.38), "GHOST.22", 90, cut_immune=True),
        N("g2", "GLITCH", (0.66, 0.38), "GHOST.23", 90, cut_immune=True),
        N("scope2", "ROOT", (0.10, 0.18), "ROOT.02"),
        N("m1", "MINION", (0.50, 0.72), "MINION.24", 40),
        N("l1", "LUNGER", (0.84, 0.76), "LUNGER.24", 50),
    ], [E("scope", "g1"), E("scope", "g2"), E("scope2", "m1"),
        E("scope2", "l1"), E("g1", "m1", "WEAK")],
        danger=3, hint="GLITCH 拒绝被 CUT：用右键打死，或先 CAST 剥掉免疫再剪。"),
    _room("R06", "RACE CONDITION", "竞态", 2, [
        N("scope", "ROOT", (0.50, 0.07), "SCOPE"),
        N("q", "QUANTIZER", (0.50, 0.30), "QUANTIZER.25", 100),
        N("g", "GLITCH", (0.22, 0.62), "GLITCH.26", 70),
        N("m3", "MINION", (0.78, 0.62), "MINION.27", 36),
        N("m1", "MINION", (0.36, 0.78), "MINION.28", 36),
        N("m2", "MINION", (0.64, 0.78), "MINION.29", 36),
    ], [E("scope", "q"), E("scope", "g"), E("scope", "m3"),
        E("q", "m1"), E("q", "m2")],
        danger=4, hint="量化者会持续压画质；GLITCH 剪不动，用右键处理。"),
    _room("B2", "AUDITOR", "审计员", 2, [
        N("scope", "ROOT", (0.50, 0.05), "SCOPE"),
        N("core", "AUDITOR", (0.50, 0.30), "AUDITOR", 800,
          boss="auditor"),
        N("m1", "MINION", (0.24, 0.68), "MINION.30", 50),
        N("m2", "MINION", (0.76, 0.68), "MINION.31", 50),
        N("p1", "PYLON", (0.18, 0.46), "AUDIT.01", 120),
        N("p2", "PYLON", (0.82, 0.46), "AUDIT.02", 120),
    ], [E("scope", "core"), E("scope", "p1"), E("scope", "p2"),
        E("p1", "core"), E("p2", "core"), E("core", "m1"),
        E("core", "m2")],
        danger=4, boss=True,
        intro="它的护盾由你损失画质构成。把画质修回来，才能破盾。",
        hint="护盾 = 损失画质 ×2；画质 ≥75% 时护盾失效。用 ECC 修坏死格。"),

    # ------------------------------------------------------------ 第三区
    _room("R07", "UNION", "联合体", 3, [
        N("scope", "ROOT", (0.50, 0.07), "SCOPE"),
        N("brute", "MINION", (0.50, 0.34), "UNION.BRUTE", 300,
          destructor=True, owned=1),
        N("bomb", "BOMB", (0.28, 0.64), "BOMB.32", 40),
        N("m1", "MINION", (0.72, 0.64), "MINION.33", 50),
        N("ward", "WARD", (0.50, 0.72), "WARD.34", 90),
        N("l1", "LUNGER", (0.18, 0.46), "LUNGER.34", 50),
    ], [E("scope", "brute"), E("scope", "bomb"), E("scope", "m1"),
        E("scope", "ward"), E("scope", "l1"),
        E("bomb", "brute", "WEAK")],
        danger=5, hint="炸弹和硬壳共享血条时，一次引爆等于击杀；突刺者蓄力时剪红边振刀。"),
    _room("R08", "TYPE ERASER", "类型擦除者", 3, [
        N("scope", "ROOT", (0.50, 0.07), "SCOPE"),
        N("er", "ERASER", (0.50, 0.32), "ERASER.35", 260, cut_immune=True),
        N("m1", "MINION", (0.30, 0.66), "MINION.36", 55),
        N("m2", "MINION", (0.70, 0.66), "MINION.37", 55),
        N("p", "PYLON", (0.50, 0.78), "ERASE.PYLON", 100),
    ], [E("scope", "er"), E("scope", "m1"), E("scope", "m2"),
        E("scope", "p"), E("er", "m1"), E("er", "m2"), E("p", "er")],
        danger=5, hint="它拒绝被 CUT。先用 CAST 剥掉类型免疫，再剪或打。"),
    _room("R09", "OFF BY ONE", "差一格", 3, [
        N("scope", "ROOT", (0.50, 0.07), "SCOPE"),
        N("c1", "CRAWLER", (0.20, 0.30), "CRAWLER.38", 120, necro=True),
        N("c2", "CRAWLER", (0.80, 0.30), "CRAWLER.39", 120, necro=True),
        N("q", "QUANTIZER", (0.50, 0.50), "QUANTIZER.40", 120),
        N("m1", "MINION", (0.34, 0.76), "MINION.41", 50),
        N("m2", "MINION", (0.66, 0.76), "MINION.42", 50),
        N("l1", "LUNGER", (0.82, 0.54), "LUNGER.42", 60),
    ], [E("scope", "c1"), E("scope", "c2"), E("scope", "q"),
        E("scope", "l1"), E("q", "m1"), E("q", "m2"),
        E("c1", "c2", "WEAK")],
        danger=6, hint="越界爬虫命中会烧坏一格。用 ECC 修回来。"),
    _room("B3", "KERNEL", "内核", 3, [
        N("scope", "ROOT", (0.50, 0.05), "SCOPE"),
        N("ka", "KERNEL", (0.34, 0.34), "KERNEL.L", 500, boss="kernel"),
        N("kb", "KERNEL", (0.66, 0.34), "KERNEL.R", 500, boss="kernel"),
        N("m1", "MINION", (0.24, 0.72), "MINION.43", 60),
        N("m2", "MINION", (0.76, 0.72), "MINION.44", 60),
    ], [E("scope", "ka"), E("scope", "kb"), E("ka", "kb"),
        E("kb", "ka"), E("ka", "m1"), E("kb", "m2")],
        danger=6, boss=True,
        intro="两个内核互为强引用。只要环还在，它们就不会归零。",
        hint="用 WEAK 破环。两个内核都归零，或都被打掉，才算通关。"),

    # ------------------------------------------------------------ 第四区
    _room("R10", "FRAGMENT TIDE", "碎片潮", 4, [
        N("scope", "ROOT", (0.50, 0.06), "SCOPE"),
        N("ward", "WARD", (0.30, 0.34), "WARD.50", 120, barrier=True),
        N("eye", "SENTINEL", (0.56, 0.32), "SENTINEL.51", 150, owned=1),
        N("m1", "MINION", (0.24, 0.66), "MINION.52", 55),
        N("m2", "MINION", (0.44, 0.70), "MINION.53", 55),
        N("m3", "CRAWLER", (0.74, 0.64), "CRAWLER.54", 90, necro=True),
        N("e1", "EXECUTOR", (0.18, 0.80), "EXECUTOR.54", 160),
    ], [E("scope", "ward"), E("scope", "eye"),
        E("scope", "e1"), E("ward", "m1"), E("eye", "m2"),
        E("eye", "m3")],
        danger=8,
        intro="这不是散兵。WARD 护着炮塔，炮塔带着三只小怪。",
        hint="先 CUT 掉 WARD→小怪的支援边，再处理炮塔；别先杀小怪。"),

    _room("R11", "CACHE LINE", "缓存行", 4, [
        N("scope", "ROOT", (0.50, 0.06), "SCOPE"),
        N("a", "CYCLER", (0.34, 0.34), "CACHE.A", 90, partner="b"),
        N("b", "CYCLER", (0.66, 0.34), "CACHE.B", 90, partner="a"),
        N("guard", "WARD", (0.50, 0.58), "GUARD.55", 140, barrier=True),
        N("p", "PYLON", (0.18, 0.70), "PYLON.56", 110),
    ], [E("scope", "a"), E("scope", "b"), E("scope", "p"),
        E("a", "b", "WEAK"), E("a", "guard"), E("b", "guard")],
        danger=9,
        intro="两个循环体互相搭链，中间的 WARD 在替它们吃伤害。",
        hint="WEAK 破环后，CUT WARD 的支援边；不要被双环拖住。"),

    _room("B4", "FRAGMENT CORE", "碎片核心", 4, [
        N("scope", "ROOT", (0.50, 0.05), "SCOPE"),
        N("core", "GC_CORE", (0.50, 0.28), "FRAGMENT.CORE", 900,
          boss="gc", pylon=True),
        N("p1", "PYLON", (0.26, 0.74), "SHARD.01", 80),
        N("p2", "PYLON", (0.74, 0.74), "SHARD.02", 80),
        N("ward", "WARD", (0.74, 0.48), "SHARD.GUARD", 160, barrier=True),
    ], [E("scope", "p1"), E("scope", "p2"),
        E("p1", "core"), E("p2", "core"),
        E("ward", "core")],
        danger=9, boss=True,
        intro="核心把碎片焊成了新的塔架。WARD 会替它挡下第一刀。",
        hint="先 CUT WARD 的支援，再拆两根塔架；核心在双塔全死前免疫。"),

    # ------------------------------------------------------------ 第五区
    _room("R12", "DEAD STORE", "死存储", 5, [
        N("scope", "ROOT", (0.50, 0.06), "SCOPE"),
        N("er", "ERASER", (0.34, 0.34), "ERASER.60", 320, cut_immune=True),
        N("q", "QUANTIZER", (0.68, 0.34), "QUANTIZER.61", 150),
        N("ward", "WARD", (0.50, 0.60), "WARD.62", 160, barrier=True),
        N("m1", "MINION", (0.20, 0.74), "MINION.63", 70),
        N("m2", "MINION", (0.82, 0.74), "MINION.64", 70),
        N("e1", "EXECUTOR", (0.18, 0.48), "EXECUTOR.64", 160),
    ], [E("scope", "er"), E("scope", "q"), E("scope", "ward"),
        E("scope", "e1"), E("er", "m1"), E("q", "m2"),
        E("ward", "er")],
        danger=10,
        intro="擦除者让 CUT 失效；量化者持续吃你的画质；WARD 替它们挡刀。",
        hint="先 CAST 擦除者，再 CUT；不要同时把 WEAK 和 CUT 都交给同一个目标。"),

    _room("R13", "OOM EDGE", "OOM 边缘", 5, [
        N("scope", "ROOT", (0.50, 0.06), "SCOPE"),
        N("ka", "KERNEL", (0.32, 0.30), "KERNEL.SHARD.L", 180),
        N("kb", "KERNEL", (0.68, 0.30), "KERNEL.SHARD.R", 180),
        N("c", "CYCLER", (0.50, 0.56), "OOM.CYCLE", 120, partner="d"),
        N("d", "CYCLER", (0.50, 0.76), "OOM.CYCLE.B", 120, partner="c"),
        N("l1", "LUNGER", (0.84, 0.56), "LUNGER.72", 70),
    ], [E("scope", "ka"), E("scope", "kb"), E("scope", "l1"),
        E("ka", "kb"), E("ka", "c"), E("kb", "d"),
        E("c", "d", "WEAK")],
        danger=11,
        intro="两个内核碎片共享一条环，越晚破环，弹幕越密。",
        hint="WEAK 破环后集中 CUT 根边；先杀带输出的 KERNEL.SHARD。"),

    _room("B5", "OOM", "内存耗尽", 5, [
        N("scope", "ROOT", (0.50, 0.05), "SCOPE"),
        N("ka", "KERNEL", (0.32, 0.28), "OOM.L", 700, boss="kernel"),
        N("kb", "KERNEL", (0.68, 0.28), "OOM.R", 700, boss="kernel"),
        N("m1", "MINION", (0.20, 0.70), "MINION.70", 80),
        N("m2", "MINION", (0.80, 0.70), "MINION.71", 80),
        N("ward", "WARD", (0.50, 0.62), "WARD.72", 180, barrier=True),
    ], [E("scope", "ka"), E("scope", "kb"), E("ka", "kb"),
        E("kb", "ka"), E("ka", "m1"), E("kb", "m2"), E("ward", "ka"),
        E("ward", "kb")],
        danger=12, boss=True,
        intro="最后一块内存被两个内核互相引用。WARD 正在替它们续命。",
        hint="先拆 WARD 的支援，再用 WEAK 破双内核环；全部归零才算通关。"),
]

TUTORIAL_COUNT = 4
ROOM_BY_CODE = {r["code"]: r for r in ROOMS}
TUTORIALS = [r for r in ROOMS if r.get("tutorial")]
RUN_ROOMS = [r for r in ROOMS if not r.get("tutorial")]
