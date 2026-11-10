# -*- coding: utf-8 -*-
"""本地视频转写：ffmpeg 抽音频 + faster-whisper 出 SRT/TXT。

用法：
  python transcribe.py --check
  python transcribe.py --lecture zl:1
  python transcribe.py --week 1
  python transcribe.py --all --limit 3
  python transcribe.py --import-srt 某字幕.srt --lecture zl:1

界面通过读取 stdout 里的 [PROGRESS] 行显示进度。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
COURSE_FILE = os.path.join(BASE, "course_index.json")
PLAN_FILE = os.path.join(BASE, "plan.json")
TRANSCRIPT_DIR = os.path.join(BASE, "转写")
CACHE_DIR = os.path.join(BASE, "缓存")
MODEL_DIR = os.path.join(CACHE_DIR, "whisper")
INDEX_FILE = os.path.join(TRANSCRIPT_DIR, "index.json")

TERMS = ("行测 资料分析 判断推理 言语理解 数量关系 常识判断 基期 现期 增长率 增长量 "
         "比重 平均数 倍数 同比 环比 尾数法 截位直除 百化分 拆分法 充分条件 必要条件 "
         "加强 削弱 论点 论据 类比推理 图形推理 定义判断 逻辑填空 片段阅读 主旨 意图")

# HuggingFace 不通时的国内镜像（ModelScope 上的 CTranslate2 转换版）
MS_REPOS = {
    "tiny": "pengzhendong/faster-whisper-tiny",
    "base": "pengzhendong/faster-whisper-base",
    "small": "pengzhendong/faster-whisper-small",
    "medium": "pengzhendong/faster-whisper-medium",
}
MS_FILES = ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")


LOG_FH = None


def say(msg):
    print(msg, flush=True)
    if LOG_FH:
        try:
            LOG_FH.write("%s %s\n" % (datetime.now().strftime("%H:%M:%S"), msg))
            LOG_FH.flush()
        except Exception:
            pass


def progress(pct, note=""):
    say("[PROGRESS] %d %s" % (int(max(0, min(100, pct))), note))


def find_ffmpeg():
    # 免安装版优先用自带运行库
    bundled = os.path.join(BASE, "运行库", "ffmpeg", "ffmpeg.exe")
    if os.path.exists(bundled):
        fp = os.path.join(os.path.dirname(bundled), "ffprobe.exe")
        return bundled, (fp if os.path.exists(fp) else "")
    exe = shutil.which("ffmpeg")
    if exe:
        return exe, (shutil.which("ffprobe") or "")
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe, (shutil.which("ffprobe") or "")
    except Exception:
        pass
    roots = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages"),
        r"C:\ffmpeg", r"C:\Program Files\ffmpeg",
    ]
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for dirpath, _dirs, files in os.walk(root):
            if "ffmpeg.exe" in files:
                ff = os.path.join(dirpath, "ffmpeg.exe")
                fp = os.path.join(dirpath, "ffprobe.exe")
                os.environ["PATH"] = dirpath + os.pathsep + os.environ.get("PATH", "")
                return ff, (fp if os.path.exists(fp) else "")
    return "", ""


def load_index():
    if os.path.exists(INDEX_FILE):
        try:
            with open(INDEX_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_index(idx):
    os.makedirs(TRANSCRIPT_DIR, exist_ok=True)
    with open(INDEX_FILE, "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False, indent=1)


class _FileLock:
    """多进程并行转写时，保护 index.json 与清单文件的读改写。"""

    def __init__(self):
        self.path = os.path.join(TRANSCRIPT_DIR, ".lock")

    def __enter__(self):
        os.makedirs(TRANSCRIPT_DIR, exist_ok=True)
        for _ in range(600):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                return self
            except FileExistsError:
                time.sleep(0.2)
        return self

    def __exit__(self, *a):
        try:
            os.remove(self.path)
        except Exception:
            pass


def write_manifest(course, idx=None):
    """生成 转写/字幕清单.md + .csv：科目、第几讲、标题、对应视频、字幕文件。"""
    idx = idx or load_index()
    rows = []
    for it in all_items(course):
        srt = find_srt(it)
        rec = idx.get(it.get("video", "")) or {}
        lines = int(rec.get("lines") or 0) if srt else 0
        if srt and not lines:
            try:
                lines = len(parse_srt(srt))
            except Exception:
                lines = 0
        rows.append({
            "subject": it.get("subject_name", ""),
            "label": lecture_label(it),
            "title": it.get("title", ""),
            "video": it.get("video", ""),
            "srt": os.path.relpath(srt, TRANSCRIPT_DIR) if srt else "",
            "lines": lines,
            "status": "已完成" if srt else "待转写",
        })
    md = ["# 字幕清单", "",
          "共 %d 讲，已完成 %d 讲。" % (len(rows), sum(1 for r in rows if r["srt"])), "",
          "| 科目 | 讲次 | 标题 | 对应视频 | 字幕文件 | 句数 | 状态 |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        md.append("| %s | %s | %s | %s | %s | %d | %s |" % (
            r["subject"], r["label"], r["title"].replace("|", "｜"),
            r["video"].replace("|", "｜"), r["srt"].replace("|", "｜"),
            r["lines"], r["status"]))
    with open(os.path.join(TRANSCRIPT_DIR, "字幕清单.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    import csv
    with open(os.path.join(TRANSCRIPT_DIR, "字幕清单.csv"), "w", encoding="utf-8-sig",
              newline="") as f:
        w = csv.writer(f)
        w.writerow(["科目", "讲次", "标题", "对应视频", "字幕文件", "句数", "状态"])
        for r in rows:
            w.writerow([r["subject"], r["label"], r["title"], r["video"],
                        r["srt"], r["lines"], r["status"]])
    return rows


def rebuild_index(course):
    with _FileLock():
        idx = load_index()
        for it in all_items(course):
            srt = find_srt(it)
            if not srt:
                continue
            rec = dict(idx.get(it.get("video", "")) or {})
            if not rec.get("lines"):
                try:
                    rec["lines"] = len(parse_srt(srt))
                except Exception:
                    rec["lines"] = 0
            rec.update({
                "subject": it["subject"], "subject_name": it.get("subject_name", ""),
                "no": key_of(it), "label": lecture_label(it),
                "title": it.get("title", ""),
                "srt": os.path.relpath(srt, BASE),
                "txt": os.path.relpath(find_txt(it) or txt_path(it), BASE),
            })
            idx[it["video"]] = rec
        save_index(idx)
        write_manifest(course, idx)
        return idx


def load_course():
    with open(COURSE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def all_items(course):
    out = []
    for s in course.get("subjects", []):
        seq = 0
        for it in s.get("items", []):
            seq += 1
            rec = dict(it)
            rec["subject"] = s["key"]
            rec["subject_name"] = s["name"]
            rec["seq"] = seq
            out.append(rec)
    return out


def key_of(item):
    return "%s%s" % (item.get("no", 0), item.get("part") or "")


BAD_CHARS = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def safe(name, limit=60):
    s = BAD_CHARS.sub("-", str(name or "")).strip(" .-")
    s = re.sub(r"-{2,}", "-", s)
    return s[:limit]


def lecture_label(item):
    """第几讲（有上下集就带上），思维导图这类没讲次的按课次编号。"""
    no = item.get("no") or 0
    part = item.get("part") or ""
    if int(no) > 0:
        return "第%02d讲%s" % (int(no), part)
    return "第%02d课" % int(item.get("seq") or 0)


def subject_dir(item):
    return os.path.join(TRANSCRIPT_DIR, safe(item.get("subject_name") or item["subject"], 20))


def base_name(item):
    """文件名 = 第几讲 + 标题，保证打开文件就知道是哪一章的哪一篇。"""
    return "%s-%s" % (lecture_label(item), safe(item.get("title") or "未命名", 40))


def srt_path(item):
    return os.path.join(subject_dir(item), base_name(item) + ".srt")


def txt_path(item):
    return os.path.join(subject_dir(item), base_name(item) + ".txt")


def legacy_srt(item):
    return os.path.join(TRANSCRIPT_DIR, item["subject"], key_of(item) + ".srt")


def find_srt(item):
    """新命名优先，找不到再回退老的 科目/讲次.srt。"""
    for p in (srt_path(item), legacy_srt(item)):
        if os.path.exists(p):
            return p
    # item 没带 subject_name 时，按“第几讲-标题”在科目目录里兜底找
    import glob
    hits = glob.glob(os.path.join(TRANSCRIPT_DIR, "*", base_name(item) + ".srt"))
    return sorted(hits)[0] if hits else ""


def find_txt(item):
    srt = find_srt(item)
    if srt:
        p = os.path.splitext(srt)[0] + ".txt"
        if os.path.exists(p):
            return p
    p = os.path.splitext(legacy_srt(item))[0] + ".txt"
    return p if os.path.exists(p) else ""


def video_path(item, course):
    return os.path.join(course["root"], item["video"])


# ---------------- SRT 工具 ----------------
TS = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")

_CC = None


def _norm(text):
    """whisper 偶尔输出繁体，统一转简体；opencc 缺失时原样返回。"""
    global _CC
    if _CC is None:
        try:
            from opencc import OpenCC
            _CC = OpenCC("t2s")
        except Exception:
            _CC = False
    if _CC:
        try:
            return _CC.convert(text)
        except Exception:
            return text
    return text


def srt_ts(sec):
    if sec < 0:
        sec = 0
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def parse_srt(path):
    """返回 [{start: 秒, end: 秒, text: str}]"""
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        raw = f.read()
    blocks = re.split(r"\n\s*\n", raw.replace("\r\n", "\n").replace("\r", "\n"))
    out = []
    for b in blocks:
        lines = [x for x in b.split("\n") if x.strip() != ""]
        if not lines:
            continue
        ts_line = ""
        body = []
        for ln in lines:
            if "-->" in ln:
                ts_line = ln
            elif ts_line:
                body.append(ln.strip())
        if "-->" not in ts_line:
            # 无时间轴（纯文本）就整块当一句
            out.append({"start": 0.0, "end": 0.0, "text": " ".join(lines)})
            continue
        m = TS.findall(ts_line.split("-->")[0])
        m2 = TS.findall(ts_line.split("-->")[1]) if "-->" in ts_line else []
        if not m or not m2:
            continue
        a = m[0]
        b2 = m2[0]
        start = int(a[0]) * 3600 + int(a[1]) * 60 + int(a[2]) + int(a[3].ljust(3, "0")) / 1000
        end = int(b2[0]) * 3600 + int(b2[1]) * 60 + int(b2[2]) + int(b2[3].ljust(3, "0")) / 1000
        txt = re.sub(r"<[^>]+>", "", "".join(body)).strip()
        if txt:
            out.append({"start": start, "end": end, "text": txt})
    return out


def dump_srt(segments):
    buf = []
    for i, seg in enumerate(segments, 1):
        buf.append(str(i))
        buf.append("%s --> %s" % (srt_ts(seg["start"]), srt_ts(seg["end"])))
        buf.append(_norm(seg["text"].strip()))
        buf.append("")
    return "\n".join(buf)


def dump_txt(segments):
    return "\n".join(_norm(seg["text"].strip()) for seg in segments if seg["text"].strip())


# ---------------- 转写 ----------------
def probe_duration(ffprobe, video):
    if not ffprobe:
        return 0.0
    try:
        out = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", video],
            capture_output=True, text=True, timeout=60)
        return float((out.stdout or "0").strip() or 0)
    except Exception:
        return 0.0


def fetch_model_from_modelscope(size, target):
    """从 ModelScope 拉 CTranslate2 模型文件，返回本地目录；失败返回 ""。"""
    import urllib.request
    rid = MS_REPOS.get(size)
    if not rid:
        return ""
    os.makedirs(target, exist_ok=True)
    for fn in MS_FILES:
        dst = os.path.join(target, fn)
        if os.path.exists(dst) and os.path.getsize(dst) > 1024:
            continue
        url = ("https://www.modelscope.cn/api/v1/models/%s/repo?Revision=master&FilePath=%s"
               % (rid, fn))
        say("[INFO] 从 ModelScope 下载 %s" % fn)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dst + ".part", "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    chunk = r.read(1024 * 512)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        progress(8 + got / total * 6, "下载模型 %d%%" % int(got / total * 100))
            os.replace(dst + ".part", dst)
        except Exception as e:
            say("[WARN] 下载 %s 失败：%s" % (fn, e))
            return ""
    return target if os.path.exists(os.path.join(target, "model.bin")) else ""


def load_model(size, threads=None):
    """先试 HuggingFace（含 hf-mirror），失败再用 ModelScope 镜像。"""
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    from faster_whisper import WhisperModel
    n = int(threads or max(4, min(20, os.cpu_count() or 8)))
    local = os.path.join(MODEL_DIR, "faster-whisper-" + size)
    if os.path.exists(os.path.join(local, "model.bin")):
        return WhisperModel(local, device="cpu", compute_type="int8", cpu_threads=n)
    os.makedirs(MODEL_DIR, exist_ok=True)
    try:
        return WhisperModel(size, device="cpu", compute_type="int8",
                            cpu_threads=n, download_root=MODEL_DIR)
    except Exception as e:
        say("[WARN] HuggingFace 不可用：%s" % str(e)[:120])
    progress(8, "改用 ModelScope 下载模型")
    path = fetch_model_from_modelscope(size, local)
    if not path:
        raise RuntimeError("模型下载失败：HF 与 ModelScope 都不通。"
                           "可手动下载 faster-whisper-%s 到 %s，或用 --import-srt 导入字幕。" % (size, local))
    return WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=n)


def extract_audio(ffmpeg, video, wav, start=0.0):
    cmd = [ffmpeg, "-y", "-v", "error"]
    if start > 0:
        cmd += ["-ss", "%.2f" % start]
    cmd += ["-i", video, "-vn", "-ac", "1",
            "-ar", "16000", "-acodec", "pcm_s16le", wav]
    subprocess.run(cmd, capture_output=True, timeout=3600)
    return os.path.exists(wav) and os.path.getsize(wav) > 1024


def build_notes(item):
    """转写完立刻提炼本讲重点，写入 缓存/lecture_notes.json。"""
    try:
        import notes_build
        meta = load_json_file(os.path.join(BASE, "lecture_meta.json"), {})
        idx = load_index()
        res = notes_build.build_for_item(item, meta, idx)
        if not res:
            return False
        out = os.path.join(CACHE_DIR, "lecture_notes.json")
        with _FileLock():
            store = load_json_file(out, {})
            store[item["video"]] = res
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(out, "w", encoding="utf-8") as f:
                json.dump(store, f, ensure_ascii=False, indent=1)
        say("[NOTES] 重点 %d / 难点 %d / 口诀 %d（%s）" % (
            len(res.get("keypoints", [])), len(res.get("difficulties", [])),
            len(res.get("formulas", [])), res.get("by", "rule")))
        return True
    except Exception as e:
        say("[WARN] 提炼重点失败：%s" % e)
        return False


def load_json_file(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def migrate_legacy(course):
    """把老的 科目/讲次.srt 改成 科目名/第几讲-标题.srt，方便按章节认文件。"""
    moved = 0
    for it in all_items(course):
        old = legacy_srt(it)
        new = srt_path(it)
        if not os.path.exists(old) or old == new or os.path.exists(new):
            continue
        os.makedirs(os.path.dirname(new), exist_ok=True)
        try:
            shutil.move(old, new)
            old_txt = os.path.splitext(old)[0] + ".txt"
            if os.path.exists(old_txt):
                shutil.move(old_txt, txt_path(it))
            say("[MOVE] %s -> %s" % (os.path.relpath(old, BASE), os.path.relpath(new, BASE)))
            moved += 1
        except Exception as e:
            say("[WARN] 改名失败 %s：%s" % (old, e))
    return moved


def transcribe_one(item, course, model_size="small", overwrite=False, threads=None,
                   notes=True):
    ffmpeg, ffprobe = find_ffmpeg()
    if not ffmpeg:
        say("[ERROR] 没找到 ffmpeg，请先安装：winget install Gyan.FFmpeg")
        return False
    video = video_path(item, course)
    if not os.path.exists(video):
        say("[ERROR] 视频不存在：%s" % video)
        return False
    srt = find_srt(item) or srt_path(item)
    if os.path.exists(srt) and not overwrite:
        say("[SKIP] 已有字幕：%s" % srt)
        progress(100, "已存在")
        return True

    os.makedirs(os.path.dirname(srt), exist_ok=True)
    os.makedirs(CACHE_DIR, exist_ok=True)
    partial = srt + ".part"
    if overwrite:
        for p in (srt, partial):
            if os.path.exists(p):
                os.remove(p)

    # 断点续转：.part 里已有的句子直接复用，从最后一句之后继续抽音频
    done_segs, resume_at = [], 0.0
    if not overwrite and os.path.exists(partial):
        done_segs = parse_srt(partial)
        if done_segs:
            resume_at = max(0.0, done_segs[-1]["end"] - 1.5)
            say("[INFO] 断点续转：已有 %d 句，从 %s 继续"
                % (len(done_segs), srt_ts(resume_at)))

    say("[INFO] %s %s %s（视频：%s）" % (
        item.get("subject_name", ""), lecture_label(item),
        item.get("title", ""), os.path.basename(video)))
    progress(2, "抽取音频")
    dur = probe_duration(ffprobe, video)
    tmpdir = tempfile.mkdtemp(prefix="kg_audio_")
    wav = os.path.join(tmpdir, "a.wav")
    t0 = time.time()
    try:
        if not extract_audio(ffmpeg, video, wav, resume_at):
            say("[ERROR] 音频抽取失败：%s" % video)
            return False
        if not dur:
            # 没有 ffprobe 时用 16kHz/16bit 单声道 wav 体积估算（含已转部分）
            try:
                dur = resume_at + os.path.getsize(wav) / 32000.0
            except Exception:
                dur = 0
        progress(8, "加载模型")
        try:
            model = load_model(model_size, threads)
        except Exception as e:
            say("[ERROR] 模型加载失败：%s" % e)
            return False

        say("[INFO] 开始识别（%s，约 %.0f 分钟音频）" % (model_size, dur / 60 if dur else 0))
        new_segs = []
        gen, info = model.transcribe(
            wav, language="zh", vad_filter=True, beam_size=5,
            initial_prompt=TERMS,
            condition_on_previous_text=False)
        total = dur or (resume_at + (getattr(info, "duration", 0) or 0))
        for seg in gen:
            new_segs.append({"start": float(seg.start) + resume_at,
                             "end": float(seg.end) + resume_at,
                             "text": (seg.text or "").strip()})
            if total and new_segs and len(new_segs) % 5 == 0:
                pct = 10 + min(85, new_segs[-1]["end"] / total * 85)
                progress(pct, "识别中 %d 句" % (len(done_segs) + len(new_segs)))
            if new_segs and len(new_segs) % 50 == 0:
                with open(partial, "w", encoding="utf-8") as f:
                    f.write(dump_srt(done_segs + new_segs))

        segments = done_segs + new_segs
        if not segments:
            say("[ERROR] 没有识别出文字，可能视频无音轨")
            return False
        with open(srt, "w", encoding="utf-8") as f:
            f.write(dump_srt(segments))
        header = ("# %s %s %s\n# 对应视频：%s\n# 字幕句数：%d  生成：%s\n\n" % (
            item.get("subject_name", ""), lecture_label(item), item.get("title", ""),
            item.get("video", ""), len(segments),
            datetime.now().strftime("%Y-%m-%d %H:%M")))
        with open(txt_path(item), "w", encoding="utf-8") as f:
            f.write(header + dump_txt(segments))
        try:
            os.remove(partial)
        except Exception:
            pass
        try:
            rebuild_index(course)
        except Exception as e:
            say("[WARN] 重建清单失败：%s" % e)
        if notes:
            build_notes(item)
        progress(100, "完成")
        say("[DONE] %s（%d 句，用时 %.0f 秒）" % (srt, len(segments), time.time() - t0))
        return True
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def import_srt(src, item):
    if not os.path.exists(src):
        say("[ERROR] 找不到字幕文件：%s" % src)
        return False
    segs = parse_srt(src)
    if not segs:
        say("[ERROR] 字幕解析为空：%s" % src)
        return False
    dst = srt_path(item)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    with open(txt_path(item), "w", encoding="utf-8") as f:
        f.write(dump_txt(segs))
    try:
        rebuild_index(load_course())
    except Exception:
        pass
    say("[DONE] 已导入 %s（%d 句）" % (dst, len(segs)))
    return True


# ---------------- 任务选择 ----------------
def pick_items(course, lecture=None, week=None, limit=None):
    items = all_items(course)
    if lecture:
        sub, _, no = lecture.partition(":")
        part = ""
        m = re.match(r"^(\d+)([上下]?)$", no.strip())
        if m:
            no, part = m.group(1), m.group(2)
        sel = [it for it in items if it["subject"] == sub and str(it.get("no")) == str(no)
               and (it.get("part") or "") == part]
        if not sel:
            sel = [it for it in items if it["subject"] == sub and str(it.get("no")) == str(no)]
        return sel
    if week:
        with open(PLAN_FILE, "r", encoding="utf-8") as f:
            plan = json.load(f)
        w = plan["weeks"][int(week) - 1]
        lessons = w.get("lessons") or []
        sel = []
        for les in lessons:
            for it in items:
                if (it["subject"] == les.get("subject") and str(it.get("no")) == str(les.get("no"))
                        and (it.get("part") or "") == (les.get("part") or "")):
                    sel.append(it)
                    break
        return sel
    sel = items
    if limit:
        sel = sel[:int(limit)]
    return sel


def check():
    ok = True
    ffmpeg, ffprobe = find_ffmpeg()
    say("ffmpeg：%s" % (ffmpeg or "未安装（winget install Gyan.FFmpeg）"))
    ok = ok and bool(ffmpeg)
    try:
        import faster_whisper  # noqa: F401
        say("faster-whisper：已安装")
    except Exception as e:
        say("faster-whisper：未安装（pip install faster-whisper）%s" % e)
        ok = False
    try:
        import ctranslate2
        say("ctranslate2：%s" % getattr(ctranslate2, "__version__", "?"))
    except Exception:
        say("ctranslate2：缺失")
        ok = False
    say("模型目录：%s" % MODEL_DIR)
    say("字幕目录：%s" % TRANSCRIPT_DIR)
    free = shutil.disk_usage(BASE).free / 1024 ** 3
    say("磁盘剩余：%.1f GB" % free)
    if not os.path.exists(COURSE_FILE):
        say("course_index.json：缺失")
        ok = False
    say("结论：%s" % ("可以转写" if ok else "还缺依赖，见上面提示"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="本地课程转写为 SRT/TXT")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--lecture", help="科目:讲次，如 zl:1 或 zl_ss:3上")
    ap.add_argument("--week", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--first", action="store_true",
                    help="只转「最靠前的一讲未转写课程」，其余留给后台队列")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--model", default="small")
    ap.add_argument("--threads", type=int, default=0, help="单进程 CPU 线程数，并行时建议 6-8")
    ap.add_argument("--shard", help="并行分片 k/n，如 1/3 2/3 3/3")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--no-notes", action="store_true", help="只转字幕，不提炼重点")
    ap.add_argument("--import-srt", dest="import_srt")
    ap.add_argument("--log", help="同时把运行日志写到这个文件（便于后台跑）")
    ap.add_argument("--dry-run", action="store_true", help="只列出将要处理的讲次")
    args = ap.parse_args(argv)

    if args.log:
        global LOG_FH
        os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
        LOG_FH = open(args.log, "a", encoding="utf-8")

    if args.check:
        return check()
    if not os.path.exists(COURSE_FILE):
        say("[ERROR] 缺少 course_index.json")
        return 2
    course = load_course()
    items = pick_items(course, args.lecture, args.week, args.limit if not args.all else None)
    if args.first:
        # 首讲优先：按课程顺序找第一条还没有字幕的，转完就能开学
        pending = [it for it in items if args.overwrite or not find_srt(it)]
        if not pending:
            say("[ALLDONE] 所有讲次都已转写，无需处理")
            return 0
        items = pending[:1]
        say("[INFO] 首讲优先：%s %s %s"
            % (items[0].get("subject_name", ""), lecture_label(items[0]),
               items[0].get("title", "")))
    if args.shard and not args.lecture:
        k, _, n = args.shard.partition("/")
        k, n = int(k), int(n)
        allsel = pick_items(course, None, None, None)
        items = allsel[k - 1::n]
        say("[INFO] 分片 %d/%d：共 %d 讲中的第 %s 组（%d 讲）"
            % (k, n, len(allsel), k, len(items)))
    if not items:
        say("[ERROR] 没有匹配到讲次")
        return 2
    if args.import_srt:
        if len(items) != 1:
            say("[ERROR] --import-srt 需要配合 --lecture 指定唯一讲次")
            return 2
        return 0 if import_srt(args.import_srt, items[0]) else 1

    if args.dry_run:
        for i, it in enumerate(items, 1):
            say("%3d. %s %s %s  [%s]" % (
                i, it.get("subject_name", ""), lecture_label(it), it.get("title", ""),
                "已有" if find_srt(it) else "待转"))
        say("[DRYRUN] 共 %d 讲" % len(items))
        return 0
    try:
        with _FileLock():
            migrate_legacy(course)
            write_manifest(course)
    except Exception:
        pass
    say("[INFO] 共 %d 讲待处理（模型 %s，线程 %s）"
        % (len(items), args.model, args.threads or "auto"))
    done = 0
    for i, it in enumerate(items, 1):
        progress(0, "第 %d/%d 讲：%s %s" % (i, len(items), it.get("subject_name", ""),
                                            lecture_label(it)))
        if transcribe_one(it, course, args.model, args.overwrite, args.threads or None,
                          not args.no_notes):
            done += 1
    try:
        rebuild_index(course)
    except Exception:
        pass
    say("[ALLDONE] 成功 %d / %d" % (done, len(items)))
    return 0 if done == len(items) else 1


if __name__ == "__main__":
    sys.exit(main())
