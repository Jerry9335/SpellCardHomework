# 动态启动画面 · 开发设计方案 v0.1

> 目标：保留现有经典 / 晨午宵启动绘卷，在底部加一条符卡金线进度条，并用**真实启动阶段**显示“正在加载 xxx”。
>
> 本文只做设计，不改代码。

![动态启动画面设计稿](</D:/zack/Documents/Claude_WorkStation/splash_dynamic_design.png>)

## 1. 现状与约束

### 1.1 现有启动时序

`app.pyw` 的 `main()`：

1. `_ensure_assets()`：素材缺失时生成（在 splash 之前，splash 看不到）。
2. 单实例检查。
3. 建 `root`、设 DPI、图标。
4. `splash = make_splash(root)`：
   - 经典主题：`assets/splash.png` 整图，标题/版本/版权已烧在图里；
   - 晨午宵：`theme.compose_splash()` 1280×720，标题/副标题/版本由 Tk Canvas 叠加。
5. `root.after(1000, boot)`；点击/按键也可提前 `boot()`。
6. `boot()` 同步执行：
   - 读配置是否存在；
   - `license.check_access()`；
   - 授权窗口（fresh / tampered）——先销毁 splash；
   - `App(root)` 构建整个主界面；
   - 单实例记录窗口、最终授权校验、onboarding 请求；
   - `_start_tray()`、`root.deiconify()`、`root.lift()`；
   - **销毁 splash**；
   - 首次引导、更新说明、更新检查、启动项、静默悬浮、新春检查。
7. `--autostart` 时 `splash = None`，不显示启动画面。

### 1.2 关键约束

- **启动是同步的**：`App(root)` 在 Tk 主线程里一口气构建；期间 splash 的 `after` 动画不会跑。
- **授权分支会提前销毁 splash**：fresh/tampered 在 10106/10134 处销毁后打开授权窗。
- **经典图已有烘焙版本/版权**：`assets/splash.png` 底部有 v1.2.3 / © 2025-2026，不能直接盖掉。
- **晨午宵图是 Canvas 叠加文字**：加进度条最容易，和标题/版本同一层。
- **splash 只有 1 秒预热**：`after(1000, boot)`；实际主界面出现约 1.3–1.8 秒。
- **不能为了动画阻塞启动**：任何等待都必须让位于真实构建。
- **不能伪造进度**：授权失败 / 首次契约时不能假装跑到 100%。

## 2. 目标与非目标

### 目标

- 底部出现一条克制的符卡金线进度条，带百分比。
- 状态文字对应当前真实阶段，例如：
  - 正在唤醒符卡簿…
  - 正在读取结界配置…
  - 正在校验授权结界…
  - 正在铺开晨午宵绘卷…
  - 正在搭建神社主界面…
  - 正在点亮托盘与雪见…
  - 准备完毕，正在进入…
- 经典与晨午宵同一套结构；颜色/字体跟随主题。
- 启动完成淡出；授权/首启正确交接，不卡在虚假 100%。
- 不改现有绘卷、启动顺序、授权逻辑和首启流程。

### 非目标

- 不做“真实字节级”进度；这是**阶段进度**。
- v1 不拆 `App` 构建、不引入后台线程；接受主线程构建期间进度停住、文字先落屏。
- 不重绘经典绘卷，不替换角色立绘。
- 不把启动画面变成游戏 Loading 页，不加过多粒子/音效。

## 3. 阶段与权重

进度是“阶段目标值”，不是时间线性：

| # | key | 状态文字 | 目标 | 实际检查点 |
|---|---|---|---|---|
| 0 | intro | 正在唤醒符卡簿… | 10% | splash 显示后的 1 秒呼吸 |
| 1 | config | 正在读取结界配置… | 20% | `config_existed` / settings 读取 |
| 2 | auth | 正在校验授权结界… | 32% | `license.check_access()` |
| 3 | theme | 正在铺开晨午宵绘卷… | 48% | 主题/绘卷/`App` 初始化前段 |
| 4 | ui | 正在搭建神社主界面… | 68% | `App(root)` 构建主界面 |
| 5 | tray | 正在点亮托盘与雪见… | 86% | `_start_tray()` / `root.deiconify()` |
| 6 | ready | 准备完毕，正在进入… | 100% | 最终校验/窗口就绪，淡出 |

- 每个阶段开始时把**目标值**推给进度条；进度条缓动到目标后停住，不自行越界。
- 主线程构建 `App` 期间 Tk 不重绘：阶段 4 的文字/进度在进入 `App` 前先 `update_idletasks()` 落屏；构建结束后再推进到 68→86。
- 如果某阶段超过 2 秒，状态文字后的省略号继续动，并出现“还在等…”的小提示；进度不前进。
- 授权失败/首次契约：阶段 2 后进入 `handoff`，不推进到 100，淡出交给授权窗。
- 首次引导：splash 正常 100% 淡出，之后由首启窗口接手；不把首启算进进度。

## 4. 交互与时间轴

```text
0.0s   splash 出现：标题/绘卷淡入，进度 0→10%，状态“正在唤醒符卡簿…”
1.0s   root.after 触发 boot（或用户点击/按键提前）
       config → 20%
       auth   → 32%
1.1s   App(root) 开始：ui → 48%，文字“正在搭建神社主界面…”
       （构建期间进度停在 48%，文字保持可见）
1.4s   App 完成：theme/ui → 68%；tray → 86%
1.5s   ready → 100%；主窗口 deiconify；splash 淡出 220ms
```

- **最短显示 1.5s**：如果主界面 1.2s 就好了，停在 100% 等到 1.5s 再淡出；不为了动画硬拖延。
- **点击/按键**：触发 `boot()`；不是“跳过加载”，只是提前开始真实阶段。
- **淡出**：alpha 1→0，220ms；主窗口先 deiconify，splash 在上层淡出，避免黑屏。
- **授权交接**：`handoff("结界需要确认…")`，180ms 淡出后销毁，随后 `show_activation`。
- **异常**：`fail("启动遇到问题…")`，状态变红，600ms 后销毁，再弹现有错误框；不能让 splash 盖住错误。

## 5. 架构

新增 `modules/splash.py`，不改 `App` 内部：

```text
SplashStage       # key / label / target / hold
SplashModel       # 纯逻辑：阶段推进、单调、百分比、最短时间
SplashView        # Tk Canvas：绘卷 + 金线 + 状态 + 百分比 + 菱形 + 微光
SplashController  # 对外 API：stage() / finish() / handoff() / fail() / destroy()
```

### 5.1 对外 API

```python
splash.stage("auth", "正在校验授权结界", 0.32)
splash.stage("ui", "正在搭建神社主界面", 0.68, hold=True)
splash.finish()                 # 推到 100%，等最短时间，淡出
splash.handoff("结界需要确认")   # 不推到 100%，淡出交授权
splash.fail("启动遇到问题")      # 红色状态，淡出，交错误框
```

- `stage()` 只前进不后退；重复/过期 key 忽略。
- `finish()` 后只接受 `destroy()`。
- `SplashView` 的 `tick()` 用 `after(33ms)`：
  - 进度缓动：`cur += (target-cur) * 0.18`，接近目标时收敛；
  - 前端菱形随 `cur` 移动；
  - 微光在轨道上以 1.6s 循环；
  - 状态文字超过 1.2s 未变，省略号循环（… → .. → .）。
- 销毁时 `after_cancel`，避免 Tk 回调打到已销毁窗口。
- 文字切换用 120ms 颜色过渡（Canvas 不支持 alpha，用颜色插值），不做复杂淡入淡出。

### 5.2 与现有 `make_splash` / `boot` 的接法

- `make_splash()` 从返回 `(top, photo)` 改为返回 `SplashController`（内部持有 `top/photo`）。
- `boot()` 里原来 `splash[0].winfo_exists()/destroy()` 的 5 处，改为 `splash.destroy()` / `splash.handoff()` / `splash.fail()`。
- 阶段插入点：
  - `boot()` 开头：`stage("config", ...)`；
  - `license.check_access()` 前后：`stage("auth", ...)`；
  - `App(root)` 前：`stage("ui", 0.48)` + `flush()`；`App` 后：`stage("ui", 0.68)`；
  - `_start_tray()` 前：`stage("tray", 0.86)`；
  - `root.deiconify()` 后：`finish()`。
- 经典主题：`make_splash` 由 `Label` 改为 `Canvas` + `create_image`，在图上叠进度层；**不重生成 `assets/splash.png`**，保留已烘焙的 v1.2.3 / © 2025-2026。
- 晨午宵：沿用现有 Canvas 文字，追加进度层；按时段取图不变。
- `--autostart` 仍不建 splash。

## 6. 视觉规格

### 经典主题

- 状态文字：中心 x=640，y≈596；`KaiTi 15`，暖白。
- 进度条：x=425–855（430 宽），y≈620，6px 高。
- 百分比：轨道右端 +14px，`Microsoft YaHei UI 10`，暖金。
- 版本/版权保持原图烘焙在 y≈646/674，进度条压在其上方，不遮挡。

### 晨午宵

- 状态文字：中心 x=640，y≈618；`KaiTi 15`。
- 进度条：x=430–850（420 宽），y≈642，6px。
- 版本行保持 y≈690；进度条在其上方。
- 颜色取当前时段：
  - 晨：金 + 暖白；
  - 午：金 + 米白；
  - 宵：金 + 淡紫白。
- 轨道：深色半透明 + 1px 金边；填充：金→浅金；前端菱形：御札形；微光：低透明度暖金光斑。

### 文字

- 固定前缀“正在…”，不超过 12 个汉字，避免换行。
- 不显示“0%”“99%”卡住；阶段目标不重复。
- 百分比向下取整；100% 只在 `finish()` 后出现。

## 7. 异常与交接

| 情况 | 行为 |
|---|---|
| licensed / trial | 正常走到 100%，淡出 |
| fresh（首次） | auth 后在 32% 处 `handoff`，淡出，打开授权窗；不显示 100% |
| tampered / 检查失败 | 同上，状态“结界需要确认…”；交授权/错误 |
| 授权窗取消 | splash 已销毁；`root.destroy()`，不残留 |
| `App(root)` 异常 | `fail` 红色状态 600ms，销毁，再 `messagebox.showerror` |
| 最终授权校验失败 | `fail`/直接销毁；不显示主界面 |
| 首次引导 | splash 100% 淡出后再开首启窗，不把首启算进进度 |
| 点击/按键 | 提前 `boot()`；只开始真实阶段，不跳阶段 |
| `--autostart` | 无 splash，行为不变 |
| 二次启动 | 单实例分支在 splash 之前退出，不显示 splash |

## 8. 性能与风险

### 主要风险：主线程构建期间动画停住

- `App(root)` 是同步的，Tk 不会重绘；进度条会停在进入前的目标（48%），文字先落屏。
- 这是**可接受**的：用户看到“正在搭建神社主界面…”，知道没有卡死；进度不假装前进。
- 如果实测停顿时长 > 1.5s 且观感差，Phase 2 再考虑：
  - 把 `App._build_ui` 拆成若干 `after_idle` 段；
  - 或把纯资源加载（绘卷、头像、字体）移到 worker，主线程只做 Tk 构建。
- v1 不引入线程，避免 Tk 线程安全问题。

### 其它风险

- **splash 引用**：现有 `splash[0]` 的 5 处必须全部替换；漏一处会在授权分支报 TclError。
- **经典 Label→Canvas**：`photo` 引用要挂在 controller 上，避免被 GC。
- **DPI**：坐标按 1280×720 设计；实际 splash 固定 1280×720，Tk 字体缩放不影响 Canvas 像素坐标；多屏仍居中主屏。
- **主题切换**：splash 在启动时读一次主题/时段；运行中不切。
- **计时器泄漏**：`destroy` 必须取消 `tick`、省略号、微光、淡出等所有 `after`。
- **授权窗层级**：splash 是 topmost；必须先淡出/销毁再开授权窗，避免盖住。
- **首启/更新说明**：splash 结束后才出现；不要把它们塞进进度。
- **减少动态效果**：可选读取 Windows“动画效果”设置，关闭微光/省略号，只保留进度。

## 9. 文件与测试

### 新增/修改

| 文件 | 内容 |
|---|---|
| `modules/splash.py` | 新增：Model / View / Controller |
| `app.pyw` | `make_splash` 返回 controller；boot 阶段打点；销毁/交接替换 |
| `tools/test_splash.py` | 新增：纯模型测试 + Tk 冒烟 |
| `docs/splash_dynamic_design.md` | 本文 |
| `assets/splash.png` | **不改**（保留烘焙版本/版权） |

### 测试

- 纯模型：阶段权重、目标单调、百分比 floor、最短 1.5s、handoff 不到 100%。
- Tk 冒烟：创建/推进/淡出/销毁；无 `after` 残留；无 TclError。
- 场景：
  - licensed 快启动；
  - trial；
  - fresh 首次授权（splash 交接）；
  - tampered；
  - 首次引导；
  - 点击提前 boot；
  - `--autostart` 无 splash；
  - 经典/晨午宵 × 晨/午/宵；
  - 删除 assets 触发 `_ensure_assets`（在 splash 之前，不显示阶段）；
  - 150% DPI / 双屏。
- 截图：经典 42%、晨午宵 68%、完成 100%，人工目检进度条不压人物/版本。

## 10. 实施顺序

1. **纯逻辑**：`SplashModel` + 测试；先不碰 UI。
2. **视觉层**：`SplashView` 在经典/晨午宵上叠进度；静态截图对齐。
3. **接 boot**：替换 5 处 splash 引用；插入阶段；授权 handoff/异常 fail。
4. **动画**：缓动、菱形、微光、省略号、淡出；计时器清理。
5. **实测调权**：在 boot.log 打 `splash stage=... t=...`，按真实耗时调 48/68/86 等目标。
6. **回归**：授权、首启、自动启动、主题、DPI；全量测试。

## 11. 已确认（2026-12-13）

- 经典主题：保留烘焙版本/版权，进度条压上方。
- 百分比：显示。
- 最短时间：1.5 秒。
- 阶段文案：保留“结界 / 绘卷 / 神社”这一套。
- 构建期间：v1 接受进度停住、文字先落屏。
- 点击/按键：只提前开始真实阶段，不做假跳过。

## 12. 实现状态

- 新增 `modules/splash.py`（SplashModel / SplashView / SplashController）。
- `app.pyw` 已接阶段点、授权 handoff、异常 fail、完成淡出。
- 新增 `tools/test_splash.py`；32 项通过。
- 已实测经典/晨午宵启动画面；全量回归通过。
