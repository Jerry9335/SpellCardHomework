param(
    [string]$Python = "python",
    [switch]$Clean,
    [switch]$SkipInstaller,
    [switch]$RequireInstaller,
    [switch]$SkipBookBuild
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$stage = Join-Path $root "build\codex_books"
$stageBooks = Join-Path $stage "books"
$outerDist = Join-Path $root "dist\SpellCardCodex"

function Invoke-PyInstaller {
    param([string]$Dir, [string]$Spec)
    Push-Location $Dir
    try {
        $args = @("-m", "PyInstaller", "--noconfirm")
        if ($Clean) { $args += "--clean" }
        $args += $Spec
        & $Python @args
        if ($LASTEXITCODE -ne 0) { throw "PyInstaller 失败：$Spec（退出码 $LASTEXITCODE）" }
    } finally {
        Pop-Location
    }
}

function Copy-SettingsSources {
    param([string]$BookRoot, [string]$StageRoot)
    # Codex 设置中心会从 books/<book>/ 导入源码里的设置面板。
    # 打包后目录里同时保留已冻结的 exe 和这些最小源码层，避免整棵资源树重复。
    $modules = Join-Path $BookRoot "modules"
    if (Test-Path -LiteralPath $modules) {
        $dest = Join-Path $StageRoot "modules"
        New-Item -ItemType Directory -Force -Path $dest | Out-Null
        Get-ChildItem -LiteralPath $modules -File -Filter "*.py" |
            Copy-Item -Destination $dest -Force
    }
    $app = Join-Path $BookRoot "app.pyw"
    if (Test-Path -LiteralPath $app) {
        Copy-Item -LiteralPath $app -Destination (Join-Path $StageRoot "app.pyw") -Force
    }
    $pkg = Join-Path $BookRoot "lexicon"
    if (Test-Path -LiteralPath $pkg) {
        $dest = Join-Path $StageRoot "lexicon"
        Copy-Item -LiteralPath $pkg -Destination $dest -Recurse -Force
    }
    $assets = Join-Path $BookRoot "assets"
    if (Test-Path -LiteralPath $assets) {
        $dest = Join-Path $StageRoot "assets"
        Copy-Item -LiteralPath $assets -Destination $dest -Recurse -Force
    }
}

Write-Host "== 构建符卡 Codex 2.0 ==" -ForegroundColor Cyan

if (-not $SkipBookBuild) {
    Write-Host "== 1/5 构建 SpellCardHomework.exe ==" -ForegroundColor Cyan
    Invoke-PyInstaller -Dir (Join-Path $root "books\homework") -Spec "SpellCardHomework.spec"
    Write-Host "== 2/5 构建 SpellCardLexicon.exe ==" -ForegroundColor Cyan
    & (Join-Path $PSScriptRoot "build_lexicon_exe.ps1") -Python $Python -Clean:$Clean
    if ($LASTEXITCODE -ne 0) { throw "单词簿构建失败" }
}

Write-Host "== 3/5 暂存两册书（含设置面板源码） ==" -ForegroundColor Cyan
if (Test-Path -LiteralPath $stage) {
    $full = [System.IO.Path]::GetFullPath($stage)
    if (-not $full.StartsWith([System.IO.Path]::GetFullPath($root), [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "拒绝清理项目根之外的暂存目录：$full"
    }
    Remove-Item -LiteralPath $stage -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $stageBooks | Out-Null
Get-ChildItem -LiteralPath (Join-Path $root "books") -File -Filter "*.json" |
    Copy-Item -Destination $stageBooks -Force

$hwBuild = Join-Path $root "books\homework\dist\SpellCardHomework"
$lexBuild = Join-Path $root "books\lexicon\dist\SpellCardLexicon"
foreach ($pair in @(@($hwBuild, "homework"), @($lexBuild, "lexicon"))) {
    $source = $pair[0]; $name = $pair[1]
    if (-not (Test-Path -LiteralPath $source)) {
        throw "缺少构建产物：$source（先构建两册书，或不要使用 -SkipBookBuild）"
    }
    $dest = Join-Path $stageBooks $name
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    Copy-Item -Path (Join-Path $source "*") -Destination $dest -Recurse -Force
    Copy-SettingsSources -BookRoot (Join-Path $root "books\$name") -StageRoot $dest
}

Write-Host "== 4/5 构建 SpellCardCodex.exe ==" -ForegroundColor Cyan
$env:SPELLCARD_CODEX_STAGE = $stage
try {
    Invoke-PyInstaller -Dir $root -Spec "SpellCardCodex.spec"
} finally {
    Remove-Item Env:SPELLCARD_CODEX_STAGE -ErrorAction SilentlyContinue
}
$exe = Join-Path $outerDist "SpellCardCodex.exe"
if (-not (Test-Path -LiteralPath $exe)) { throw "构建完成但没有找到：$exe" }
Write-Host "OK  $exe" -ForegroundColor Green

# 根目录轻量测试启动器（优先启动 dist\SpellCardCodex\SpellCardCodex.exe）。
$launcherBuilder = Join-Path $PSScriptRoot "build_launcher.ps1"
if (Test-Path -LiteralPath $launcherBuilder) {
    & $launcherBuilder
    if ($LASTEXITCODE -ne 0) { throw "根目录测试启动器构建失败" }
}

if ($SkipInstaller) {
    Write-Host "已跳过安装器（-SkipInstaller）。" -ForegroundColor Yellow
    exit 0
}

Write-Host "== 5/5 构建 Inno Setup 安装包 ==" -ForegroundColor Cyan
$iscc = $null
$candidates = @(
    "C:\Program Files (x86)\Inno Setup 7\ISCC.exe",
    "C:\Program Files\Inno Setup 7\ISCC.exe",
    "D:\Program Files\Inno Setup 7\ISCC.exe",
    "D:\Program Files (x86)\Inno Setup 7\ISCC.exe",
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 7\ISCC.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)
foreach ($candidate in $candidates) {
    if (Test-Path -LiteralPath $candidate) { $iscc = $candidate; break }
}
if (-not $iscc) {
    $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($cmd) { $iscc = $cmd.Source }
}
if (-not $iscc) {
    $message = "未找到 ISCC.exe（Inno Setup 7）；请安装 Inno Setup 后重新运行，或手动执行 installer\SpellCardCodex.iss。"
    if ($RequireInstaller) { throw $message }
    Write-Warning $message
    exit 0
}
Push-Location (Join-Path $root "installer")
try {
    & $iscc "SpellCardCodex.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup 构建失败（退出码 $LASTEXITCODE）" }
} finally {
    Pop-Location
}
Write-Host "OK  安装包在 installer\Output" -ForegroundColor Green
$setup = Join-Path $root "installer\Output\SpellCardCodex-Setup-2.0.0.exe"
if (-not (Test-Path -LiteralPath $setup)) {
    throw "Inno Setup 报告成功，但没有找到安装包：$setup"
}
$sha256 = (Get-FileHash -LiteralPath $setup -Algorithm SHA256).Hash.ToLowerInvariant()
$shaFile = "$setup.sha256"
[System.IO.File]::WriteAllText(
    $shaFile,
    "$sha256  $([System.IO.Path]::GetFileName($setup))`n",
    [System.Text.Encoding]::ASCII
)
Write-Host "OK  SHA256 文件：$shaFile" -ForegroundColor Green
