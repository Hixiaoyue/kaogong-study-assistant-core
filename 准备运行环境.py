# -*- coding: utf-8 -*-
"""一键准备运行环境（免安装）

把软件需要的三样东西下载到程序目录，之后就能离线用：
  运行库/ffmpeg/ffmpeg.exe   音视频解码（转写用）
  运行库/vlc/libvlc.dll      播放器内核
  缓存/whisper/faster-whisper-small  语音识别模型

国内直连 GitHub / HuggingFace 常常超时，脚本默认走镜像；失败会给出可手动下载的地址。
用法：双击「准备运行环境.bat」，或在设置面板点「一键准备运行库」。
"""
import os
import shutil
import sys
import urllib.request
import zipfile

BASE = os.path.dirname(os.path.abspath(__file__))
RT = os.path.join(BASE, "运行库")
CACHE = os.path.join(BASE, "缓存", "whisper")
TMP = os.path.join(BASE, "缓存", "_download")

FFMPEG_URLS = [
    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    "https://mirrors.tuna.tsinghua.edu.cn/github-release/BtbN/FFmpeg-Builds/latest/"
    "ffmpeg-master-latest-win64-gpl.zip",
]
VLC_URLS = [
    "https://mirrors.tuna.tsinghua.edu.cn/videolan-ftp/vlc/3.0.21/win64/vlc-3.0.21-win64.zip",
    "https://ftp.halifax.rwth-aachen.de/videolan-ftp/vlc/3.0.21/win64/vlc-3.0.21-win64.zip",
    "https://get.videolan.org/vlc/3.0.21/win64/vlc-3.0.21-win64.zip",
]
MODEL_BASE = "https://hf-mirror.com/Systran/faster-whisper-small/resolve/main/"
MODEL_FILES = ["config.json", "model.bin", "tokenizer.json", "vocabulary.txt"]


def say(msg):
    print(msg, flush=True)


def download(url, dst, label=""):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        total = int(r.headers.get("Content-Length") or 0)
        got, last = 0, -1
        with open(dst, "wb") as f:
            while True:
                chunk = r.read(262144)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if total:
                    pct = int(got * 100 / total)
                    if pct != last and pct % 10 == 0:
                        last = pct
                        say("  %s %d%%（%.1f/%.1f MB）"
                            % (label or os.path.basename(dst), pct, got / 1048576.0, total / 1048576.0))
    return dst


def try_urls(urls, dst, label):
    for i, u in enumerate(urls):
        try:
            say("[下载] %s ← %s" % (label, u))
            return download(u, dst, label)
        except Exception as e:
            say("  失败：%s" % e)
            if i == len(urls) - 1:
                return ""
    return ""


def prep_ffmpeg():
    exe = os.path.join(RT, "ffmpeg", "ffmpeg.exe")
    if os.path.exists(exe):
        say("[OK] ffmpeg 已存在")
        return True
    os.makedirs(TMP, exist_ok=True)
    zp = os.path.join(TMP, "ffmpeg.zip")
    if not try_urls(FFMPEG_URLS, zp, "ffmpeg"):
        say("[FAIL] ffmpeg 下载失败，可手动安装 ffmpeg 并加入 PATH")
        return False
    say("[解压] ffmpeg")
    out = os.path.join(RT, "ffmpeg")
    os.makedirs(out, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        for n in z.namelist():
            base = os.path.basename(n)
            if base in ("ffmpeg.exe", "ffprobe.exe"):
                with z.open(n) as src, open(os.path.join(out, base), "wb") as dst:
                    shutil.copyfileobj(src, dst)
    os.remove(zp)
    say("[OK] ffmpeg → %s" % out)
    return os.path.exists(exe)


def prep_vlc():
    dll = os.path.join(RT, "vlc", "libvlc.dll")
    if os.path.exists(dll):
        say("[OK] VLC 已存在")
        return True
    # 本机已装 64 位 VLC → 直接复制为便携版（最稳，不用下载）
    for src in (r"C:\Program Files\VideoLAN\VLC", r"C:\Program Files (x86)\VideoLAN\VLC"):
        if os.path.exists(os.path.join(src, "libvlc.dll")):
            say("[复制] 检测到本机已装 VLC，直接做成便携版 ← %s" % src)
            shutil.rmtree(os.path.join(RT, "vlc"), ignore_errors=True)
            shutil.copytree(src, os.path.join(RT, "vlc"))
            say("[OK] VLC → %s" % os.path.join(RT, "vlc"))
            return os.path.exists(dll)
    os.makedirs(TMP, exist_ok=True)
    zp = os.path.join(TMP, "vlc.zip")
    ok = try_urls(VLC_URLS, zp, "VLC")
    if ok:
        with open(zp, "rb") as f:
            magic = f.read(2)
        if magic != b"PK":  # 有的站点返回 HTML 跳转页而不是 zip
            say("  下载到的不是 zip 包（可能被劫持成网页），换源重试")
            ok = ""
    if not ok:
        say("[FAIL] VLC 下载失败，请手动安装 64 位 VLC（https://www.videolan.org/vlc/）")
        return False
    say("[解压] VLC")
    tmpdir = os.path.join(TMP, "vlc")
    shutil.rmtree(tmpdir, ignore_errors=True)
    with zipfile.ZipFile(zp) as z:
        z.extractall(tmpdir)
    inner = tmpdir
    for name in os.listdir(tmpdir):
        p = os.path.join(tmpdir, name)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, "vlc.exe")):
            inner = p
            break
    shutil.rmtree(os.path.join(RT, "vlc"), ignore_errors=True)
    shutil.move(inner, os.path.join(RT, "vlc"))
    shutil.rmtree(tmpdir, ignore_errors=True)
    os.remove(zp)
    say("[OK] VLC → %s" % os.path.join(RT, "vlc"))
    return os.path.exists(dll)


def prep_model():
    out = os.path.join(CACHE, "faster-whisper-small")
    need = [f for f in MODEL_FILES if not os.path.exists(os.path.join(out, f))]
    if not need:
        say("[OK] 语音模型已存在")
        return True
    say("[下载] 语音模型 small（约 460MB，只下一次）")
    for f in need:
        dst = os.path.join(out, f)
        if not try_urls([MODEL_BASE + f], dst, f):
            say("[FAIL] 模型文件 %s 下载失败；可在有网时重跑本脚本" % f)
            return False
    say("[OK] 语音模型 → %s" % out)
    return True


def main():
    say("=" * 56)
    say("考公学习助手 · 运行环境准备")
    say("目标目录：%s" % BASE)
    say("=" * 56)
    ok = [prep_ffmpeg(), prep_vlc(), prep_model()]
    shutil.rmtree(TMP, ignore_errors=True)
    say("-" * 56)
    say("ffmpeg %s ／ VLC %s ／ 语音模型 %s"
        % tuple("OK" if x else "缺失" for x in ok))
    if all(ok):
        say("全部就绪，双击「启动考公助手.bat」即可离线使用。")
    else:
        say("有项目缺失，可重新运行本脚本，或按上面的提示手动安装。")
    try:
        input("\n按回车关闭窗口…")
    except EOFError:
        pass
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
