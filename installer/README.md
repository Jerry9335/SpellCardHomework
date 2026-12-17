# 符卡 Codex 安装包

## 构建

在项目根目录：

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File tools\build_codex.ps1 -Clean
```

构建脚本按以下顺序工作：

1. 用 `books/homework/SpellCardHomework.spec` 构建作业簿；
2. 用 `books/lexicon/SpellCardLexicon.spec` 构建单词簿；
3. 把两个冻结产物放进 `build/codex_books/books`，同时保留设置中心需要的
   `modules/`、`lexicon/` 源码层；
4. 用根目录的 `SpellCardCodex.spec` 构建整包；
5. 找到 `ISCC.exe` 后编译 `installer/SpellCardCodex.iss`。

可选参数：

- `-SkipBookBuild`：复用 `books/*/dist` 中已经构建好的两册书；
- `-SkipInstaller`：只产程序目录，不调用 Inno Setup；
- `-RequireInstaller`：找不到 ISCC 时改为报错；
- `-Clean`：传递给 PyInstaller 做干净构建。

只构建单词簿：

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File tools\build_lexicon_exe.ps1 -Clean
```

输出：

- 程序目录：`dist/SpellCardCodex/SpellCardCodex.exe`
- 安装包：`installer/Output/SpellCardCodex-Setup-2.0.0.exe`
- 校验文件：`installer/Output/SpellCardCodex-Setup-2.0.0.exe.sha256`（`SHA256  filename` 两空格格式）

PyInstaller 已安装时可直接构建程序目录；安装包需要 **Inno Setup 7** 的
`ISCC.exe`（也会兼容 Inno Setup 6）。

## 安装器行为

- 许可协议页读取 `installer/EULA.txt`（UTF-8 BOM，中文正文在前、英文摘要在后），
  不再显示英文 MIT LICENSE 全文；根目录 `LICENSE` 仍随程序目录一起分发。
- **安装前先检查运行中的程序**：`IsProcessRunning` 通过 `tasklist` 检查
  `SpellCardHomework.exe`、`SpellCardCodex.exe`、`SpellCardLexicon.exe`。
  若旧作业簿仍在运行，会在欢迎页之前弹出中文提示，明确要求用户从托盘/小窗
  右键「退出」后点「重试」，或点「取消」退出且不改数据；只关闭/最小化窗口
  不算退出。欢迎页之后、真正复制文件前 `PrepareToInstall` 会再检查一次。
  静默安装遇到仍在运行的进程会直接拒绝安装并写日志，不会强行覆盖。
- 沿用旧作业簿的 AppId，升级时由旧安装器先移除旧程序条目；
- 从旧卸载登记（HKCU/HKLM/WOW6432Node 的 `InstallLocation`）、常见目录以及
  `SpellCardHomework.exe` 实际文件检测旧作业簿位置；升级默认沿用旧安装目录
  （`GetDefaultCodexDir` 与 `UsePreviousAppDir=yes`）；欢迎页会显示检测到的旧目录；
- 安装前备份 `%APPDATA%` / `%LOCALAPPDATA%` 中的作业簿、单词簿与 Codex 数据，
  以及 `HKCU\Software\Shinichi\SpellCardHomework`（授权/试用登记）。备份不完整时
  直接中止安装，不会让旧卸载器删掉无法恢复的数据；旧卸载器删除数据或安装取消时恢复；
- 旧作业簿的桌面「符卡作业簿.lnk」存在时，自动创建新的「符卡 Codex」桌面图标
  （静默安装/未勾选桌面任务也生效），并删除旧图标；旧 Codex 桌面图标同样保留；
  开始菜单旧「符卡作业簿」分组被清理，创建新「符卡 Codex」分组与卸载入口；
- 旧 `HKCU\...\Run\SpellCardHomework` 存在时迁移为
  `SpellCardCodex --autostart`；已有 `SpellCardCodex` 登录项时更新为安装位置；
  两者都不存在则不凭空添加。直接运行 dist / 根目录测试启动器不会迁移真实 Run
  （只有安装器写入的 `source=installer` 安装标记才允许启动时迁移）。
- 写入 `%LOCALAPPDATA%\SpellCardCodex\install.marker`，让两册书知道由 Codex 接管；
- 默认卸载保留全部用户数据；卸载时明确询问后才清理两册书和 Codex 的用户数据。

安装器不会运行真实覆盖升级测试；构建机器的旧作业簿安装保持不动。升级检测与
数据保护的代码位置在 `SpellCardCodex.iss` 的 `DetectLegacyInstall`、`BackupData`、
`RestoreData`、`ShouldCreateDesktopShortcut`、`RemoveLegacyShortcuts`。

## 统一更新发布

Codex 使用整包更新：一个 `SpellCardCodex-Setup-x.y.z.exe` 同时更新 Codex 和两册书。
发行 Release 至少需要一个安装包和 `codex-update.json` 清单：

```powershell
python tools\make_update_manifest.py `
  installer\Output\SpellCardCodex-Setup-2.0.1.exe `
  --url https://example.com/SpellCardCodex-Setup-2.0.1.exe `
  --version 2.0.1 --date 2026-12-20 `
  --notes-file release-notes.md
```

清单包含 `version`、`installer_url`、`installer_name`、`size`、`sha256`、`notes`、
`date`、`min_codex`、`min_bridge`。`codex.json` 的 `update.repo` /
`update.gitee_repo` / `update.manifest_url` 默认指向后续的 Codex 仓库；正式发布前
按实际仓库地址修改即可。没有有效 SHA256 的发布包不会启用自动下载。

## 更新说明

- 每个版本的说明放在 `assets/codex/update_notes/<版本>.md`（Markdown），会随
  PyInstaller 构建进入安装包。当前 `2.0.0.md` 已包含在 Codex 2.0.0 中。
- 安装新版本后**第一次启动**会在主界面弹出更新说明；中文使用宋体，英文使用
  Times New Roman。记入 `codex.json` 的 `update.notes_seen_version` 与
  `update.notes_seen_dir`，同一版本、同一安装目录只展示一次。
- 更新检查拿到的 Release / 清单 `notes` 也会缓存到 `update.pending_notes`，
  作为没有内置说明文件时的后备。`tools/make_update_manifest.py --notes-file`
  可以把同一份 Markdown 写入发布清单，保证更新窗口与首次启动弹窗一致。
- 旧版作业簿的全屏更新说明与新手全屏引导在 Codex 分发副本中已停用。
