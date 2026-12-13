"""问候语数据/时段/去重/雪见话术测试。"""
import datetime as dt
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from modules import greetings as g  # noqa: E402


def main() -> None:
    assert len(g.ENTRIES) == 106, len(g.ENTRIES)
    assert g.ROTATE_SECONDS == 30, g.ROTATE_SECONDS
    assert g.all_avatars() == {
        "reimu", "marisa", "aya", "sakuya", "keine",
        "patchouli", "remilia", "flandre", "yukari",
        "kaguya", "eirin", "reisen", "tewi", "kagerou",
    }
    for e in g.ENTRIES:
        assert "{name}" in e["text"], e
    print("  OK  106 条 / 14 个角色 / 都带 {name}")

    # 月兔 tewi 的中文名是「帝」，不是「天为」
    speakers = {e["speaker"] for e in g.ENTRIES}
    assert "天为" not in speakers, speakers
    assert "帝" in speakers
    print("  OK  月兔名讳：帝（不再是天为）")

    # 每个角色都要能覆盖五个时段
    slots = (g.MORNING, g.AFTERNOON, g.EVENING, g.LATE, "any")
    for avatar in g.all_avatars():
        have = {e["slot"] for e in g.ENTRIES if e["avatar"] == avatar}
        assert set(slots) <= have, (avatar, sorted(have))
    print("  OK  每个角色都覆盖五个时段")

    expect = {0: g.LATE, 5: g.LATE, 6: g.MORNING, 11: g.MORNING,
              12: g.AFTERNOON, 17: g.AFTERNOON, 18: g.EVENING,
              22: g.EVENING, 23: g.LATE}
    for hour, slot in expect.items():
        assert g.slot_for_hour(hour) == slot, (hour, slot)
    print("  OK  时段边界 06 / 12 / 18 / 23")

    cases = [
        ("05:59:59", "06:00"),
        ("06:00:00", "12:00"),
        ("11:59:00", "12:00"),
        ("12:00:00", "18:00"),
        ("17:59:00", "18:00"),
        ("18:00:00", "23:00"),
        ("22:59:00", "23:00"),
        ("23:00:00", "06:00"),
        ("00:00:00", "06:00"),
    ]
    for t, want in cases:
        now = dt.datetime.fromisoformat("2026-11-21T" + t)
        got = g.next_boundary(now).strftime("%H:%M")
        assert got == want, (t, got, want)
    print("  OK  下一时段边界")

    bad = {
        g.MORNING: ("下午好", "晚上好", "凌晨", "深夜"),
        g.AFTERNOON: ("早上好", "晚上好", "凌晨", "深夜"),
        g.EVENING: ("早上好", "下午好", "凌晨", "深夜"),
        g.LATE: ("早上好", "下午好", "晚上好"),
        "any": ("早上好", "下午好", "晚上好", "凌晨", "深夜"),
    }
    for slot, words in bad.items():
        for e in g.ENTRIES:
            if e["slot"] == slot:
                assert not any(w in e["text"] for w in words), e
    print("  OK  时段文案没有串词")

    # 雪见话术只在落雪时参与抽取
    rng = random.Random(20261213)
    plain = [g.pick_entry(g.MORNING, (), "", rng, snow=False) for _ in range(300)]
    assert all(e["when"] != "snow" for e in plain)
    snowy = [g.pick_entry(g.MORNING, (), "", rng, snow=True) for _ in range(300)]
    assert any(e["when"] == "snow" for e in snowy)
    assert all(e["when"] != "snow" for e in g.entries_for(g.MORNING, snow=False))
    assert any(e["when"] == "snow" for e in g.entries_for(g.MORNING, snow=True))
    print("  OK  雪见话术只在落雪时出现")

    # 连续抽取：最近 10 条去重 + 不连续同一角色
    rng = random.Random(20261121)
    recent = []
    last = ""
    slides = []
    for _ in range(80):
        e = g.pick_entry(g.EVENING, recent, last, rng)
        assert e["id"] not in recent, e
        assert e["avatar"] != last, (last, e)
        recent = (recent + [e["id"]])[-10:]
        last = e["avatar"]
        slides.append(e["id"])
    assert len(set(slides)) >= 10
    print("  OK  最近 10 条不重复 / 不连续同一角色")

    # 节日话术：644 条，每阶段 14 角色各 1 条，都带 {name}
    from modules import festivals, festival_lines
    slots_f = (g.MORNING, g.AFTERNOON, g.EVENING, g.LATE)
    total_f = 0
    avatars = g.all_avatars()
    for fest in festivals.FESTIVALS:
        data = festival_lines.LINES.get(fest["key"])
        assert data is not None, fest["key"]
        for phase_key, _label, _lo, _hi in fest["phases"]:
            phase = data.get(phase_key)
            assert phase is not None, (fest["key"], phase_key)
            speakers = []
            for slot in slots_f:
                items = phase.get(slot) or []
                assert len(items) >= 1, (fest["key"], phase_key, slot)
                for speaker, avatar, text in items:
                    assert "{name}" in text, (fest["key"], phase_key, text)
                    assert avatar in avatars, (fest["key"], phase_key, avatar)
                    speakers.append(speaker)
                total_f += len(items)
            assert len(set(speakers)) == 14, (fest["key"], phase_key, len(set(speakers)))
    assert total_f == 644, total_f
    print("  OK  节日话术 644 条 / 每阶段 14 角色")

    # 春节 9 天 126 条，跨天不重样；全表 644 条也不重样
    spring = festival_lines.LINES["spring"]
    spring_texts = [t[2] for ph in spring.values() for s in slots_f for t in ph.get(s, [])]
    assert len(spring_texts) == 126 == len(set(spring_texts))
    all_texts = [t[2] for data in festival_lines.LINES.values()
                 for ph in data.values() for s in slots_f for t in ph.get(s, [])]
    assert len(all_texts) == 644 == len(set(all_texts))
    print("  OK  春节 126 条 / 全表 644 条都不重样")

    # 节日抽取：只从当前阶段/时段出
    fest = festivals.active_on(dt.date(2027, 2, 5))
    allowed = {t[2] for t in festival_lines.LINES["spring"]["eve"]["morning"]}
    rng2 = random.Random(7)
    for _ in range(200):
        e = g.pick_festival_entry(fest, g.MORNING, (), "", rng2)
        assert e is not None and e["text"] in allowed, e
    assert g.pick_festival_entry(None, g.MORNING) is None
    print("  OK  节日话术阶段互斥")

    print("RESULT: PASS")


if __name__ == "__main__":
    main()
