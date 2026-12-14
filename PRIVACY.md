# 符卡作业簿 隐私政策 / Privacy Policy

**适用版本**：1.2.3 及之后版本（除非另有说明）  
**生效日期**：2026-12-14  
**软件**：符卡作业簿（SpellCardHomework）  
**开发者**：Shinichi, Fastrof & 会哈气の祥

本政策说明符卡作业簿如何处理你的信息。先看一句话版本：

> **本软件以本地运行为主，没有账号系统、广告、统计或崩溃上报，也不会把配置、日志、账本或授权文件自动传给作者。**  
> 只有在你使用 AI、使用自动网页答题、程序检查更新或你打开外部链接时，才会发生下面列出的网络通信。
>
> 项目官网是 GitHub Pages 上的静态站点，同样没有统计、广告或 Cookie。

---

## 1. 适用范围

本政策适用于 Windows 桌面程序「符卡作业簿」及其安装器，也说明项目官网代码本身的数据处理。  
它不适用于你通过浏览器访问的第三方网站（包括 GitHub、Gitee、模型服务商和学校/作业网站）。这些网站的隐私政策由各自运营方负责。

## 2. 本软件不收集什么

本软件不运营收集个人信息的服务器，也不会：

- 创建或要求登录任何账号；
- 收集姓名、手机号、邮箱、通讯录、位置或设备广告标识；
- 植入广告、分析 SDK 或崩溃上报；
- 在后台自动上传 `config.json`、`license.json`、`trial.json`、`usage.jsonl`、`review.json`、日志或截图（你主动使用 AI/网页答题时，相关截图和文本会按第 4 节发送）；
- 出售、出租或向广告商提供你的数据；
- 在后台把问题、答案或聊天发送给作者。

本软件的作者只会在你**主动**把机器码、授权码、日志或截图发来时看到这些内容。

## 3. 本地保存的数据

程序使用 Windows 当前用户的数据目录，主要如下：

| 位置 | 内容 | 用途 |
| --- | --- | --- |
| `%APPDATA%\SpellCardHomework\config.json` | 设置、模型地址、模型名、界面选项、抓取参数等；API Key 以 `api_key_enc` / `vision_api_key_enc` 保存 | 保存你的使用偏好 |
| 同上 `license.json` | 激活码、机器绑定信息和验签缓存 | 离线验证授权 |
| 同上 `trial.json`、`trial_seed` | 试炼起止、种子和防重置记录 | 管理试用 |
| 同上 `usage.jsonl` | 每次模型调用的模型名、token 数、耗时、估算费用 | 本地香火钱账本 |
| 同上 `review.json` | 自动流程跳过/待人工题目的题号、小问、原因、来源、时间 | 待人工清单 |
| 同上 `boot.log`、`auto.log` | 启动版本、访问状态、自动流程诊断信息 | 本地排查问题 |
| 同上 `onboarding_request.json` | 新装/卸载重装时的一次性引导标记 | 控制新手引导 |
| `%LOCALAPPDATA%\SpellCardHomework\` | `.spellcard_trial` 试用标记；`updates\` 下载的更新安装包 | 试用与更新 |
| `%TEMP%\aiquiz_ocr_*.png`、`%TEMP%\sch_mathimg_*` 等 | OCR、公式渲染等临时文件 | 本地处理，可能残留到系统清理 |
| 注册表 `HKCU\Software\Shinichi\SpellCardHomework` | 试用记录 | 防试用重置 |
| 注册表 `HKCU\Software\Shinichi\SpellCardHomeworkTrial` | 已使用试用的标记 | 防试用重置 |

说明：

- **API Key 加密**：保存时会用 Windows DPAPI 加密，并绑定当前 Windows 用户；没有开启“保存密钥”时不会落盘。能登录同一 Windows 账户的人仍可能通过程序解密，请保护你的 Windows 账户。
- **截屏与剪贴板**：快捷键截图、框选、整屏截图或剪贴板取图只会在你触发/开启相关功能时发生。剪贴板监听默认关闭；开启后程序会读取剪贴板图片，用于识别或作答。
- **Windows 显示名**：启动画面的问候语会读取当前 Windows 显示名并只在本机显示；如果它出现在你发送给 AI 的截图里，它也会随图片一起被发送。
- **网页模式的浏览器数据**：自动答题通过本机 Chrome/Edge 访问目标网页，浏览器自身的 Cookie、缓存、登录状态由浏览器管理，可能保留在该浏览器资料中；本程序不会额外导出或上传浏览器的 Cookie。
- **临时文件**：OCR、公式渲染和更新下载会在系统临时目录或 `%LOCALAPPDATA%\SpellCardHomework\updates` 留下文件；可在关闭程序后自行清理。

## 4. 联网发送的数据

只有以下场景会发生网络通信：

### 4.1 你配置的模型服务（AI 作答/识别/翻译）

本软件默认使用 DeepSeek API，也允许你配置 OpenAI、SiliconFlow、OpenRouter、阿里云百炼、智谱、Kimi、火山方舟、腾讯混元等兼容接口，或本地 Ollama / LM Studio。

在你使用截屏识题、视觉识别、翻译、自动答题或聊天时，软件会把**完成本次请求所必需的内容**发送到你设置的 Base URL，例如：

- 你截取的屏幕/窗口/框选区域图片，或剪贴板图片（以图片数据形式；若你选择本地 OCR，图片可先在本机识别，识别出的文本再发给模型）；
- 从图片或网页读出的题目文本、选项、上下文和你的追问；
- 翻译文本、OCR 文本或模型提示词；
- 你所选模型、必要的请求参数；
- 你的 API Key（放在请求的 `Authorization` 请求头中）。

**不会**随这些请求发送的内容：本软件的配置、授权文件、账本、日志、机器码和其他本地文件（除非它们本身出现在你发送的截图/文本中）。

模型服务商可能会按其隐私政策记录、处理或保留请求内容；请阅读并接受你所用服务商的隐私政策。若你选择本地 Ollama / LM Studio，请求内容留在本机；若你选择第三方服务，内容会离开本机并可能在其他地区处理。

刷新模型列表或查询余额时，程序只会向同一服务发送 API Key 和必要请求，不发送题目、截图或聊天内容。

### 4.2 更新检查与下载

更新检查按设置进行：默认启用时，程序会在启动后及运行期间按间隔访问 GitHub Releases API 或 Gitee Releases API；你可以在设置中关闭自动检查，或手动检查。安装包的下载和安装需要你确认，并从对应地址获取。这一过程会向 GitHub/Gitee 发送常规 HTTP 请求（包括 IP 地址、User-Agent 和请求时间），但不会附带问题、截图、API Key、授权或本地账本。GitHub/Gitee 的访问日志由其运营方管理。

### 4.3 自动网页答题

当你启动网页模式时，程序会通过本机 Chrome/Edge 打开你在设置中填写的目标网址，读取该页面的题目，并把答案写回页面、提交表单。读题所需的页面文本、截图或元素信息也会按 4.1 发送给你配置的模型服务商。**目标网站会收到你提交的答案、表单交互和正常的浏览器请求**；这些数据如何处理由目标网站决定。请只在你获得授权、并遵守学校/平台规则的范围内使用。

### 4.4 授权与机器码

授权验证在本地离线完成。机器码在本地根据 Windows `MachineGuid`、C 盘卷序列号（旧版兼容匹配可能尝试网卡标识）生成并做哈希，只在界面中显示。**程序不会自动上传机器码**；只有你主动把机器码发给作者换取激活码时，作者才会收到它。激活码也只保存在本地 `license.json` 中。

### 4.5 外部链接

点击“关于作者”“GitHub”“Gitee”“官网”等链接会在浏览器打开对应网站。这些网站会收到常规的浏览器请求；本软件不会把你本地的配置或密钥传给它们。

## 5. 项目官网

项目官网（<https://jerry9335.github.io/SpellCardHomework/>）是托管在 GitHub Pages 上的静态站点。就官网代码本身而言：

- 没有账号、表单提交、评论、广告、分析/统计脚本、Cookie 或 localStorage；不收集访客个人信息。
- 只在当前浏览器标签页的 `sessionStorage` 中保存背景音乐状态（曲目、进度、播放/暂停），关闭标签页即清除，不会发送给作者或第三方。
- 页面仅对同源页面做站内导航 `fetch`；样式、脚本、图片、音频均来自本站，不加载第三方统计、字体或广告。
- 微信内置浏览器检测只读取 User-Agent 并在本地显示提示；点击复制按钮时把当前网址写入剪贴板，均为本地行为。
- 点击 GitHub/Gitee 下载/仓库链接、邮件链接会进入相应第三方或邮件客户端；这些第三方接收的数据由它们负责。
- GitHub Pages 作为托管方可能按其隐私政策处理基础设施访问日志；本仓库没有接入任何站点统计，作者没有可读取访客个人信息的网站后台。
- 页面公开展示的作者邮箱是作者主动公开的联系方式；访客发送邮件时，作者会收到邮件内容。

## 6. 第三方

本软件可能涉及以下第三方：

- 你选择的模型 API 服务商；
- GitHub / Gitee（更新检查、下载和仓库链接）；
- 你设置的目标答题网站；
- 你本机的浏览器、Windows OCR 及 Windows 系统组件；
- 你手动打开的官网或作者主页。

它们的隐私处理由各自负责。请只选择你信任的模型服务商和答题网站。

## 7. 数据保留与删除

本地数据默认一直保留，直到你主动删除：

1. 退出符卡作业簿；
2. 删除 `%APPDATA%\SpellCardHomework` 和 `%LOCALAPPDATA%\SpellCardHomework`；
3. 如要彻底清除试用记录，再删除注册表项 `HKCU\Software\Shinichi\SpellCardHomework` 和 `HKCU\Software\Shinichi\SpellCardHomeworkTrial`；
4. 清理 `%TEMP%` 中的 `aiquiz_ocr_*`、`sch_mathimg_*` 等临时文件；
5. 到所用模型服务商的平台申请删除其保存的请求数据（本软件无法替你删除服务商侧数据）。

补充：

- **1.2.3 安装器**在覆盖升级前会备份设置/授权/账本并在安装后还原；1.2.3 新卸载器默认保留用户数据。旧版（1.2.2 及更早）的安装器和卸载器没有这层保护，可能清理本机数据；请先自行备份。
- 安装器的“清除本机授权与试用记录”任务会删除授权/试用记录；它不是完整的数据擦除工具。
- 浏览器 Cookie/缓存请在该浏览器设置中清理。
- 数据删除后不可恢复。

## 8. 安全

本软件采取合理措施保护本地数据：

- API Key 使用 Windows DPAPI 加密，绑定当前 Windows 用户；
- 目标网页和模型服务由你选择；
- 不上传本地账本、日志和授权文件。

但没有任何方法能保证绝对安全。请保护你的 Windows 账户和电脑，不要把包含敏感信息的截图发给不可信的模型服务商，也不要把 API Key 分享给他人。模型服务商、GitHub/Gitee、目标网站各自的数据安全由其运营方负责。

## 9. 未成年人

本软件不是面向 14 岁以下儿童设计的社交或内容平台。未成年人应在监护人指导下使用；监护人应了解软件会向模型服务商发送截图/题目，并遵守学校及当地法律法规。

## 10. 政策变更

本政策可能随功能变化而更新。更新后的版本会发布在本仓库；重大变化会在仓库说明中提示。继续使用新版本即表示你知悉更新后的政策。

## 11. 联系

如对本政策或数据处理有疑问，请通过以下仓库的 Issues 联系作者：

- GitHub：<https://github.com/Jerry9335/SpellCardHomework/issues>
- Gitee：<https://gitee.com/jerry6663/SpellCardHomework/issues>

---

# SpellCardHomework Privacy Policy (English)

**Applies to**: version 1.2.3 and later, unless otherwise stated  
**Effective date**: 2026-12-14  
**Application**: SpellCardHomework  
**Authors**: Shinichi, Fastrof & 会哈气の祥

The short version:

> **SpellCardHomework is primarily local. It has no accounts, ads, analytics or crash reporting, and it does not automatically send your settings, logs, ledger or license files to the authors.**  
> Network communication occurs only when you use AI features, use automatic web answering, the app checks for updates, or you open external links.
>
> The project website is a static GitHub Pages site with no analytics, ads or cookies.

## 1. Scope

This policy covers the Windows desktop app "SpellCardHomework" and its installer, and also explains the project website's own code. It does not cover third-party websites you open in a browser (including GitHub, Gitee, model providers and school/assignment sites). Their own privacy policies apply.

## 2. What the app does not collect

The app does not operate a server that collects personal information, and it does not:

- create or require any account;
- collect names, phone numbers, email addresses, contacts, location or advertising identifiers;
- include ads, analytics SDKs or crash reporting;
- automatically upload `config.json`, `license.json`, `trial.json`, `usage.jsonl`, `review.json`, logs or screenshots in the background (when you actively use AI or web answering, relevant screenshots and text are sent as described in Section 4);
- sell, rent or provide your data to advertisers;
- send questions, answers or chats to the authors in the background.

The authors only see machine codes, license codes, logs or screenshots when you actively send them.

## 3. Data stored locally

The app stores data under the current Windows user profile:

| Location | Contents | Purpose |
| --- | --- | --- |
| `%APPDATA%\SpellCardHomework\config.json` | Settings, model endpoints/names, UI options, capture parameters; API keys in `api_key_enc` / `vision_api_key_enc` | Persist preferences |
| `%APPDATA%\SpellCardHomework\license.json` | License code, machine binding and verification cache | Offline license verification |
| `trial.json`, `trial_seed` | Trial start/seed and anti-reset records | Manage trial |
| `usage.jsonl` | Model name, token counts, elapsed time and estimated cost per call | Local usage ledger |
| `review.json` | Question/part number, reason, source and time for skipped/needs-review items | Local review list |
| `boot.log`, `auto.log` | Startup version, access state and automation diagnostics | Local troubleshooting |
| `onboarding_request.json` | One-shot marker for fresh install / uninstall-reinstall | Onboarding control |
| `%LOCALAPPDATA%\SpellCardHomework\` | `.spellcard_trial`; `updates\` downloaded installers | Trial and updates |
| `%TEMP%\aiquiz_ocr_*.png`, `%TEMP%\sch_mathimg_*` | OCR and math rendering temp files | Local processing; may remain until cleanup |
| Registry `HKCU\Software\Shinichi\SpellCardHomework` | Trial records | Prevent trial reset |
| Registry `HKCU\Software\Shinichi\SpellCardHomeworkTrial` | Trial-used marker | Prevent trial reset |

Notes:

- **API key encryption**: when saved, keys are encrypted with Windows DPAPI and bound to the current Windows user. If "save key" is disabled, the key is not written to disk. Anyone able to log in as the same Windows user may still be able to decrypt it through the app; protect your Windows account.
- **Screenshots and clipboard**: full-screen/window/region screenshots and clipboard images are captured only when you trigger or enable those features. Clipboard watching is off by default; when enabled, the app reads clipboard images for recognition or answering.
- **Windows display name**: the splash greeting reads the current Windows display name and shows it locally. If it appears in a screenshot you send to an AI provider, it is sent with that image.
- **Browser data in web mode**: automatic web answering uses Chrome/Edge on your machine. Cookies, cache and login state are managed by the browser and may remain in its profile. The app does not export or upload browser cookies; web mode uses the browser's existing login state to access the target site.
- **Temporary files**: OCR, math rendering and update downloads may leave files in the system temp directory or `%LOCALAPPDATA%\SpellCardHomework\updates`; you can delete them after closing the app.

## 4. Data sent over the network

Network communication occurs only in these cases:

### 4.1 Your configured model service (AI answering/recognition/translation)

The default is the DeepSeek API; you may configure OpenAI, SiliconFlow, OpenRouter, Alibaba Cloud DashScope, Zhipu, Kimi, Volcano Ark, Tencent Hunyuan or another compatible endpoint, or local Ollama / LM Studio.

When you use screenshot solving, vision recognition, translation, automatic answering or chat, the app sends **what is necessary for that request** to the Base URL you configured, such as:

- the screen/window/region image you captured, or a clipboard image (as image data; with local OCR, the image may be recognized on-device first and only the recognized text is sent to the model);
- question text, options, context and your follow-up text read from the image or page;
- translation text, OCR text or model prompts;
- the selected model and required request parameters;
- your API key, in the `Authorization` header.

**Not** sent with those requests: the app's settings, license files, ledger, logs, machine code or other local files (unless those appear in the screenshot/text you send).

Model providers may log, process or retain request content under their own privacy policies. Read the policy of the provider you use. With local Ollama / LM Studio, content stays on your machine; with a third-party provider, it leaves your machine and may be processed in other regions.

Refreshing the model list or checking the balance only sends the API key and the necessary request to that same service; it does not send questions, screenshots or chat content.

### 4.2 Update checks and downloads

Update checks follow your settings: when enabled by default, the app queries the GitHub Releases API or Gitee Releases API after startup and at intervals while running. You can disable automatic checks or check manually in Settings. Downloading and installing an installer requires your confirmation and uses the corresponding service. These are ordinary HTTP requests sent to GitHub/Gitee (IP address, User-Agent and request time), and do not include questions, screenshots, API keys, license data or the local ledger. GitHub/Gitee handle their own access logs.

### 4.3 Automatic web answering

When you start web mode, the app uses Chrome/Edge on your machine to open the target URL you configured, reads questions from that page, and writes answers back / submits forms. Page text, screenshots or element data needed to read the question are also sent to your configured model provider under Section 4.1. **The target site receives the submitted answers, form interactions and normal browser requests**; how it handles them is up to that site. Use this only where you are authorized and comply with school/platform rules.

### 4.4 Licensing and machine code

License verification is offline. The machine code is generated locally from the Windows `MachineGuid` and the C: volume serial number (older-version compatibility may try network adapter identifiers), hashed, and shown in the UI. **The app does not upload it automatically.** The authors receive it only if you actively send it to obtain a license code. The license code is stored locally in `license.json`.

### 4.5 External links

Clicking "About the authors", "GitHub", "Gitee", "Website" and similar links opens the site in your browser. Those sites receive ordinary browser requests; the app does not send them your local settings or keys.

## 5. Project website

The project website (<https://jerry9335.github.io/SpellCardHomework/>) is a static site hosted on GitHub Pages. As far as the website's own code is concerned:

- There are no accounts, form submissions, comments, ads, analytics scripts, cookies or localStorage; it does not collect visitors' personal information.
- It stores background-music state (track, position, play/pause) in `sessionStorage` for the current browser tab only; it is cleared when the tab closes and is not sent to the authors or any third party.
- The page uses same-origin `fetch` only for in-site navigation; CSS, scripts, images and audio are served by the site, with no third-party analytics, fonts or ads.
- WeChat in-app browser detection only reads the User-Agent and shows a local notice; clicking the copy button writes the current URL to the clipboard. Both actions stay local.
- Clicking GitHub/Gitee download/repository links or email links opens the corresponding third party or mail client; data they receive is governed by them.
- As the host, GitHub Pages may process infrastructure access logs under GitHub's privacy policy; this repository does not include site analytics, and the authors have no website backend that could read visitors' personal information.
- The email addresses shown on the page are the authors' intentionally public contact details; if a visitor sends an email, the authors receive its contents.

## 6. Third parties

The app may involve:

- the model API provider you choose;
- GitHub / Gitee (update checks, downloads and repository links);
- the target assignment site you configure;
- your local browser, Windows OCR and Windows components;
- external sites you open manually.

Their privacy practices are their responsibility. Choose model providers and assignment sites you trust.

## 7. Retention and deletion

Local data remains until you delete it:

1. Exit SpellCardHomework.
2. Delete `%APPDATA%\SpellCardHomework` and `%LOCALAPPDATA%\SpellCardHomework`.
3. To fully clear trial records, also delete registry keys `HKCU\Software\Shinichi\SpellCardHomework` and `HKCU\Software\Shinichi\SpellCardHomeworkTrial`.
4. Remove `%TEMP%` files such as `aiquiz_ocr_*` and `sch_mathimg_*`.
5. Ask your model provider to delete the request data it stores (the app cannot delete provider-side data for you).

Notes:

- The **1.2.3 installer** backs up settings/license/ledger before an overwrite upgrade and restores them afterwards; the 1.2.3 uninstaller keeps user data by default. Older installers and uninstallers (1.2.2 and earlier) do not have this protection and may clear local data; back up first.
- The installer's "clear local license and trial" task deletes license/trial records; it is not a full data wipe.
- Clear browser cookies/cache in your browser settings.
- Deleted data cannot be recovered.

## 8. Security

The app takes reasonable steps to protect local data:

- API keys are encrypted with Windows DPAPI and bound to the current Windows user;
- you choose the target website and model provider;
- local ledgers, logs and license files are not uploaded.

No method is absolutely secure. Protect your Windows account and device, do not send sensitive screenshots to untrusted model providers, and do not share API keys. Model providers, GitHub/Gitee and target sites are responsible for their own security.

## 9. Children

The app is not a social or content platform directed to children under 14. Minors should use it with a guardian's guidance; guardians should understand that screenshots/questions may be sent to a model provider and that school and local laws apply.

## 10. Changes

This policy may be updated as features change. Updated versions will be published in this repository; material changes will be noted in the repository. Continued use of a new version means you acknowledge the updated policy.

## 11. Contact

For questions about this policy or data handling, contact the authors through the repository issues:

- GitHub: <https://github.com/Jerry9335/SpellCardHomework/issues>
- Gitee: <https://gitee.com/jerry6663/SpellCardHomework/issues>
