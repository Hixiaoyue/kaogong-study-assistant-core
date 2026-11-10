@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在准备运行环境（ffmpeg / VLC / 语音模型），首次约 600MB，请保持网络畅通…
python "%~dp0准备运行环境.py"
if errorlevel 1 (
  echo.
  echo 有项目没装好，详见上方提示。
)
pause
