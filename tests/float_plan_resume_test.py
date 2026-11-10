# -*- coding: utf-8 -*-
"""回归：学习台面板弹出/吸附、视频全屏兜底、按真实时长分配、断点续学"""
import importlib.util
import io
import os
import sys
import tkinter as tk
from datetime import date, timedelta

APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()

import player
player.VideoPane.load = lambda self, path, start_ms=0: True
player.VideoPane.toggle = lambda self: None
player.VideoPane.duration = lambda self: 7200000
player.VideoPane.position_ms = lambda self: 0

spec = importlib.util.spec_from_file_location("kaogong_app3", os.path.join(APP_DIR, "app.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

root = tk.Tk()
app = mod.App(root)
for name in ("showinfo", "showwarning", "showerror"):
    setattr(mod.messagebox, name, lambda *a, **k: None)
mod.messagebox.askyesno = lambda *a, **k: False
root.update()

app.open_study(app.course_items[("zl", 1)])
root.update()

# ---- 1. 面板弹出：引用切到浮窗、内容保留、原位显示占位 ----
app.txt_study_note.delete("1.0", "end")
app.txt_study_note.insert("1.0", "测试笔记内容123")
old_txt = app.txt_study_note
app._panel_pop("notes")
root.update()
st = app._dock["notes"]
print("POP_WIN:", st["win"] is not None and st["win"].winfo_class() == "Toplevel")
print("POP_CONTENT:", app.txt_study_note.get("1.0", "end-1c") == "测试笔记内容123")
print("POP_NEWWIDGET:", app.txt_study_note is not old_txt)
print("POP_PLACEHOLDER:", st["ph"] is not None and st["card"] is None)

# 在浮窗里继续打字，吸附回去内容不丢
app.txt_study_note.insert("end", "\n浮窗里补的一行")
app._panel_dock("notes")
root.update()
print("DOCK_BACK:", st["win"] is None and st["card"] is not None and st["ph"] is None)
print("DOCK_CONTENT:", "浮窗里补的一行" in app.txt_study_note.get("1.0", "end-1c"))
print("DOCK_MASTER:", app.txt_study_note.master is st["card"])

# ---- 2. 要点面板弹出：文字与可点击时间戳标签一起带走 ----
app._refresh_points(app.study_item)
tags_before = len(app.txt_points.tag_ranges("ts"))
app._panel_pop("points")
root.update()
tags_after = len(app.txt_points.tag_ranges("ts"))
print("POINTS_TAGS_KEPT:", tags_before > 0 and tags_before == tags_after)
print("POINTS_STATE:", app.txt_points.cget("state") == "disabled")
app._panel_dock("points")
root.update()

# ---- 3. 文稿面板弹出/吸附：列表内容保留 ----
app._load_study_srt(app.study_item)
items = app.lb_study.size()
app._panel_pop("transcript")
root.update()
print("TRANS_ITEMS:", app.lb_study.size() == items)
app._panel_dock("transcript")
root.update()
print("TRANS_DOCK:", app.lb_study.size() == items and app._dock["transcript"]["card"] is not None)

# ---- 4. 全屏兜底：VLC 不可用时只提示不崩 ----
app.video_pane.available = False
app.study_fullscreen()
root.update()
print("FS_FALLBACK:", getattr(app, "_fs_win", None) is None)

# ---- 5. 真实时长分配：工作日/周末/单日调整 ----
app.data["settings"]["minutes_weekday"] = 60
app.data["settings"]["minutes_weekend"] = 200
app.data["settings"].pop("time_overrides", None)
print("CAP_WD:", app._day_capacity(date.today()) == (200 if date.today().weekday() >= 5 else 60))
sun = date.today() + timedelta(days=(6 - date.today().weekday()) % 7 or 7)
print("CAP_WE:", app._day_capacity(sun) == 200)
app.data["settings"]["time_overrides"] = {date.today().isoformat(): 45}
print("CAP_OV:", app._day_capacity(date.today()) == 45)
app.data["imports"] = [
    {"id": "t1", "name": "A", "minutes": 30, "status": "pending", "kind": "pdf", "added": ""},
    {"id": "t2", "name": "B", "minutes": 30, "status": "pending", "kind": "pdf", "added": ""},
    {"id": "t3", "name": "C", "minutes": 30, "status": "pending", "kind": "pdf", "added": ""},
]
app._replan_imports(save=False)
dates = [m["plan_date"] for m in app.data["imports"]]
today_iso = date.today().isoformat()
tmr_iso = (date.today() + timedelta(days=1)).isoformat()
print("REPlan_BY_CAP:", dates == [today_iso, tmr_iso, tmr_iso])  # 今天 45 装 1 个，明天 60 装 2 个

# ---- 6. 断点续学：保存指针 → 生成提示信息 → 学完清除 ----
app.study_item = app.course_items[("zl", 1)]
app._save_resume_point(5 * 60 * 1000)
info = app._resume_info()
print("RESUME_INFO:", info is not None and info["ms"] == 300000 and info["item"]["video"] == app.study_item["video"])
app._save_resume_point(30 * 1000)  # 不到 1 分钟不提示
print("RESUME_SHORT:", app._resume_info() is None)
app._save_resume_point(5 * 60 * 1000)
app.finish_lecture()
print("RESUME_CLEARED:", "resume" not in app.data.get("settings", {}))

root.destroy()
io.open(data_path, "w", encoding="utf-8").write(backup)
print("FLOAT_PLAN_RESUME_OK")
