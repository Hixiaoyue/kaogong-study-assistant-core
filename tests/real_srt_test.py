# -*- coding: utf-8 -*-
"""用第一讲真实字幕验证学习台：字幕加载、时间轴当前句、要点面板"""
import importlib.util
import io
import json
import os
import sys
import tkinter as tk

APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()

import player
player.VideoPane.load = lambda self, path, start_ms=0: True
player.VideoPane.toggle = lambda self: None
player.VideoPane.duration = lambda self: 10933000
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

item = None
for sub in app.course.get("subjects", []):
    if sub["key"] == "zl":
        for it in sub["items"]:
            if str(it.get("no")) == "1" and not it.get("part"):
                item = dict(it)
                item["subject"] = "zl"
                item["subject_name"] = sub["name"]
print("ITEM:", item and item.get("video"))

app.open_study(item)
root.update()
print("SEGS:", len(app.study_segs))
print("LISTBOX:", app.lb_study.size())
print("STATE:", app.lbl_study_state.cget("text"))
print("FIRST:", app.study_segs[0] if app.study_segs else None)

# 模拟播放到 142 分钟，检查当前句与高亮
ms = int(142.7 * 60 * 1000)
app._study_on_time(ms, 10933000)
root.update()
print("NOW_TEXT:", app.lbl_study_now.cget("text")[:80])
sel = app.lb_study.curselection()
print("HIGHLIGHT:", sel[:1], app.study_segs[sel[0]]["text"][:40] if sel else None)

# 记下当前句
app.note_current_seg()
root.update()
print("NOTE:", app.data["notes"].get(item["video"], {}).get("text", "")[:80])

# 要点面板（读缓存，不重新生成）
app.build_study_notes()
root.update()
print("TXT_KEYS:", app.txt_points.get("1.0", "end").strip()[:200].replace("\n", " | "))

# 进度（Seconds）落盘检查
print("PROGRESS:", app.data.get("progress", {}).get(item["video"]))

root.destroy()
io.open(data_path, "w", encoding="utf-8").write(backup)
print("DATA_RESTORED")
print("REAL_SRT_OK")
