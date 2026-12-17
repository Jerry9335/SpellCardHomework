"""词书目录与命名规则。

这里只定义名字和分类，不读取任何数据文件；数据构建脚本和界面共用。
"""
from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ExamVolume:
    code: str
    label: str
    folder: str
    prefix: str
    base: str

    @property
    def spell_name(self) -> str:
        return f"{self.prefix}「{self.base}」"

    @property
    def label_with_code(self) -> str:
        code = {
            "CET4": "CET-4",
            "CET6": "CET-6",
            "TEM4": "TEM-4",
            "TEM8": "TEM-8",
            "TOEFL": "TOEFL",
            "IELTS": "IELTS",
        }.get(self.code)
        return f"{self.label}（{code}）" if code else self.label


# 主词书的展示顺序：四级、六级相邻，专四、专八相邻。
EXAMS: tuple[ExamVolume, ...] = (
    ExamVolume("ZHK", "中考", "2.中考", "慧符", "寺子屋启明"),
    ExamVolume("GZK", "高考", "2.高考", "月符", "月都登科"),
    ExamVolume("CET4", "四级", "3.四级", "红符", "红魔星火"),
    ExamVolume("CET6", "六级", "4.六级", "魔符", "雾雨流光"),
    ExamVolume("TEM4", "专四", "3.专四", "竹符", "永远亭竹影"),
    ExamVolume("TEM8", "专八", "4.专八", "境符", "八云境界"),
    ExamVolume("KYS", "考研", "5.考研", "灵符", "博丽求道"),
    ExamVolume("KBS", "考博", "6.考博", "史符", "白泽万识"),
    ExamVolume("TOEFL", "托福", "7.托福", "通符", "香霖万国"),
    ExamVolume("IELTS", "雅思", "7.雅思", "渡符", "星莲远渡"),
)

EXAM_BY_CODE = {exam.code: exam for exam in EXAMS}
EXAM_BY_FOLDER = {exam.folder: exam for exam in EXAMS}

# 数据中几本明显放错文件夹的原书：只修正来源归属，不改原文件。
SOURCE_VOLUME_OVERRIDES = {
    r"4.专八\21天突破英语专4核心词汇.xlsx": "TEM4",
    r"4.专八\星火全新专4词汇周计划.xlsx": "TEM4",
}

# 原词表标题中的版本关键词 → 分册符名。
SOURCE_SUFFIX_RULES: tuple[tuple[str, str], ...] = (
    ("便携", "袖星"),
    ("口袋", "袖星"),
    ("正序", "晨钟"),
    ("乱序", "星轨"),
    ("周计划", "七曜"),
    ("分频", "潮汐"),
    ("高频", "惊雷"),
    ("核心", "心核"),
    ("闪过", "刹那"),
    ("红宝书", "绯页"),
    ("真题", "真影"),
    ("词以类记", "类符"),
    ("阅读", "真影"),
)
DEFAULT_SOURCE_SUFFIX = "玄卷"
STORY_SUFFIX = "词章"


def source_suffix(filename: str) -> str:
    title = filename
    for key, suffix in SOURCE_SUFFIX_RULES:
        if key in title:
            return suffix
    return DEFAULT_SOURCE_SUFFIX


def source_spell_name(exam_code: str, filename: str, index: int) -> str:
    exam = EXAM_BY_CODE[exam_code]
    return f"{exam.prefix}「{exam.base}·{source_suffix(filename)}{index:02d}」"


def story_spell_name(index: int) -> str:
    exam = EXAM_BY_CODE["IELTS"]
    return f"{exam.prefix}「{exam.base}·{STORY_SUFFIX}{index:02d}」"


def exam_for_source(rel_path: str) -> ExamVolume:
    # rel_path 使用 Windows 风格反斜杠；统一一下方便匹配。
    norm = rel_path.replace("/", "\\")
    code = SOURCE_VOLUME_OVERRIDES.get(norm)
    if code:
        return EXAM_BY_CODE[code]
    top = norm.split("\\", 1)[0]
    return EXAM_BY_FOLDER[top]


def is_source_filename_excel(filename: str) -> bool:
    return filename.lower().endswith(".xlsx")


def display_book_label(book: dict) -> str:
    """给界面用：主词书 / 原始词表 / 故事词汇。"""
    kind = book.get("kind")
    if kind == "main":
        return "主词书"
    if kind == "story":
        return "故事词汇"
    if kind == "source":
        return "原始词表"
    return "词书"


def pretty_source_title(filename: str) -> str:
    title = re.sub(r"\.[xX][lL][sS][xX]$", "", filename)
    return title.strip()
