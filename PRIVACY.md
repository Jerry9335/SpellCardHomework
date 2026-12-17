# 符卡 Codex 隐私政策 / SpellCard Codex Privacy Policy

**适用版本 / Applies to**：符卡 Codex 2.0（含符卡作业簿 1.2.3、符卡单词簿 0.2.0）及其安装器、官网  
**生效日期 / Effective**：2026-12-17  
**软件 / Software**：符卡 Codex（SpellCard Codex），原仓库名 SpellCardHomework  
**开发者 / Authors**：Shinichi, Fastrof & 会哈气の祥

> **一句话版本：** 符卡 Codex 以本地运行为主，没有账号系统、广告、统计或崩溃上报，也不会把配置、账本、授权、题库或学习进度自动传给作者。只有你使用模型、网页模式、程序检查更新，或主动打开外部链接/发邮件时，才会发生下列网络通信。
>
> **In one sentence:** SpellCard Codex runs primarily on your computer. There is no account system, advertising, analytics or crash-reporting SDK, and your settings, ledgers, licence records, question data or study progress are not automatically sent to the authors. Network traffic occurs only when you use a model provider, a web mode, update checks, or open external links / send email.

---

## 中文版

### 1. 适用范围

本政策适用于 Windows 桌面套件「符卡 Codex」及其三套可执行程序（Codex 主程序、符卡作业簿、符卡单词簿）、安装器、更新助手与静态官网。它**不适用于**你通过浏览器或模型接口访问的第三方服务（GitHub、Gitee、模型服务商、学校/作业平台等），这些服务由各自运营方依其隐私政策处理。平台账号、课程与提交内容的规则由平台和你所在机构决定。

### 2. 我们不收集什么

- 不要求注册符卡 Codex 账号，不出售、出租或向广告商提供数据；
- 不集成统计、埋点、广告、崩溃分析或“用户体验改进”上传 SDK；
- 不在后台把题目、答案、截图、单词学习记录、账本、日志或授权文件发给作者；
- 不读取或导出你日常浏览器的 Cookie；网页模式使用独立浏览器资料目录，登录由你在该窗口完成；
- 不保存学习平台密码。只有在权限允许时，程序才在本机通过浏览器自动化读取/操作目标页面。

作者只会在你**主动**发来机器码、日志、截图、邮件或 Issue 时看到你发送的内容。

### 3. 本地保存的数据

全部位于当前 Windows 用户目录，其他本机账户通常不可读（管理员或同一登录会话可能访问）：

| 位置 | 内容 | 用途 |
| --- | --- | --- |
| `%APPDATA%\SpellCardCodex\codex.json` | 大厅、小窗、后台提醒、主题、更新渠道与状态、两册书启用/后台选项等 | Codex 设置 |
| `%LOCALAPPDATA%\SpellCardCodex\` | 运行时标记、心跳、安装/恢复标记、更新安装脚本与日志等 | 生命周期、托盘协调与排查 |
| `%APPDATA%\SpellCardHomework\` | `config.json`（含 DPAPI 加密的 API Key）、`license.json`、`trial.json`、`trial_seed`、`usage.jsonl`、`review.json`、`boot.log`、`auto.log`、`responses.json`（若开启保存）、`chaoxing_progress.json` 等 | 作业簿设置、授权/试用、账本、待人工清单、诊断、最近答题数量摘要 |
| `%LOCALAPPDATA%\SpellCardHomework\` | 试用/心跳标记、`updates\` 下载缓存、`browser-profile-pearson`、`browser-profile-chaoxing` 等 | 试用、更新、独立网页会话 |
| `%APPDATA%\SpellCardLexicon\` | `config.json`、`progress.db` 及提醒状态等 | 单词簿设置、学习进度、提醒调度 |
| Windows 注册表 `HKCU\Software\Shinichi\SpellCardHomework*` 等 | 试用标记、已用试用记录、旧版设置兼容项 | 防止重置试用、升级兼容 |
| Windows 通知/自启/快捷方式 | HKCU Run 启动项、开始菜单/桌面快捷方式、通知发送记录 | 按你的设置启动与提醒 |
| `%TEMP%` 与 `%LocalAppData%\Temp` | OCR、公式渲染、截图处理、安装/更新临时文件 | 本地处理，可能残留到系统清理 |

补充：

- **API Key**：保存时以 Windows DPAPI 加密，绑定当前 Windows 用户；不保存时不会落盘。能登录同一 Windows 账户的人仍可能通过程序或系统工具解密，请保护系统账户。
- **截屏、麦克风与剪贴板**：截图只在快捷键/按钮触发或开启自动监视时发生；剪贴板图片监听默认关闭。通知音效由本机音频输出，不录音。
- **网页资料目录**：独立 Edge/Chrome profile 中的 Cookie、缓存、登录状态由浏览器管理并保存在本机；但本程序不读取你日常浏览器的 Cookie，也不上传独立资料目录的 Cookie。若你在该独立窗口登录其他网站，数据仍受该网站规则约束。
- **Windows 显示名**：可用于本地问候；若显示名出现在发送给模型的截图中，会随图发送。
- **授权/机器码**：机器码在本机由 Windows 标识生成并只在本机显示/验签，程序不自动上传；你主动把机器码发给作者换码时作者才会收到。
- **本地日志/账本**：可能包含模型名、时间、token、耗时、估算费用、题目标识或错误文本。发送日志给作者前请自行查看并遮盖敏感内容。

### 4. 何时联网、发送什么

#### 4.1 你配置的模型服务（作答、读图、翻译、单词释义等）

只有你触发相关功能时，程序才向你选择的模型接口发送完成任务所必需的内容：题目/截图/OCR 文本、对话上下文、翻译目标、提示词，以及该服务的 API Key。服务商可能记录请求；是否用于训练、保存多久由服务商政策和你的账户设置决定。本地 Ollama/LM Studio 等不离开本机，除非你把它配置到远程主机。**不要向不可信的模型服务发送隐私或机密材料。**

刷新模型列表或查询余额时只向同一服务发送 API Key 和必要请求，不发送题目、截图或学习内容。

#### 4.2 更新检查、下载与安装

Codex 默认每小时自动检查一次，也可手动检查。程序访问你配置的渠道：默认优先 GitHub Releases API（`Jerry9335/SpellCardHomework`）；若配置或保留了旧版 Gitee 回退，也可能查询 Gitee Releases API（`jerry6663/SpellCardHomework`）；使用自定义清单时访问该 HTTPS 地址。**自 Codex 2.0 起，Gitee 仓库停更于旧的符卡作业簿 1.2.3，不再提供 Codex 新版本或安装包；Codex 的持续发布与下载渠道只有 GitHub Releases。** 对此给 Gitee 用户带来的不便，我们深表歉意。请求会向相应托管方发送常规网络信息（IP、User-Agent、时间、请求路径），**不会附带题目、答案、截图、API Key、授权文件、账本或学习进度**。

你确认后会下载安装包到本机并校验 SHA256；校验失败的包不会被执行。安装和卸载由 Inno Setup 安装器在本机进行。GitHub/Gitee 访问日志由各自运营方管理。

#### 4.3 网页自动答题与平台交互

当你启动 Pearson、超星或其他受支持的网页模式时，程序通过独立浏览器访问目标页面，在本机读取题面、还原页面显示字形、把模型生成的答案填回并操作提交/翻页。目标平台会收到你提交的答案、表单操作和正常浏览器请求，这些由平台及其隐私政策处理。发送给模型的题面可能包括题干、选项、材料、图片、平台用户名等；请只在你被允许、且遵守学校/平台规则的范围内使用。程序不提供绕过验证码、监考或违反平台规则的能力；遇到验证、考试或未知页面会按设计停手或由你处理。

#### 4.4 授权与试用

授权验签离线完成。你主动向作者提供机器码以换取激活码时，作者会收到你发送的机器码和联系方式；激活码、授权记录只保存在本机。

#### 4.5 官网、外链与邮件

点击 GitHub、Gitee、Releases、作者邮箱等链接会在浏览器/邮件客户端打开第三方站点。第三方收到常规访问信息；本软件不会把本地配置或密钥传给它们。你发邮件或提交 Issue 时，作者会看到你主动提供的内容；Issue 在平台上公开可见，请勿贴 API Key、Cookie、激活码或隐私截图。

### 5. 项目官网

官网（GitHub Pages：<https://jerry9335.github.io/SpellCardHomework/>；仓库 `docs/` 为同一静态站）就本站代码而言：

- 无账号、无评论、无表单提交、无广告、无第三方分析/统计脚本、无 Cookie、无 localStorage，不收集访客个人信息；
- 只可能在当前标签页 `sessionStorage` 保存背景音乐开关/曲目状态，关闭标签即清除，不发给作者或第三方；
- 样式、脚本、图片、音频均由本站提供，不加载第三方字体、统计或广告；不主动发起跨站 `fetch`；
- 点击下载/仓库/邮件链接会进入 GitHub、Gitee 或邮件客户端；这些第三方按其政策处理访问数据；
- GitHub Pages / Gitee Pages 托管方可能按其隐私政策处理基础设施访问日志；本站没有访客统计后台，作者不可读取访客个体记录。

### 6. 第三方

你选择的模型服务商、GitHub/Gitee、你的浏览器与 Windows OCR/通知组件、你使用的目标答题或学习平台、以及你主动打开的外部网站，均独立处理数据。请只选择你信任的服务商并阅读其隐私政策。

### 7. 保留、导出与删除

本地数据默认一直保留到你主动清理：

1. 从托盘/小窗完全退出 Codex，并确认两册书已退出；
2. 分别删除 `%APPDATA%\SpellCardCodex`、`%LOCALAPPDATA%\SpellCardCodex`、`%APPDATA%\SpellCardHomework`、`%LOCALAPPDATA%\SpellCardHomework`、`%APPDATA%\SpellCardLexicon`；
3. 如要清除试用/旧版记录，检查并删除 `HKCU\Software\Shinichi\SpellCardHomework`、`HKCU\Software\Shinichi\SpellCardHomeworkTrial` 等作者创建项（不要删除其他软件或系统项）；
4. 在 Windows“设置 → 应用 → 启动”或任务管理器启动项中移除不再需要的 Codex 自启项；
5. 清理 `%TEMP%` 中的 `aiquiz_ocr_*`、`sch_mathimg_*` 等临时文件；浏览器独立 profile 可在关闭浏览器后删除；
6. 在模型服务商/平台账户中申请删除其保存的数据；本软件无法替你删除服务商或平台侧数据。

安装器升级前会备份用户数据并在安装后恢复；卸载默认保留用户数据，只有明确勾选清理才删除。删除后不可恢复；需要保留账本/进度请先自行导出备份。旧版（1.2.2 及更早）安装器可能未提供同等保护，升级前请自行备份。

### 8. 安全

- API Key 使用 Windows DPAPI 加密并绑定当前用户；
- 更新清单要求 SHA256，安装包校验失败不执行；仅信任你配置的发布渠道；
- 自动网页模式使用独立 profile 和本机调试端口，请勿在运行期间把调试端口暴露到公网；
- 网页题面、截图可能被发送到你选择的模型服务商；请避免发送敏感信息。

没有任何方法保证绝对安全。模型服务商、平台、GitHub/Gitee 与浏览器各自的安全性由运营方负责。请保持 Windows 更新、使用强账户保护，不分享 API Key、激活码或包含登录态的截图。

### 9. 未成年人

本套件不是面向 14 岁以下儿童的社交或内容平台。未成年人应在监护人指导和同意下使用；监护人应了解模型调用会发送题面/截图、网页模式会操作学习平台，并遵守学校与当地法律。请勿用本软件规避考试、监考或学校规定。

### 10. 政策变更

本政策随功能变化更新，最新版本发布于仓库 `PRIVACY.md`；重大变化会在 README 或更新说明中提示。新版本生效后继续使用即表示你知悉更新后的政策；若不同意，请停止使用并删除本地数据。

### 11. 联系

通过仓库 Issues 联系作者（请勿公开敏感信息）：  
GitHub：<https://github.com/Jerry9335/SpellCardHomework/issues>  
Gitee 旧版仓库（停更于符卡作业簿 1.2.3，作为历史归档；不保证继续处理 Issues）：<https://gitee.com/jerry6663/SpellCardHomework>
或使用仓库历史/EULA 中公开的作者邮箱。仅在涉及隐私或安全、不宜公开时私信；一般问题优先 Issue。

---

## English Version

### 1. Scope

This policy covers the Windows desktop suite **SpellCard Codex**, its three executables (Codex shell, SpellCard Homework, SpellCard Lexicon), installer, update helper and static website. It does **not** cover third-party services you reach through a browser or model API — GitHub, Gitee, model providers, schools or course platforms. Those are governed by their own policies. Platform account, course and submission rules are set by the platform and your institution.

### 2. What we do not collect

- No SpellCard Codex account is required. We do not sell, rent or share data with advertisers.
- No analytics, tracking, advertising, crash-reporting or “usage improvement” upload SDK is bundled.
- Questions, answers, screenshots, vocabulary progress, ledgers, logs and licence files are not sent to the authors in the background.
- We do not read or export cookies from your everyday browser. Web modes use an isolated browser profile where you sign in yourself.
- Platform passwords are not stored. Page reading and interaction happen locally through browser automation only where the app has permission to operate on the page.

Authors see only what you voluntarily send them by machine code, log, screenshot, email or issue.

### 3. Data stored locally

All under the current Windows user's profile; other local accounts normally cannot read it (administrators or the same signed-in session may):

| Location | Contents | Purpose |
| --- | --- | --- |
| `%APPDATA%\SpellCardCodex\codex.json` | Hall, capsule, background reminders, theme, update channel/state, book enablement/background options | Codex settings |
| `%LOCALAPPDATA%\SpellCardCodex\` | runtime markers, heartbeat, install/restore markers, update helper script/logs | lifecycle, tray coordination, diagnostics |
| `%APPDATA%\SpellCardHomework\` | `config.json` (DPAPI-encrypted API keys), `license.json`, `trial.json`, `trial_seed`, `usage.jsonl`, `review.json`, `boot.log`, `auto.log`, optional `responses.json`, `chaoxing_progress.json` | Homework settings, licence/trial, ledger, manual-review list, diagnostics, recent answered-count summary |
| `%LOCALAPPDATA%\SpellCardHomework\` | trial/heartbeat markers, `updates\` cache, `browser-profile-pearson`, `browser-profile-chaoxing` | trial, updates, isolated web sessions |
| `%APPDATA%\SpellCardLexicon\` | `config.json`, `progress.db`, reminder state | Lexicon settings, progress, reminder schedule |
| Registry `HKCU\Software\Shinichi\SpellCardHomework*` and similar | trial/reset markers, legacy compatibility values | trial integrity, upgrade compatibility |
| Windows notifications / autostart / shortcuts | HKCU Run entry, Start Menu/Desktop shortcuts, notification history | launch and reminders you enable |
| `%TEMP%` / `%LocalAppData%\Temp` | OCR, formula, screenshot and update temporary files | local processing; may remain until system cleanup |

Notes:

- **API keys** are encrypted with Windows DPAPI bound to the current user; keys are not written if you disable saving. Anyone able to sign in as the same Windows user may still decrypt them through the app or OS tools — protect your account.
- **Screenshots, microphone and clipboard**: screenshots happen only when triggered or when auto-watch is on; clipboard-image watch is off by default. Notification sounds play locally and are not recorded.
- **Browser profiles**: cookies, cache and login state in the isolated Edge/Chrome profiles are managed by the browser locally. The app does not read your daily-browser cookies or upload the isolated profile's cookies. Sites you sign into there remain governed by their own rules.
- **Windows display name** may be used for local greetings; if it appears in a screenshot sent to a model, it travels with that screenshot.
- **Licence/machine code** is derived locally and verified locally. It is never uploaded automatically; authors receive it only if you send it to request a code.
- **Local logs/ledgers** may contain model names, timestamps, tokens, duration, estimated cost, question identifiers or error text. Review and redact before sharing.

### 4. Network activity and data sent

#### 4.1 Your model provider (answers, vision, translation, definitions)

Only when you use a feature does the app send your chosen endpoint what is needed: question text, images/OCR, conversation context, translation target, prompts and that provider's API key. Providers may log requests; retention and training use depend on their policy and your account settings. Local Ollama/LM Studio stays on this computer unless you point it at a remote host. **Do not send confidential material to untrusted providers.**

Listing models or checking balance sends only the API key and necessary request, not questions or screenshots.

#### 4.2 Update checks, downloads and installation

Codex checks hourly by default and on demand. It prefers the configured GitHub Releases API (`Jerry9335/SpellCardHomework`); a configuration or legacy fallback may also query the Gitee Releases API (`jerry6663/SpellCardHomework`); a custom manifest contacts that HTTPS URL. **From Codex 2.0 onward the Gitee repository is frozen at the old SpellCard Homework 1.2.3 and no longer carries new Codex versions or installers; GitHub Releases is the only continuously maintained release and download channel.** We sincerely apologise for the inconvenience to Gitee users. Requests disclose ordinary network metadata (IP, User-Agent, time, path) to the host. They do **not** include questions, answers, screenshots, API keys, licence files, ledgers or study progress.

After you confirm, the installer is downloaded locally and checked against SHA256; a mismatching file is not executed. Installation/uninstallation runs locally through Inno Setup. Access logs at GitHub/Gitee are controlled by those providers.

#### 4.3 Web automation and platform interaction

When you start Pearson, Chaoxing or another supported web mode, an isolated browser opens the target page. Locally the app reads questions, resolves displayed font glyphs, fills model-generated answers and clicks submit/next. The target platform receives submitted answers, form interactions and ordinary browser requests under its own policy. Prompts sent to a model may include question stems, options, passages, images or platform usernames. Use only where you are permitted and in accordance with school/platform rules. The app does not bypass CAPTCHA, proctoring or platform rules; verification, exams or unknown pages stop or wait for you as designed.

#### 4.4 Licence and trial

Verification is offline. If you send authors your machine code to request an activation code, they receive that code and your contact details. Activation and licence records stay local.

#### 4.5 Website, external links and email

GitHub, Gitee, Releases and mail links open third-party sites/clients that receive ordinary request metadata; the app sends them none of your local configuration or keys. Emails and issues you send are seen by authors; issues are public, so never post API keys, cookies, activation codes or private screenshots there.

### 5. Project website

The website (GitHub Pages: <https://jerry9335.github.io/SpellCardHomework/>; the repository `docs/` folder is the same static site), as to site code:

- No accounts, comments, forms, ads, third-party analytics/tracking scripts, cookies or localStorage; visitor personal information is not collected.
- Only the current tab's `sessionStorage` may remember background-music on/off or track state; it disappears when the tab closes and is not sent anywhere.
- CSS, scripts, images and audio are served from this site; no third-party fonts, analytics or ads and no cross-site `fetch`.
- Download/repository/email links lead to GitHub, Gitee or a mail client, whose operators process access according to their policies.
- GitHub Pages / Gitee Pages hosting providers may process infrastructure access logs under their policies. The site has no visitor analytics dashboard and authors cannot read individual visitor records.

### 6. Third parties

Your chosen model providers, GitHub/Gitee, your browser, Windows OCR/notification components, target learning platforms and external sites you open process data independently. Choose providers you trust and read their policies.

### 7. Retention, export and deletion

Local data is retained until you delete it:

1. Fully exit Codex from the tray/capsule and confirm both books have exited.
2. Delete `%APPDATA%\SpellCardCodex`, `%LOCALAPPDATA%\SpellCardCodex`, `%APPDATA%\SpellCardHomework`, `%LOCALAPPDATA%\SpellCardHomework` and `%APPDATA%\SpellCardLexicon`.
3. To clear trial/legacy records, review and remove only author-created keys such as `HKCU\Software\Shinichi\SpellCardHomework` and `HKCU\Software\Shinichi\SpellCardHomeworkTrial`; do not remove unrelated or system keys.
4. Remove unwanted Codex startup entries in Windows Settings → Apps → Startup (or Task Manager).
5. Clean `%TEMP%` items such as `aiquiz_ocr_*`, `sch_mathimg_*`; delete isolated browser profiles after closing those browsers.
6. Ask model providers/platforms to delete data they hold; the app cannot delete provider-side data for you.

The installer backs up user data before upgrades and restores it afterwards. Uninstall keeps user data unless you explicitly opt into cleanup. Deletion is irreversible — export or back up ledgers/progress first. Older installers (1.2.2 and earlier) may lack equivalent protection; back up before upgrading.

### 8. Security

- API keys are encrypted with Windows DPAPI bound to the current user.
- Update manifests require SHA256; mismatching installers are not executed. Trust only release channels you configure.
- Web modes use isolated profiles and local debugging ports; do not expose those ports to the internet while running.
- Question text and screenshots may be sent to your model provider; avoid confidential material.

No method is absolutely secure. Security of model providers, platforms, GitHub/Gitee and browsers is their operators' responsibility. Keep Windows updated, protect your account and never share API keys, activation codes or screenshots containing login sessions.

### 9. Children

This suite is not a social or content platform directed to children under 14. Minors should use it with a guardian's guidance and consent; guardians should understand that model calls send questions/screenshots and web modes operate learning platforms, and should ensure school and local laws are followed. Do not use the app to circumvent exams, proctoring or school rules.

### 10. Changes

This policy is updated as features change; the current version lives in `PRIVACY.md`. Material changes are noted in README or release notes. Continued use after a new version takes effect acknowledges the updated policy; if you disagree, stop using the app and delete local data.

### 11. Contact

Reach authors through repository issues (never post sensitive data):  
GitHub: <https://github.com/Jerry9335/SpellCardHomework/issues>  
Gitee legacy repository (frozen at SpellCard Homework 1.2.3 as a historical archive; Issues are not guaranteed to be monitored): <https://gitee.com/jerry6663/SpellCardHomework>
Or use the public author email in repository history / EULA for private privacy or security matters. General questions belong in Issues.
