@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在打包免安装绿色版，首次会自动安装 PyInstaller，请稍候…
python "%~dp0打包免安装版.py"
pause
