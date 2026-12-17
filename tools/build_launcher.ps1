# Build the lightweight root test launcher (like the original 符卡作业簿.exe).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path -LiteralPath $csc)) {
    $csc = Join-Path $env:WINDIR "Microsoft.NET\Framework\v4.0.30319\csc.exe"
}
if (-not (Test-Path -LiteralPath $csc)) {
    throw "找不到 .NET Framework 4 C# 编译器 csc.exe"
}
$out = Join-Path $root "SpellCardCodex.exe"
$icon = Join-Path $root "assets\codex\icon.ico"
$args = @(
    "/nologo", "/target:winexe",
    "/out:$out",
    "/r:System.Windows.Forms.dll",
    (Join-Path $PSScriptRoot "launcher.cs")
)
if (Test-Path -LiteralPath $icon) {
    $args = @("/nologo", "/target:winexe", "/out:$out", "/win32icon:$icon", "/r:System.Windows.Forms.dll", (Join-Path $PSScriptRoot "launcher.cs"))
}
& $csc @args
if ($LASTEXITCODE -ne 0) { throw "根目录启动器编译失败（退出码 $LASTEXITCODE）" }
Write-Host "OK $out" -ForegroundColor Green
