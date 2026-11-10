# -*- coding: utf-8 -*-
"""打包免安装绿色版（PyInstaller onedir）

产物：dist\\考公学习助手\\ —— 整个目录拷给别人，双击 考公学习助手.exe 就能用，
对方不需要装 Python；VLC / ffmpeg / 语音模型一起带走。

用法：双击「打包免安装版.bat」。
建议打包前先跑一遍「准备运行环境.bat」，把 运行库/ 和 缓存/whisper 补齐。
"""
import os
import shutil
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
NAME = "考公学习助手"
DIST = os.path.join(BASE, "dist", NAME)

# 需要跟着 exe 走的数据（相对 BASE）
COPY_FILES = ["plan.json", "course_index.json", "data.json", "lecture_meta.json",
              "knowledge.json", "quiz.json", "quiz_hn.json", "advice.json",
              "note_lib.py", "准备运行环境.py"]
COPY_DIRS = [("转写", "转写"), ("资料", "资料"),
             ("运行库", "运行库"), (os.path.join("缓存", "whisper"), os.path.join("缓存", "whisper"))]
SKIP_IN_DIRS = {"__pycache__", "90-图片", "_logs"}


def say(msg):
    print(msg, flush=True)


def ensure_pyinstaller():
    try:
        import PyInstaller  # noqa: F401
        return True
    except Exception:
        pass
    say("[安装] 缺少 PyInstaller，正在安装…")
    r = subprocess.call([sys.executable, "-m", "pip", "install", "pyinstaller",
                         "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"])
    return r == 0


def build():
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
           "--windowed", "--onedir", "--name", NAME,
           "--hidden-import", "transcribe", "--hidden-import", "生成课程索引",
           "--hidden-import", "note_lib",
           "--exclude-module", "onnxruntime", "--exclude-module", "tensorflow",
           "--exclude-module", "PIL", "--exclude-module", "matplotlib",
           "--exclude-module", "torch", "--exclude-module", "pandas",
           "--exclude-module", "imageio_ffmpeg", "--exclude-module", "imageio",
           os.path.join(BASE, "app_qt.py")]
    say("[打包] " + " ".join(cmd[-4:]))
    return subprocess.call(cmd, cwd=BASE) == 0


def copytree(src, dst):
    for cur, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_IN_DIRS]
        rel = os.path.relpath(cur, src)
        out = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(out, exist_ok=True)
        for f in files:
            try:
                shutil.copy2(os.path.join(cur, f), os.path.join(out, f))
            except Exception:
                pass


def main():
    if not os.path.isdir(os.path.join(BASE, "运行库")):
        say("[提示] 没找到 运行库/，打出来的包在别人机器上需要另装 VLC 和 ffmpeg。")
    if not ensure_pyinstaller():
        say("[FAIL] PyInstaller 安装失败")
        return 1
    if not build():
        say("[FAIL] 打包失败，请看上方 PyInstaller 报错")
        return 1
    say("[复制] 数据与运行库")
    os.makedirs(DIST, exist_ok=True)
    for f in COPY_FILES:
        p = os.path.join(BASE, f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(DIST, f))
    for src, rel in COPY_DIRS:
        p = os.path.join(BASE, src)
        if os.path.isdir(p):
            copytree(p, os.path.join(DIST, rel))
    say("-" * 56)
    say("完成：%s" % DIST)
    say("把整个「%s」文件夹压缩发给别人，双击里面的 %s.exe 即可。" % (NAME, NAME))
    return 0


if __name__ == "__main__":
    sys.exit(main())
