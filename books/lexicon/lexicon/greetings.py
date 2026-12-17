"""符卡单词簿的随机一言。

设计参考了符卡作业簿的问候语机制，但本模块是独立实现：
- 按 早 / 下午 / 晚上 / 深夜 四个时段抽取
- 每 30 秒轮换
- 最近 10 条不重复
- 尽量不连续出现同一个角色
- 时段专属台词权重高于通用台词
"""
from __future__ import annotations

import datetime as dt
import random

MORNING = "morning"
AFTERNOON = "afternoon"
EVENING = "evening"
LATE = "late"

SLOT_LABELS = {
    MORNING: "早晨",
    AFTERNOON: "下午",
    EVENING: "晚上",
    LATE: "深夜",
}

ROTATE_SECONDS = 30

# (speaker, avatar, slot, text)
_RAW = [
    # ---------------- 早晨 ----------------
    ("灵梦", "reimu", MORNING, "早。晨风正好，先把昨天那组词翻一遍吧。"),
    ("魔理沙", "marisa", MORNING, "早上好。今天的新词，我可要一炮全收走。"),
    ("慧音", "keine", MORNING, "早安。趁头脑清醒，先记十个词。"),
    ("咲夜", "sakuya", MORNING, "早上好。今天的词卷，已经按顺序排好了。"),
    ("帕秋莉", "patchouli", MORNING, "早晨适合读书。别把书页折了。"),
    ("紫", "yukari", MORNING, "早安。境界的早晨很安静，正好背词。"),
    ("文文", "aya", MORNING, "早上好。今天的号外头条：又有人来背单词了。"),
    ("芙兰", "flandre", MORNING, "早上好！今天玩……啊不，今天背什么词？"),
    ("辉夜", "kaguya", MORNING, "早安。竹林的晨露未干，先读一卷如何？"),
    ("永琳", "eirin", MORNING, "早上好。先喝口水，再开始今天的词卷。"),
    ("铃仙", "reisen", MORNING, "早上好。今天的词，我会好好记住的……大概。"),
    ("帝", "tewi", MORNING, "早啊！今天来猜猜哪个词会先忘？我保证不骗你。"),
    ("影狼", "kagerou", MORNING, "早、早上好。今天也一起背词吧……我会控制住的。"),

    # ---------------- 下午 ----------------
    ("灵梦", "reimu", AFTERNOON, "下午好。香火钱没涨，待背的词倒是一堆。"),
    ("魔理沙", "marisa", AFTERNOON, "下午犯困？来一组新词，比咖啡提神！"),
    ("慧音", "keine", AFTERNOON, "下午好。复习一遍再休息，记得更牢。"),
    ("咲夜", "sakuya", AFTERNOON, "下午好。红茶和今天的词卷都准备好了。"),
    ("帕秋莉", "patchouli", AFTERNOON, "下午好。这本书看完再走，单词也一样。"),
    ("紫", "yukari", AFTERNOON, "下午好。要不要来境界这边打个盹？……先把词背完。"),
    ("文文", "aya", AFTERNOON, "下午好。今天的新闻里，有你要考的词吗？"),
    ("芙兰", "flandre", AFTERNOON, "下午好！陪我背一会儿词嘛，就一会儿。"),
    ("辉夜", "kaguya", AFTERNOON, "下午好。下一局棋之前，先看十个词？"),
    ("永琳", "eirin", AFTERNOON, "下午好。气色不错，今天的词应该记得住。"),
    ("铃仙", "reisen", AFTERNOON, "下午好。我的眼睛有点晕，别、别靠太近。"),
    ("帝", "tewi", AFTERNOON, "下午好。胡萝卜分你一半——背完词才给。"),
    ("影狼", "kagerou", AFTERNOON, "下午好。今天的太阳很好，适合翻词卷。"),

    # ---------------- 晚上 ----------------
    ("灵梦", "reimu", EVENING, "晚上好。退治完就回去，词还没背完呢。"),
    ("魔理沙", "marisa", EVENING, "晚上好。夜战可是我的主场，复习也一样。"),
    ("慧音", "keine", EVENING, "晚上好。寺子屋的灯灭了，书还没合上。"),
    ("咲夜", "sakuya", EVENING, "晚上好。今天的日程里，还差一组词。"),
    ("帕秋莉", "patchouli", EVENING, "晚上好。图书馆的灯还亮着，慢慢翻。"),
    ("紫", "yukari", EVENING, "晚上好。夜晚的境界，最适合读书了。"),
    ("文文", "aya", EVENING, "晚上好。夜里的新闻，才最有趣呢；夜里的词也是。"),
    ("芙兰", "flandre", EVENING, "晚上好。夜里也能玩吗？那先背完再说。"),
    ("蕾米莉亚", "remilia", EVENING, "晚上好。红月之下，连单词都显得神秘。"),
    ("辉夜", "kaguya", EVENING, "晚上好。月亮升起来了，正是读词的时候。"),
    ("永琳", "eirin", EVENING, "晚上好。月之头脑也要休息，今天的词就到这里。"),
    ("铃仙", "reisen", EVENING, "晚上好。月兔的耳朵很灵，你念词的声音我听见了。"),
    ("帝", "tewi", EVENING, "晚上好。月兔的恶作剧时间到啦！……背完词再玩。"),
    ("影狼", "kagerou", EVENING, "晚上好。月亮一出来，我就有点……别、别在意。"),

    # ---------------- 深夜 ----------------
    ("紫", "yukari", LATE, "都这个时辰了，还不睡？明天的复习可不会等你。"),
    ("灵梦", "reimu", LATE, "这个点还不睡？符卡都要失效了。"),
    ("魔理沙", "marisa", LATE, "深夜才是魔女的黄金时间！不过背词也别太晚。"),
    ("帕秋莉", "patchouli", LATE, "熬夜看书，小心哮喘。图书馆要闭馆了。"),
    ("咲夜", "sakuya", LATE, "夜深了，请早点休息。明天的词卷我替你留着。"),
    ("芙兰", "flandre", LATE, "还醒着？陪我玩一会儿嘛。……还是去睡吧。"),
    ("辉夜", "kaguya", LATE, "永夜的时间，也别熬坏了身子。"),
    ("永琳", "eirin", LATE, "这个时辰还不睡？再这样，我可要开药方了。"),
    ("铃仙", "reisen", LATE, "已经这么晚了……再不睡，明天会没精神的。"),
    ("帝", "tewi", LATE, "这么晚还不睡？嘿嘿，是不是在等我讲鬼故事？"),
    ("影狼", "kagerou", LATE, "夜深了。狼的耳朵会听到很多声音，快休息吧。"),
    ("慧音", "keine", LATE, "夜校可没有这么晚的课。去睡吧。"),
    ("文文", "aya", LATE, "深夜的新闻最值钱，不过健康更值钱。"),
    ("蕾米莉亚", "remilia", LATE, "夜还长着呢，命运可不会催你睡。"),

    # ---------------- 通用 ----------------
    ("灵梦", "reimu", "any", "欢迎回来。神社今天也照常营业。"),
    ("魔理沙", "marisa", "any", "又来背词啦？这次可别输给我。"),
    ("慧音", "keine", "any", "学习也要劳逸结合。"),
    ("咲夜", "sakuya", "any", "需要红茶吗？"),
    ("帕秋莉", "patchouli", "any", "图书馆保持安静。"),
    ("紫", "yukari", "any", "境界这边请～"),
    ("文文", "aya", "any", "要接受采访吗？说说今天背了多少词。"),
    ("蕾米莉亚", "remilia", "any", "命运把你带到这里了呢。"),
    ("芙兰", "flandre", "any", "来玩吗？我保证这次不会弄坏东西。"),
    ("辉夜", "kaguya", "any", "欢迎来到永远亭。这里的时光，走得比外面慢一些。"),
    ("永琳", "eirin", "any", "身体是学习的本钱。先坐下，让我诊一诊。"),
    ("铃仙", "reisen", "any", "欢迎回来。要买点月都的药吗？很、很有效的。"),
    ("帝", "tewi", "any", "来玩吧！输了的人请我吃胡萝卜。"),
    ("影狼", "kagerou", "any", "欢迎。要、要一起散步吗？我不会咬人的。"),
]


def _build_entries() -> list[dict]:
    entries = []
    for speaker, avatar, slot, text in _RAW:
        entries.append({
            "id": len(entries),
            "speaker": speaker,
            "avatar": avatar,
            "slot": slot,
            "text": text,
        })
    return entries


ENTRIES = _build_entries()


def slot_for_hour(hour: int) -> str:
    if 6 <= hour < 12:
        return MORNING
    if 12 <= hour < 18:
        return AFTERNOON
    if 18 <= hour < 23:
        return EVENING
    return LATE


def slot_for_now(now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now()
    return slot_for_hour(now.hour)


def next_boundary(now: dt.datetime | None = None) -> dt.datetime:
    """下一个时段切换点：06 / 12 / 18 / 23 / 次日 06。"""
    now = now or dt.datetime.now()
    today = now.date()
    points = [6, 12, 18, 23]
    candidates = [dt.datetime.combine(today, dt.time(h)) for h in points]
    candidates.append(dt.datetime.combine(today + dt.timedelta(days=1), dt.time(6)))
    for point in candidates:
        if point > now:
            return point
    return candidates[-1]


def all_avatars() -> set[str]:
    return {e["avatar"] for e in ENTRIES}


def pick_entry(slot: str, recent_ids=(), last_avatar: str = "",
               rng: random.Random | None = None) -> dict:
    rng = rng or random
    specific = [e for e in ENTRIES if e["slot"] == slot]
    general = [e for e in ENTRIES if e["slot"] == "any"]
    pool = specific * 3 + general
    recent = set(recent_ids)
    fresh = [e for e in pool if e["id"] not in recent]
    if last_avatar:
        changed = [e for e in fresh if e["avatar"] != last_avatar]
        if changed:
            fresh = changed
    if not fresh:
        fresh = pool
    return rng.choice(fresh)
