# 符卡单词簿通知铃声

这里的 12 个 `toast_*.wav` 从符卡作业簿的 `assets/sounds/` 复制而来，
对应其 `modules/sound.py` 中的 `CUE_LABELS`。

- 均为符卡作业簿的原创合成铃声（和风电子 / 神社铃），没有使用东方 Project 原曲采样。
- 本程序默认按 `01` → `12` 顺序轮换全部 12 首；也可在设置中固定一首或关闭铃声。
- Toast 本身设为静音，由 `lexicon/sound.py` 使用 Windows `winsound` 播放；
  文件缺失或播放失败时退回 Windows 的 `SystemNotification` 系统通知音。
