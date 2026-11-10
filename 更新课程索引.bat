@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%PY%" (
    where python >nul 2>nul
    if %errorlevel%==0 set "PY=python"
)
if "%PY%"=="python" (
    python "生成课程索引.py"
) else (
    "%PY%" "生成课程索引.py"
)
echo.
echo 完成。回到考公助手，点“课程库 → 刷新状态”即可看到新增内容。
pause
