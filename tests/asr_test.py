# -*- coding: utf-8 -*-
"""端到端验证：截 90 秒音频 → faster-whisper → SRT；不写入正式转写目录。"""
import os
import subprocess
import sys
import time

APP = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP)
os.chdir(APP)

import transcribe

course = transcribe.load_course()
first = transcribe.all_items(course)[0]
video = transcribe.video_path(first, course)
print("VIDEO:", video, os.path.exists(video), flush=True)

ffmpeg, ffprobe = transcribe.find_ffmpeg()
print("FFMPEG:", ffmpeg, flush=True)
print("FFPROBE:", ffprobe or "无（不影响）", flush=True)

tmp = os.path.join(APP, "缓存", "_test")
os.makedirs(tmp, exist_ok=True)
clip = os.path.join(tmp, "clip.mp4")
if not os.path.exists(clip):
    subprocess.run([ffmpeg, "-y", "-v", "error", "-ss", "600", "-t", "90",
                    "-i", video, "-c", "copy", clip], timeout=300)
print("CLIP:", os.path.exists(clip), os.path.getsize(clip) if os.path.exists(clip) else 0, flush=True)

# 假 item：走同一个转写函数，但输出到 转写/_selftest/99.srt
item = {"subject": "_selftest", "subject_name": "自测", "no": 99, "part": "", "video": clip}
course2 = {"root": ""}
t0 = time.time()
ok = transcribe.transcribe_one(item, course2, "small", overwrite=True)
print("RESULT:", ok, "耗时 %.1f 秒" % (time.time() - t0), flush=True)
srt = transcribe.srt_path(item)
if os.path.exists(srt):
    segs = transcribe.parse_srt(srt)
    print("SEGS:", len(segs), flush=True)
    for s in segs[:6]:
        print("  %.1f-%.1f %s" % (s["start"], s["end"], s["text"]), flush=True)
print("SELFTEST_DONE", flush=True)
