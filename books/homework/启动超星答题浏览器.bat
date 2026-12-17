@echo off
chcp 65001 >nul
rem 符卡作业簿 · 超星学习通（实验室项目）答题浏览器
rem 独立 profile 与独立调试端口，不与 Pearson 的登录态混在一起。
rem 第一次打开后请自己手动登录学习通；本程序不保存学习通密码或 Cookie。
setlocal

set "PORT=%SCH_BARRIER_PORT%"
if "%PORT%"=="" set "PORT=9223"
set "PROFILE=%LOCALAPPDATA%\SpellCardHomework\browser-profile-chaoxing"

set "URL=%SCH_START_URL%"
if not defined URL set "URL=https://i.chaoxing.com/base"

set "BROWSER=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not exist "%BROWSER%" set "BROWSER=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if not exist "%BROWSER%" set "BROWSER=%ProgramFiles(x86)%\Microsoft\Edge Beta\Application\msedge.exe"
if not exist "%BROWSER%" set "BROWSER=%ProgramFiles%\Microsoft\Edge Beta\Application\msedge.exe"
if not exist "%BROWSER%" set "BROWSER=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%BROWSER%" set "BROWSER=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"

if not exist "%BROWSER%" (
  echo.
  echo   没找到 Edge / Chrome。
  echo   装好浏览器再试，或者手动执行：
  echo   msedge.exe --user-data-dir="%%LOCALAPPDATA%%\SpellCardHomework\browser-profile-chaoxing" --remote-debugging-port=9223 https://i.chaoxing.com/base
  echo.
  exit /b 1
)

if not exist "%LOCALAPPDATA%\SpellCardHomework" mkdir "%LOCALAPPDATA%\SpellCardHomework" >nul 2>nul
> "%LOCALAPPDATA%\SpellCardHomework\barrier.port" echo %PORT%

echo 正在启动超星学习通答题浏览器（实验室项目，调试端口 %PORT%）…
start "" "%BROWSER%" --user-data-dir="%PROFILE%" --remote-debugging-port=%PORT% --no-first-run --no-default-browser-check --disable-sync "%URL%"
exit /b 0
