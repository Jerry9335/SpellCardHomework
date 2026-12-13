# 符卡作业簿 · SpellCardHomework

> ～ 抽符 · 退治 · 收卡 ～

<p align="center">
  <a href="https://github.com/Jerry9335/SpellCardHomework"><img src="https://img.shields.io/badge/github-12100E.svg?&amp;logo=github&amp;logoColor=white" alt="GitHub" /></a>
  <img src="https://img.shields.io/badge/windows-0078D6?logo=windows&amp;logoColor=white" alt="Windows 10 / 11" />
  <img src="https://img.shields.io/badge/Python-14354C.svg?logo=python&amp;logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/License-MIT-e8c46a.svg" alt="MIT License" />
  <img src="https://img.shields.io/badge/version-1.2.3-c8323c.svg" alt="v1.2.3" />
  <img src="https://img.shields.io/badge/Touhou-Project%20Fan%20Work-c8323c.svg" alt="Touhou Project fan work" />
  <img src="https://img.shields.io/badge/QQ-EB1923?logo=tencent-qq&amp;logoColor=white" alt="QQ" />
  <img src="https://img.shields.io/badge/Gmail-D14836?logo=gmail&amp;logoColor=white" alt="Gmail" />
  <br />
  <img src="https://count.getloli.com/@SpellCardHomework?theme=booru-lewd&amp;padding=7&amp;offset=0&amp;align=top&amp;scale=1&amp;pixelated=1&amp;darkmode=auto" alt="访问计数 / visitor counter" />
</p>

Windows 桌面小工具：**截屏识题 → 英文翻译 → AI 作答 → 全自动网页答题**。

[English](./README.en.md) · [打包说明](./installer/README.md) · [发码流程](./docs/author_licensing.md)

![主界面](docs/main.png?v=1.2.3-4)

![晨午宵主界面](docs/theme_main.png?v=1.2.3-4)

## 功能

- 🖼 **截屏识别（F8）**：全屏 / 窗口 / 框选，本地 Windows 读图 或视觉模型读题
- 🧮 **公式渲染**：LaTeX 自动转成 √、x²、≤、∑、矩阵等可读符号
- 🌐 **英文题翻译**：识别到英文题目自动翻译成中文
- 🤖 **AI 作答**：DeepSeek / OpenAI / 智谱 / 通义 / OpenRouter / 本地 Ollama 等兼容接口；答题模型与视觉模型可分开配置
- ⚡ **全自动网页答题**：通过 CDP 接管 Edge / Chrome，自动读题、填答案、交卷、翻页
  - 单选 / 多选 / 复选框
  - 填空（分数、根号、无穷等符号）
  - 下拉框（含 Pearson 的 xlFillinItem）
  - 多小问（Part 1 of N）逐问作答
  - 答错带提示重算，最多重试 2 次
- 💰 **香火钱账本**：每次调用的 tokens、耗时、费用估算，30 天柱状图，可导出 表格文件；新增「赛钱箱存银」
- 🔍 **赛钱箱存银**：账本与看板可清点 DeepSeek / OpenRouter / SiliconFlow 余额；本地模型不花赛钱
- 🔐 **一机一码**：Ed25519 签名，首次启动可试用 3 天
- 🌸 **东方 Project 风格界面**（AI 生成的二次创作立绘）
- 🧿 **系统托盘 + 悬浮窗**：主界面收起后缩成 88×88 小窗，悬停看实时状态与答案，六个快捷动作；托盘可随时恢复/看板/退出
- 🎬 **动态启动画面**：经典/晨午宵启动图底部金线进度 + 真实阶段文字；授权/首启交接，最短 1.5 秒后淡出。
- ❄️ **雪见**：12/1–次年2月末自动落雪，雪量 1–100，省电与授时保护；经典/晨午宵各有落雪画布。
- ⏰ **开机自启**：HKCU 登录项，登录后直达悬浮窗，不需要管理员权限
- 🔔 **自定义通知铃声**：12 条原创和风电子/神社铃，Toast 静音系统音，可按通知场景映射
- 📰 **号外提示**：启动时检查一次新版本，只提示、不自动下载；号外正文支持 Markdown 渲染
- ⚖️ **退治定则**：「残题必返 / 既行不返」二选一，默认既行不返；残题仍入账，不强行拉回
- 🪟 **晨午宵真薄幕**：正文真透明，0% 实色、60% 透出绘卷，文字保持不透明；滑块拖动只预览，点保存才生效
- ✿ **感谢同行**：顶栏「感谢同行」展示开发者、代码贡献者与神社访客，圆形头像墙无先后顺序
- 🏯 **境界看板**：默认两行符卡墙，绘卷 2×2、赛钱箱存银由咲夜守着，16 格刚好铺满不留空

## 截图

| 启动画面 | 下载窗口 |
| --- | --- |
| ![启动](docs/splash_123.png?v=1.2.3-6) | ![号外下载](docs/download_window_123.png?v=1.2.3-6) |

| 发现新版本 | 设置 |
| --- | --- |
| ![号外窗口](docs/update_dialog_123.png?v=1.2.3-6) | ![设置](docs/settings_123.png?v=1.2.3-6) |

| 悬浮窗胶囊 | 通知铃声设置 |
| --- | --- |
| ![悬浮窗胶囊](docs/float_capsule.png?v=1.2.3-4) | ![通知铃声](docs/settings_sounds.png?v=1.2.3-4) |

| 雪见 | 境界看板 |
| --- | --- |
| ![雪见](docs/snow_123.png?v=1.2.3-6) | ![境界看板](docs/dashboard.png?v=1.2.3-4) |

| 1.2.3 更新说明（2 页） | 香火钱账本 |
| --- | --- |
| ![更新说明](docs/update_notes_123.png?v=1.2.3-6) | ![香火钱账本](docs/usage.png?v=1.2.3-4) |

> 更多截图见官网 [功能页](https://jerry9335.github.io/SpellCardHomework/features.html)。

## 系统要求

- Windows 10 / 11（x64）
- 使用安装包：无需安装 Python
- 源码运行：Python 3.10+，依赖 `Pillow`
- 全自动答题：Edge 或 Chrome（推荐 Edge）

## 安装

### 方式一：安装包（推荐）

从 [Releases](../../releases) 下载：

| 文件 | 说明 |
| --- | --- |
| `SpellCardHomework-Setup-1.2.3.exe` | 常规安装包（Inno Setup） |

> SHA256（1.2.3 安装包）：`852C329277C66DADF72F278A32C4FF6782F6AEEFB648B258FD1D3E924CCD3164`

### 方式二：源码运行

```bash
git clone https://github.com/<your-name>/SpellCardHomework.git
cd SpellCardHomework
pip install pillow
python app.pyw
```

## 首次启动与授权

1. 首次启动会弹出「博麗神社 · 结界许可」
2. 可以点 **「先试用 3 天进入」** 直接试用
3. 试用到期后必须激活：
   - 复制窗口里的 **本机灵符**（机器码）
   - **点一下窗口里的邮箱即可复制**，发邮件给作者任一位
   - 收到 **许可咒文**（激活码）后粘贴，点「解开结界」
4. 激活码绑定机器码，换电脑或重装系统后需要重新申请

> 激活码格式：`XXXX-XXXX-XXXX-XXXX-XXXXXXXX-<签名>`，约 130 字符，整段复制粘贴即可。

## 设置项说明（东方话术对照）

| 界面上的词 | 实际含义 |
| --- | --- |
| 结界来源 | 模型平台（DeepSeek / OpenAI / 智谱 / 通义…） |
| 术式坐标 | 接口地址（接口地址） |
| 通行密钥 | 接口密钥（DPAPI 加密保存在本机） |
| 退治式神 | 答题用的模型 |
| 读图式神 / 读图坐标 / 读图密钥 | 识图用的视觉模型 / 接口 / Key |
| 灵力强度 | 推理强度（越高越慢、越稳） |
| 读符方式 | 读图 方式（自动 / 视觉 / 本地） |
| 附加咒文 | 参数格式 自定义参数 |
| 香火钱 | API 余额查询 |
| 抽符方式 | 屏幕抓取方式 |
| 结界遮蔽 | 截图时本窗口自动让位 |
| 自动监视 | 自动监听间隔 / 静置 / 阈值 |
| 剪贴符纸 | 剪贴板自动识别（Win+Shift+S） |
| 结界范围 | 自动监听只扫浏览器前台 |
| 结界入口 | 网页调试端口 / 启动答题浏览器 |
| 入口坐标 | 点「张开结界」时打开的网址 |
| 神社登记 | 授权状态与机器码 |

## 香火钱账本

- 每次调用自动记录：模型、输入/输出 tokens、耗时、估算费用
- 数据保存在 `%APPDATA%\SpellCardHomework\usage.jsonl`
- 账本界面可看今日/累计、30 天柱状图、每个模型的消耗、最近调用明细
- 支持导出 表格文件
- 费用为**估算值**，单价表在 `modules/usage.py` 的 `PRICES`，实际以平台账单为准

## 自动答题诊断

- 每轮「退治」会往 `%APPDATA%\SpellCardHomework\diagnostics\automation.jsonl` 追加记录：`run_id`、题号/小问、阶段、耗时、错误码和结果。
- 只记录状态，不记录题目原文、答案、API Key 或 Cookie；文件超过 5 MB 自动轮转为 `.1`。
- 汇总查看：`python tools\auto_report.py --last 10`；E2E 口径是「正确 /（正确 + 错误 + 待人工 + 跳过）」，不会只看答过的题。

## 从源码构建

```bat
:: 1. 打包独立程序（含版本信息与图标）
python -m PyInstaller --noconfirm --clean --windowed --name "SpellCardHomework" ^
  --icon "assets/icon.ico" --version-file "installer/version_info.txt" ^
  --add-data "assets;assets" --add-data "tools/ocr_ps.ps1;tools" ^
  --add-data "启动答题浏览器.bat;." app.pyw

:: 2. exe 安装包（Inno Setup 7）
"D:\Program Files\Inno Setup 7\ISCC.exe" installer\SpellCardHomework.iss

:: 3. MSIX（可选，本地构建，不随 Release 发布）
powershell -ExecutionPolicy Bypass -File installer\build_msix.ps1
```

## 目录结构

```
app.pyw                主程序（Tkinter 界面 + 各条流水线）
modules/               截图、读图、AI、网页 CDP、授权、用量、提示词
assets/                界面图片、角色立绘、图标
tools/                 开发与测试脚本
installer/             Inno Setup 脚本、MSIX 清单、版本信息
docs/                  截图与文档
```

## 更新日志

> 这里列出实际发布到 GitHub / Gitee Releases 的版本；1.2.3 安装包已构建，Release 稍后发布。

### v1.2.3（2026-12-13，金线启程）

- **动态启动画面**：经典与晨午宵启动图底部加入金线进度条；唤醒符卡簿、读取配置、校验授权、铺开绘卷、搭建神社主界面等真实阶段会写在画面上。
- **真实阶段**：主界面构建时进度停在本阶段、文字先落屏，不伪造 100%；最短 1.5 秒，完成后 220ms 淡出。
- **授权/首启交接**：授权或首次契约时淡出交给授权窗，不把流程算成完成；点击/按键只提前开始真实阶段。
- **更新说明 2 页**：只保留当前 1.2.3——金线启程、雪见；1.2.2 的 3 页不再进入更新绘卷，只留 README 与 `docs/release_notes_*.md`。新手引导仍是 6 站，只在现有站点补内容。
- **雪见**：12 月 1 日到次年 2 月末自动落雪；非冬季封印，雪量 1–100；前台 60fps、后台 25fps、12 个旋转相位；支持雪见省电与 Windows 省电联动。
- **升级设置保留修复**：1.2.3 安装器会在旧卸载器执行前备份 `%APPDATA%\SpellCardHomework` 与 `%LOCALAPPDATA%\SpellCardHomework`，安装后还原；升级不再重置设置/授权，新卸载器默认保留数据。
- **版本与版权**：程序、安装包、经典启动图、文件版本统一为 1.2.3；版权年份更新为 2025-2026。
- **安装包**：`SpellCardHomework-Setup-1.2.3.exe`，SHA256 见「安装」一节。
- **完整说明**：[docs/release_notes_v1.2.3.md](docs/release_notes_v1.2.3.md)。

### v1.2.2（2026-12-07，桌面热修 / 真薄幕）

- **正文真透明**：晨午宵三块面板的正文改为分层玻璃；0% 实色，60% 能直接透出绘卷背景，文字仍然不透明、可读。
- **只预览不保存**：设置里的透明度、滑块和其他改动都只在点「记入卷宗」时保存；不保存关闭会恢复原值。
- **剩余余额并排**：香火钱账本把「剩余余额」放进今日香火/所选区间/累计香火/累计抽符同一排，成为第五张统计卡。
- **清点入口**：`清点赛钱箱` 按钮移到筛选行右侧；清点结果直接更新在余额卡里。
- **文文头像圆形**：更新说明里的射命丸文头像改为圆形，只修她这一张，和其他角色的圆头像保持一致。
- **GitHub 优先**：自动更新先问 GitHub，10 秒无响应或失败才切 Gitee；GitHub 成功就直接采用，不再比较两边版本号。
- **1.2.2 版 3 页**：当时的更新说明只展示 1.2.2，按“真薄幕/账本/规则”拆成 3 页；旧内容只留在 docs/release_notes_*.md。
- **感谢同行**：新增「感谢同行」小窗：三位开发者一排、代码贡献者靠左单列、神社访客随机头像墙。
- **看板两行**：默认 8 列 × 2 行，绘卷 2×2，赛钱箱存银头像改为咲夜，整体无空位。
- **剪贴板默认收起**：新安装与老用户升级后默认不勾选剪贴板监听；迁移只做一次，之后用户手动勾选会正常保存。
- **退治定则互斥**：「残题必返 / 既行不返」二选一，默认「既行不返」；残题只入账，不再强行把用户拉回未答题。
- **赛钱箱存银**：香火钱账本和境界看板加入 API 账户余额；首批支持 DeepSeek / OpenRouter / SiliconFlow，本地模型显示「本机式神不花赛钱」。
- **号外 Markdown**：更新弹窗支持标题、列表、粗体、行内代码、代码块和链接；链接可点击。
- **渲染修复**：晨午宵面板不再逐控件使用 WS_EX_LAYERED；鼠标不必晃一下才显示。
- **勾选符号**：设置与主界面开关统一为金色「√」，不再出现容易误解的「×」。
- **版本标记**：程序、安装包、经典启动图、文件版本/ MSIX 和说明统一为 1.2.2；自动答题逻辑不变。

### v1.2.1（2026-12-06，授权热修）

- **修复重启/升级后授权丢失**：旧机器码把单块网卡 MAC（`uuid.getnode()`）算进指纹，重启后网卡枚举顺序变化、虚拟网卡或随机 MAC 都会让同一台电脑算出不同机器码，旧激活码因此被误判「不是本机」。
- **新指纹稳定化**：新授权只绑定 Windows MachineGuid + C 盘卷序列号，不再受网卡/网络状态影响。
- **旧授权自动恢复**：验签时额外尝试本机所有网卡 MAC 候选；旧激活码命中后自动恢复 licensed，无需重新申请激活码。
- **DPAPI 加密迁移**：旧码首次命中后写入 Windows DPAPI 加密的本机记录；以后即使旧网卡消失或 MAC 再次变化，仍能恢复授权，复制到别的电脑则解不开。
- **版本标记**：程序、安装包、经典启动图、文件版本/ MSIX 统一为 1.2.1；自动答题逻辑无改动。
- **覆盖升级**：1.2.1 覆盖安装保留已激活授权和旧设置。

### v1.2.0（2026-12-06，正式版）

- **系统托盘 + 悬浮窗**：主界面 X/最小化后缩成 88×88 小窗；左键/双击恢复，拖动记位置；悬停展开实时胶囊，显示今日抽符/香火钱/残党、退治进度、当前模型与答案简洁版。
- **浮窗六动作**：张开/关闭结界、开始/停止退治、收工、设置、看板、回主界面；前五项可在主界面隐藏时直接执行。
- **系统托盘**：左键/双击恢复；右键菜单可恢复/看板/退出；Explorer 重启后自动重新挂上。
- **开机自启**：HKCU 登录项，默认开启；登录后直接缩到悬浮窗；设置 → 绘卷外观可关闭。
- **自定义 Toast 铃声**：12 条原创和风电子/神社铃；Toast 静音系统默认音，改播 WAV；文件缺失/播放失败才退回系统音；设置里可开关和试听。
- **面板与看板**：摘录/翻译面板可独立隐藏并按可见顺序编号；境界看板方形符卡格自动排 4~8 列，右键改大小/跨格、拖动换位、布局保存。
- **更新渠道**：默认「自动（Gitee 优先）」，旧 GitHub 单渠道一次性迁移；覆盖升级保留已完成状态，更新说明每版首次打开展示一次。
- **版本标记**：程序、安装包、经典启动图、文件版本/ MSIX 和说明统一为 1.2.0；自动答题逻辑不变，旧设置保留。
- **升级保留授权**：覆盖升级不会继承「清除本机授权」任务，静默更新显式 `/TASKS=""`；手动安装器以原始用户启动程序。先卸载旧版再装新版时，卸载仍会按设计清授权。

### v1.1.7-hotfix（2026-11-28，热修复）

- **升级不再重走契约/引路**：安装器只在旧 exe 不存在时写一次性 `onboarding_request.json`；覆盖升级保留已完成状态。
- **试用防重置**：试用到期后卸载重装不再发放新试用。
- **配置持久化修复**：`onboarding_reinstall`、`onboarding_tour_skipped`、`whats_new_seen_version` 加入配置白名单。
- **更新界面恢复**：让文文去取 / 打开号外页 / 晚点再说 / 封笔到…，以及每次启动检查和小时级定时检查。
- **Q4/Q5 修复**：带图题在文字模型空答时也走视觉截图兜底；选择后填空会刷新小问、重选被重绘冲掉的选项，并显式提交字段变化，避免填了却不 Check。

### v1.1.7（2026-11-28，正式版）

- **自动答题修复**：多小问全部做完才离开当前题目；失败停在原题；第 2 小问起补全整题条件；要求不化简时保留原分数；∞ 改走公式调色板；多路截断时追加单路非流式兜底；B6-Chapter 11.1 实测 20/20、作业得分 100%
- **设置中心**：重构为「博麗神社 · 境界設定」六分区，东方名 + 白话副标题，保存失败提示与字段校验
- **主窗口 / 账本**：主窗口放大为宽长方形；香火钱账本支持筛选、排序、详情、导出、柱状/折线切换与走势动画；文文号外状态头像修正为 `aya`
- **首次安装 / 单实例**：全屏契约与引导、单实例聚焦、3 天试用；授权窗口不再因“先回人间”误退出
- **升级不重弹引导**：安装器只在旧 exe 不存在（新装/卸载重装）时写一次性重装标记；覆盖升级保留已完成状态，不再靠安装目录 ctime 猜重装
- **更新说明**：新装/重装在契约与引导完成后展示当前版本说明；重装会清空旧的已读标记
- **更新检查**：首次启动不检查，之后每次启动自动检查；运行期间默认每 1 小时再查一次；有新版本、无新版本都会 Toast；更新弹窗恢复「让文文去取 / 打开号外页 / 晚点再说 / 封笔到…」，并恢复自动打听、间隔、封笔与最多分片设置
- **授权与密钥安全**：契约页不回显旧 API Key，可「清除已存」；卸载清理本机配置、密钥、账本与日志

### v1.0.6-rc.04（2026-11-24，预览版）

- **更新机制调整**：首次安装 / 首次启动不再检查更新；之后每次启动只检查一次
- **只提示，不自动装**：发现新版本弹窗，只提供「前往下载页」「复制链接」「稍后再说」
- **稍后再说**：关闭弹窗后不会记住跳过，下次启动继续提示
- **设置简化**：移除更新间隔、自动检查开关、封笔与下载线程设置
- **首启体验修复**：契约窗口不再被主界面遮挡；展开更多提供商可滚动，底部按钮不会被挤出窗口
- **资源与字体修复**：头像资源与非安装目录启动、标题字体、第三位作者头像统一
- **重装修复**：卸载后重装会通过安装目录锚点识别，并重新进入结界契约与新手引导（接口密钥/模型/账本保留）
- **版本标记**：程序、安装器、启动图与说明统一为 v1.0.6-rc.04

### v1.0.6-Beta（2026-11-23，预览版）

- **全自动更稳**：字段级快照、Dojo 判分状态、唯一 Check 校验、跳过入账、“未检查就离开”警告处理
- **多路求解**：3 路独立作答 + 投票 + 分歧追加 + 交叉审核 + 本地代入验算 + R1 复核
- **选项匹配**：支持 `B`、`B. 90%`、完整选项文本；歧义/重复选项拒绝瞎点
- **公式与矩阵**：公式调色板支持 More 第二页，矩阵/向量/分段模板可自动插入并校验
- **启动与结界**：取消开程序自动退治；必须手动点「开始退治」；结界/退治状态都有 Toast
- **修复**：`Incorrect` 误判、跳过题反复回补、手动收工误报、填空不足仍交卷、`CHOICE B` 等格式解析、预发布版本比较、试用记录无限重领、账本字体崩溃、窗口最小化关闭自动监视
- **版本标记**：这是 v1.0.6 的 Beta 预览版，后续正式版本为 v1.1.7

### v1.0.5（2026-11-22，正式版）

- **真半透明界面**：全窗口背景图 + 半透明面板，标题不再使用大面积黑色遮罩
- **号外取件**：多线程下载安装包，支持 1–32 线程、暂停/继续、断点续传
- **SHA256 校验**：下载后自动校验；不匹配或缺失时不自动安装
- **自动覆盖安装**：校验通过后静默安装，并提示现在重开或稍后自己开
- **下载完成窗口**：支持把安装包拖到桌面 / 文件夹，另有选择目录兜底
- **版本更新**：程序、安装包、启动图、文件版本统一为 v1.0.5

### v1.0.1（2026-11-20，正式版）

- **授权升级**：激活码改为 Ed25519 非对称签名，程序里只放公钥，源码公开也无法伪造
- **首次启动**：先弹「博麗神社 · 结界许可」，可选「先试用 5 天」或输入激活码
- **启动日志**：每次启动把 `access=licensed/trial/fresh/expired` 写进 `%APPDATA%\SpellCardHomework\boot.log`
- **双保险**：显示主界面前再校验一次授权，没有许可/试用直接退出
- **卸载清理**：卸载时清除 `license.json`、`trial.json`、本地试用备份和注册表记录（保留设置与接口密钥）
- **安装包**：新增《最终用户许可协议》页；新增可选任务「清除本机授权与试用记录」
- **界面修复**：设置窗口可滚动、底部按钮固定；关于程序 / 关于作者按内容自适应大小
- **窗口规范化**：安装版 exe 带有「符卡作业簿」文件描述和灵梦图标；启动图版本号同步为 v1.0.1

## 常见问题

**Q：升级/重装后设置和授权还在吗？**
1.2.3 起安装器会先备份 `%APPDATA%\SpellCardHomework` 和 `%LOCALAPPDATA%\SpellCardHomework`，安装后自动还原；覆盖升级保留设置与授权。1.2.3 新卸载器默认保留数据；需要彻底清除时，使用安装器的「清除本机授权与试用记录」任务，或手动删除：

```powershell
Remove-Item "$env:APPDATA\SpellCardHomework\license.json","$env:APPDATA\SpellCardHomework\trial.json" -Force -ErrorAction SilentlyContinue
Remove-Item "$env:LOCALAPPDATA\SpellCardHomework\.spellcard_trial" -Force -ErrorAction SilentlyContinue
Remove-ItemProperty "HKCU:\Software\Shinichi\SpellCardHomework" -Name trial -ErrorAction SilentlyContinue
```

**Q：首次启动直接进了主界面？**
先确认「关于程序」里版本是 **v1.2.3**，再看 `%APPDATA%\SpellCardHomework\boot.log` 里的 `access=` 记录。

**Q：激活码太长？**
v1.2.3 的激活码约 130 字符，整段复制粘贴即可。

## 开源协议与素材说明

- **代码**：MIT，详见 [LICENSE](./LICENSE)
- **图片素材**：不在 MIT 授权范围内
  - 角色立绘、启动图、横幅、图标为 **AI 生成的东方 Project 二次创作**
  - 东方 Project 角色版权归 **ZUN / 上海爱丽丝幻乐团** 所有
  - 本项目为**非商业同人作品**，与官方无关
  - 请勿将素材用于商业用途；转载/二次使用请注明出处

## 免责声明

本项目仅供学习与个人使用。使用者需自行遵守所在学校、考试平台及当地法律法规的要求；因使用本工具产生的任何后果由使用者自行承担。

## 联系

- **Shinichi**（主开发）— 程序主体 / 截屏识别 / 全自动化 · 1651452812@qq.com
- **Fastrof**（副开发）— 界面美术 / 测试 / 素材整理 · 3530209532@qq.com
- **会哈气の祥**（开发组成员）— 公式调色板 / 矩阵输入 / Bug 修复 · https://github.com/lic402514-gif

## Star History

> **退治辛苦了！往赛钱箱里投一枚 ⭐，灵梦下次退治会更快。**
>
> [去 GitHub 往赛钱箱投一枚 ⭐](https://github.com/Jerry9335/SpellCardHomework/stargazers)

<a href="https://www.star-history.com/?repos=jerry9335%2Fspellcardhomework&type=date&legend=top-left">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=jerry9335/spellcardhomework&type=date&theme=dark&legend=top-left" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=jerry9335/spellcardhomework&type=date&legend=top-left" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=jerry9335/spellcardhomework&type=date&legend=top-left" />
 </picture>
</a>
