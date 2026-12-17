param(
    [string]$Python = "python",
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$book = Join-Path $root "books\lexicon"

if (-not (Test-Path -LiteralPath $book)) {
    throw "找不到符卡单词簿目录：$book"
}

Write-Host "== 构建 SpellCardLexicon.exe ==" -ForegroundColor Cyan
Push-Location $book
try {
    $args = @("-m", "PyInstaller", "--noconfirm")
    if ($Clean) { $args += "--clean" }
    $args += "SpellCardLexicon.spec"
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建单词簿失败（退出码 $LASTEXITCODE）" }
} finally {
    Pop-Location
}

$dist = Join-Path $book "dist\SpellCardLexicon\SpellCardLexicon.exe"
if (-not (Test-Path -LiteralPath $dist)) {
    throw "构建完成但没有找到：$dist"
}
Write-Host "OK  $dist" -ForegroundColor Green
