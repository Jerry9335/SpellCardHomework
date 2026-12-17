$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$candidates = @(
    "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
    "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
)
$csc = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $csc) {
    throw "找不到 .NET Framework 4 的 csc.exe，无法编译启动器。"
}

$out = Join-Path $root "符卡单词簿.exe"
$source = Join-Path $PSScriptRoot "launcher.cs"
$icon = Join-Path $root "assets\icon.ico"

& $csc /nologo /target:winexe /optimize+ /codepage:65001 `
    "/out:$out" "/win32icon:$icon" /reference:System.Windows.Forms.dll $source
if ($LASTEXITCODE -ne 0) {
    throw "启动器编译失败，csc 退出码：$LASTEXITCODE"
}
Write-Host "已生成：$out"
