# -*- coding: utf-8 -*-
"""v4 学习台 / 笔记 / 自测 功能测试（不动真实学习数据）"""
import importlib.util
import io
import os
import shutil
import sys
import tkinter as tk

APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read() if os.path.exists(data_path) else None
notes_cache_path = os.path.join(APP_DIR, "缓存", "lecture_notes.json")
notes_cache_backup = io.open(notes_cache_path, encoding="utf-8").read() if os.path.exists(notes_cache_path) else None

# 不真的拉起 VLC 播放
import player
player.VideoPane.load = lambda self, path, start_ms=0: True
player.VideoPane.toggle = lambda self: None
player.VideoPane.duration = lambda self: 7200000
player.VideoPane.position_ms = lambda self: 0

spec = importlib.util.spec_from_file_location("kaogong_app", os.path.join(APP_DIR, "app.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

root = tk.Tk()
app = mod.App(root)
for name in ("showinfo", "showwarning", "showerror"):
    setattr(mod.messagebox, name, lambda *a, **k: None)
mod.messagebox.askyesno = lambda *a, **k: False
mod.os.startfile = lambda *a, **k: None

# 1. 今日页讲次卡
print("TODAY_LECTURE:", app.lbl_today_lecture.cget("text").replace("\n", " / "))
print("TODAY_POINTS:", app.lbl_today_points.cget("text").replace("\n", " | ")[:120])

# 2. 一键开始
app.start_today_study()
root.update()
print("STUDY_TAB:", app.nb.tab(app.nb.select(), "text").strip())
print("STUDY_ITEM:", app.study_item.get("video"))
print("TIMER:", app.timer_left, "running=", bool(app.timer_job))

# 3. 造一份测试字幕，验证同步文稿 + 要点
srt_dir = os.path.join(APP_DIR, "转写", app.study_item["subject"])
os.makedirs(srt_dir, exist_ok=True)
srt_file = os.path.join(srt_dir, "%s%s.srt" % (app.study_item["no"], app.study_item.get("part") or ""))
created = False
if not os.path.exists(srt_file):
    created = True
    io.open(srt_file, "w", encoding="utf-8").write(
        "1\n00:00:01,000 --> 00:00:04,000\n资料分析最重要的是先看问题再读材料\n\n"
        "2\n00:00:05,000 --> 00:00:09,000\n注意基期和现期不能混，这是最常见的易错点\n\n"
        "3\n00:00:10,000 --> 00:00:14,000\n增长率等于增长量除以基期，记住这个公式\n\n"
        "4\n00:00:15,000 --> 00:00:19,000\n截位直除的时候一定要先看选项差距\n\n"
        "5\n00:00:20,000 --> 00:00:24,000\n综合判断题从简单的选项开始倒推\n")
app.open_study(app.study_item)
root.update()
print("SRT_LOADED:", len(app.study_segs), "listbox=", app.lb_study.size())
print("STATE:", app.lbl_study_state.cget("text"))

app.build_study_notes()
notes = app.notes_cache.get(app.study_item["video"])
print("NOTES_BY:", notes and notes.get("by"), "kp=", len(notes["keypoints"]) if notes else 0,
      "diff=", len(notes["difficulties"]) if notes else 0,
      "form=", len(notes["formulas"]) if notes else 0)
if notes:
    print("KP1:", notes["keypoints"][0])
    print("DIFF1:", notes["difficulties"][0] if notes["difficulties"] else None)

# 4. 笔记自动保存
app.txt_study_note.insert("1.0", "测试笔记：基期=现期/(1+增长率)")
app._study_dirty = True
app.save_study_note(True)
print("NOTE_SAVED:", app.data["notes"][app.study_item["video"]]["text"][:20])

# 5. 速记面板同步
app.refresh_today()
root.update()
print("QUICK_SYNC:", app.txt_quick.get("1.0", "end").strip()[:20])

# 6. 完成本讲
before = app.data["xp"]
app.finish_lecture()
print("FINISH xp", before, "->", app.data["xp"], "done=", app._course_done(app.study_item))

# 7. 自测结算（直接走回调，不弹窗）
app._on_lecture_quiz(app.study_item, 4, 5)
lq = app.data["lecture_quiz"][app.study_item["video"]]
print("QUIZ_REC:", lq, "xp=", app.data["xp"])

# 8. 课程库详情
app.nb.select(app.tab_course)
app.lst_subject.selection_clear(0, "end")
app.lst_subject.selection_set(0)
app.fill_course_items()
root.update()
print("DETAIL_TITLE:", app.lbl_detail_title.cget("text")[:60])
print("DETAIL_META:", app.lbl_detail_meta.cget("text"))
print("DETAIL_BODY:", app.txt_detail.get("1.0", "end").strip()[:100].replace("\n", " | "))

# 9. 战绩学情
app.refresh_progress()
root.update()
kids = app.study_frame.winfo_children()
print("STUDY_STATS:", len(kids))

root.destroy()
if created:
    os.remove(srt_file)
if os.path.exists(os.path.join(APP_DIR, "缓存", "lecture_notes.json")):
    pass
if backup is not None:
    io.open(data_path, "w", encoding="utf-8").write(backup)
    print("DATA_RESTORED")
if notes_cache_backup is not None:
    io.open(notes_cache_path, "w", encoding="utf-8").write(notes_cache_backup)
elif os.path.exists(notes_cache_path):
    os.remove(notes_cache_path)
    print("NOTES_CACHE_CLEANED")
print("V4_TEST_OK")
