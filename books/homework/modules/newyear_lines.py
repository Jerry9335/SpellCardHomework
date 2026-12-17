# -*- coding: utf-8 -*-
"""2027 丁未羊年祝福池：30 条，覆盖 14 位现有角色 + 主开发者两封。

这里只有数据，不依赖 Tk / Pillow，方便单测和未来年份扩展。
"""
from __future__ import annotations

POOL_VERSION = 1

# 14 位现有角色；key 与 assets/char/fan/avatar_<key>.png 对应。
CHARACTERS = {
    "reimu": "博丽灵梦",
    "marisa": "雾雨魔理沙",
    "yukari": "八云紫",
    "sakuya": "十六夜咲夜",
    "remilia": "蕾米莉亚",
    "flandre": "芙兰朵露",
    "patchouli": "帕秋莉",
    "keine": "上白泽慧音",
    "kaguya": "蓬莱山辉夜",
    "eirin": "八意永琳",
    "reisen": "铃仙",
    "tewi": "因幡帝",
    "aya": "射命丸文",
    "kagerou": "今泉影狼",
}

# 2027–2035；农历日期以 modules/festivals.py 的 chunjie 为准。
ZODIAC = {
    2027: {"stem": "丁未", "prev": "丙午", "animal": "羊", "seal": "未羊",
           "auspicious": "三阳开泰"},
    2028: {"stem": "戊申", "prev": "丁未", "animal": "猴", "seal": "申猴",
           "auspicious": "金猴献瑞"},
    2029: {"stem": "己酉", "prev": "戊申", "animal": "鸡", "seal": "酉鸡",
           "auspicious": "金鸡报晓"},
    2030: {"stem": "庚戌", "prev": "己酉", "animal": "狗", "seal": "戌狗",
           "auspicious": "瑞犬迎春"},
    2031: {"stem": "辛亥", "prev": "庚戌", "animal": "猪", "seal": "亥猪",
           "auspicious": "金猪拱门"},
    2032: {"stem": "壬子", "prev": "辛亥", "animal": "鼠", "seal": "子鼠",
           "auspicious": "灵鼠衔春"},
    2033: {"stem": "癸丑", "prev": "壬子", "animal": "牛", "seal": "丑牛",
           "auspicious": "牛转乾坤"},
    2034: {"stem": "甲寅", "prev": "癸丑", "animal": "虎", "seal": "寅虎",
           "auspicious": "虎虎生威"},
    2035: {"stem": "乙卯", "prev": "甲寅", "animal": "兔", "seal": "卯兔",
           "auspicious": "玉兔呈祥"},
}

# 每条：character=角色 key；short=立绘下一句话；body=正文；heading=可选抬头。
BLESSINGS = [
    {
        "key": "reimu-box", "year": 2027, "character": "reimu",
        "short": "平安就好。",
        "body": "正月初一，未羊年。神社的铃响了三下，赛钱箱还是空的——不过没关系，羊年要喜气洋洋，平安就好。"
                "新的一年，愿你退治掉所有烦心事，剩下的时间，慢慢过。",
    },
    {
        "key": "reimu-sleep", "year": 2027, "character": "reimu",
        "short": "今晚不许熬夜。",
        "body": "紫说今晚不许熬夜，我觉得她说得对。羊年的第一觉要睡足，明天的赛钱……咳，"
                "明天的事明天再说。新年快乐。",
    },
    {
        "key": "marisa-book", "year": 2027, "character": "marisa",
        "short": "好书要留在身边久一点。",
        "body": "羊年也要借书？可以，记得还。羊年借书，咩有烦恼——有也先欠着。我可不是在催你，好书要留在身边久一点。"
                "新年快乐，别把日子过成借条。",
    },
    {
        "key": "marisa-stardust", "year": 2027, "character": "marisa",
        "short": "你自己也很闪。",
        "body": "羊年的第一发星尘，给你。愿你的烦恼像弹幕一样被擦掉，愿你的努力像魔法一样有回响。"
                "别光看我，你自己也很闪。",
    },
    {
        "key": "yukari-moon", "year": 2027, "character": "yukari",
        "short": "偶尔停下来，看看月亮。",
        "body": "未羊年，长乐未央。间隙里的月光比平时慢半拍；别急着赶路，偶尔停下来，看看月亮，也看看自己。",
    },
    {
        "key": "yukari-sleep", "year": 2027, "character": "yukari",
        "short": "不必一直紧绷。",
        "body": "正月初一，境界也会打盹。今晚不许熬夜——这是规矩。羊年要精神一点，但不必一直紧绷。",
    },
    {
        "key": "sakuya-time", "year": 2027, "character": "sakuya",
        "short": "把时间花在值得的人身上。",
        "body": "时间在正月也会慢下来。羊年的第一杯红茶，我替你温好了；愿你今年有余裕，"
                "把每一件小事都做得漂亮。",
    },
    {
        "key": "sakuya-perfect", "year": 2027, "character": "sakuya",
        "short": "知道什么时候该停。",
        "body": "完美不是把所有事都做完，而是知道什么时候该停。羊年，愿你把时间花在值得的人身上。",
    },
    {
        "key": "remilia-fate", "year": 2027, "character": "remilia",
        "short": "你才是握笔的人。",
        "body": "命运在羊年也会打盹。别把它太当回事——你才是握笔的人。羊年，愿你名扬四海，威风又自在。",
    },
    {
        "key": "remilia-house", "year": 2027, "character": "remilia",
        "short": "有一个随时能回去的地方。",
        "body": "红魔馆的灯笼挂好了。羊年，愿你有一个随时能回去的地方，也有一群愿意等你的人。",
    },
    {
        "key": "flandre-candy", "year": 2027, "character": "flandre",
        "short": "要玩得开心，也要记得回家。",
        "body": "羊年的糖果分你一半！新的一年，要玩得喜气洋洋，也要记得回家。破坏什么的……今天先不要。",
    },
    {
        "key": "flandre-firework", "year": 2027, "character": "flandre",
        "short": "遇到让你眼睛发亮的事。",
        "body": "羊年的烟花要放得比星星还高。愿你今年也能遇到让你眼睛发亮的事。",
    },
    {
        "key": "patchouli-book", "year": 2027, "character": "patchouli",
        "short": "别熬太晚。",
        "body": "羊年的书页，洋洋洒洒。愿你在新的一年里，读到喜欢的书，遇到讲得通的人，别熬太晚——咩有关系，明天再读。",
    },
    {
        "key": "patchouli-quiet", "year": 2027, "character": "patchouli",
        "short": "慢慢把日子读完。",
        "body": "图书馆今天很安静。羊年，愿你也有一个不被打扰的角落，慢慢把日子读完。",
    },
    {
        "key": "keine-history", "year": 2027, "character": "keine",
        "short": "每一天都比去年更从容。",
        "body": "正月初一，历史翻到新的一页。未羊年，长乐未央；愿你写下的每一天，都比去年更从容。",
    },
    {
        "key": "keine-school", "year": 2027, "character": "keine",
        "short": "你也是需要被照顾的人。",
        "body": "寺子屋的孩子们又长了一岁。羊年，愿你也有被温柔对待的时候——你也是需要被照顾的人。",
    },
    {
        "key": "kaguya-moon", "year": 2027, "character": "kaguya",
        "short": "慢慢来，也是一种活法。",
        "body": "永远亭的月亮，羊年也照常升起。愿你今年不必追赶什么，慢慢来，也是一种活法——咩有关系。",
    },
    {
        "key": "kaguya-game", "year": 2027, "character": "kaguya",
        "short": "赢也开心，输也开心。",
        "body": "羊年的第一局游戏，我让你先手。愿你在新的一年里，赢也开心，输也开心。",
    },
    {
        "key": "eirin-medicine", "year": 2027, "character": "eirin",
        "short": "健康比什么都重要。",
        "body": "羊年也要记得按时吃饭、按时睡觉。先把身体养好——咩有问题；"
                "药我放在这里了，不是让你吃，是提醒你，健康比什么都重要。",
    },
    {
        "key": "eirin-plan", "year": 2027, "character": "eirin",
        "short": "少一些计划，多一些说走就走。",
        "body": "月之头脑也会在正月偷懒。羊年，愿你少一些计划，多一些说走就走。",
    },
    {
        "key": "reisen-pound", "year": 2027, "character": "reisen",
        "short": "少一点心慌，多一点笃定。",
        "body": "羊年的捣药声，一下一下，像在数日子。愿你今年少一点心慌，多一点笃定；咩有烦恼。",
    },
    {
        "key": "reisen-wave", "year": 2027, "character": "reisen",
        "short": "愿你的心事有人听见。",
        "body": "月兔的耳朵能听见很远的地方。羊年，愿你的心事有人听见，愿你的努力有人看见。",
    },
    {
        "key": "tewi-luck", "year": 2027, "character": "tewi",
        "short": "你信，它就是。",
        "body": "羊年的幸运胡萝卜，分你一根。别问是不是真的——咩有道理，你信，它就是。新年快乐！",
    },
    {
        "key": "tewi-mochi", "year": 2027, "character": "tewi",
        "short": "永远有人陪你闹。",
        "body": "兔子在正月也要捣年糕。羊年，愿你偶尔恶作剧，偶尔被原谅，永远有人陪你闹。",
    },
    {
        "key": "aya-headline", "year": 2027, "character": "aya",
        "short": "有不必上新闻的平静。",
        "body": "羊年的头条我留给你。愿你今年有值得被记录的好事，也有不必上新闻的平静——喜气洋洋，咩有坏事。",
    },
    {
        "key": "aya-wind", "year": 2027, "character": "aya",
        "short": "想见的人都正好在。",
        "body": "天狗的风从正月初一吹到年尾。羊年，愿你想去的地方都顺风，想见的人都正好在。",
    },
    {
        "key": "kagerou-moon", "year": 2027, "character": "kagerou",
        "short": "藏得住柔软，也亮得出爪牙。",
        "body": "羊年的满月，照在竹林里。愿你在新的一年里，藏得住柔软，也亮得出爪牙；扬眉吐气。",
    },
    {
        "key": "kagerou-fur", "year": 2027, "character": "kagerou",
        "short": "毛茸茸的，也可以是你自己。",
        "body": "冬天还没走，羊年的风有点凉。记得穿暖一点——毛茸茸的，也可以是你自己。",
    },
    {
        "key": "dev-long", "year": 2027, "character": "yukari",
        "short": "谢谢你让「符卡作业簿」又陪你走过一年。",
        "heading": "致一直守在屏幕前的你：",
        "body": "正月初一，丁未羊年到了；未羊年，长乐未央。谢谢你让「符卡作业簿」又陪你走过一年。\n\n"
                "那些深夜的截屏、补作业的焦虑、终于点下“交卷”的一刻，我都知道。\n\n"
                "新的一年，愿你三阳开泰、诸事顺遂；有灵梦的运气、魔理沙的干劲，"
                "也别忘了像紫一样，偶尔停下来看看月亮。\n\n"
                "如果这个小小的工具替你省下了一点时间，请把那些时间拿去睡觉、陪家人、做喜欢的事。"
                "这比任何一张满分答卷都重要。",
    },
    {
        "key": "dev-short", "year": 2027, "character": "yukari",
        "short": "愿你少一点赶路，多一点抵达。",
        "body": "做这个小小工具的日子里，最想说的还是谢谢。未羊年，长乐未央；谢谢你愿意把深夜的一部分交给它。"
                "羊年，愿你少一点赶路，多一点抵达；也愿你每次打开它，都只是需要它，而不是被它追着跑。",
    },
]


def year_info(year: int) -> dict:
    info = dict(ZODIAC.get(year) or {})
    info["year"] = int(year)
    info.setdefault("stem", f"{year}")
    info.setdefault("prev", "")
    info.setdefault("animal", "")
    info.setdefault("seal", f"{year}")
    info.setdefault("auspicious", "新春大吉")
    return info


def pool_for(year: int) -> list[dict]:
    if int(year) == 2027:
        return list(BLESSINGS)
    # 未来年份的兜底：每个角色一条，文案按生肖替换；后续可逐年补全。
    info = year_info(year)
    out = []
    for key, name in CHARACTERS.items():
        out.append({
            "key": f"{year}-{key}", "year": int(year), "character": key,
            "short": f"{info['auspicious']}，岁岁平安。",
            "body": f"正月初一，{info['stem']}年。{info['auspicious']}。"
                    f"愿你在{info['animal']}年里，心里有光，脚下有路；"
                    f"该努力的时候努力，该休息的时候，也安心休息。",
        })
    out.append({
        "key": f"{year}-dev", "year": int(year), "character": "yukari",
        "short": "谢谢你还在。",
        "heading": "致一直守在屏幕前的你：",
        "body": f"正月初一，{info['stem']}年到了。谢谢你让「符卡作业簿」又陪你走过一年。"
                f"新的一年，{info['auspicious']}；愿你把省下来的时间，花在真正想过的生活上。",
    })
    return out


def character_name(key: str) -> str:
    return CHARACTERS.get(str(key or ""), "八云紫")
