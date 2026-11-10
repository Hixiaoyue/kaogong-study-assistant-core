# -*- coding: utf-8 -*-
"""UI 改造回归：分栏 / 时间线 / 可点击时间 / 知识点 / 解析按钮 / 缩放"""
import importlib.util
import io
import os
import sys
import tkinter as tk
import tkinter.font as tkfont

APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()

import player
player.VideoPane.load = lambda self, path, start_ms=0: True
player.VideoPane.toggle = lambda self: None
player.VideoPane.duration = lambda self: 7200000
player.VideoPane.position_ms = lambda self: 0

spec = importlib.util.spec_from_file_location("kaogong_app2", os.path.join(APP_DIR, "app.py"))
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

body = app.txt_points.master.master.master
print("BODY_CLASS:", body.winfo_class())
print("TIMELINE:", app.timeline.winfo_class(), "width=", app.timeline.winfo_width())
print("SCALE_TAB:", app.nb.tab(app.tab_settings, "text").strip(), "ui=", app.ui_scale)

pts = app._match_points(app.study_item)
print("POINTS:", [p["name"] for p in pts])
print("PTS_TS:", [app._find_ts_for_point(p) for p in pts])
print("TAG_RANGES:", len(app.txt_points.tag_ranges("ts")) // 2)

# 点击时间跳转
rng = app.txt_points.tag_ranges("ts")
first = rng[0] if rng else None
if first:
    txt = app.txt_points.get(first, rng[1]) if False else ""
app._jump_to_ms(751610)
root.update()
print("JUMP_STATE:", app.lbl_study_state.cget("text"), "sel=", app.lb_study.curselection())

# 时间线拖动
app._study_seek_ratio(0.5)
root.update()
print("SEEK_LABEL:", app.lbl_vtime.cget("text"))

# 缩放
size0 = tkfont.Font(root=root, font=app.lbl_today_lecture.cget("font")).actual("size")
app._apply_ui_scale(1.3, save=False)
root.update()
size1 = tkfont.Font(root=root, font=app.lbl_today_lecture.cget("font")).actual("size")
print("FONT_SCALE:", size0, "->", size1, "rowheight=", mod.ttk.Style().lookup("Treeview", "rowheight"))
app._apply_ui_scale(1.0, save=False)

# 解析按钮
qs = [{"q": "1+1=?", "o": ["1", "2", "3", "4"], "a": 1, "e": "显然等于2", "paper": "测试卷", "no": 1}]
w = mod.QuizWindow(root, app, qs, "解析测试", lambda *a: None)
w.pick.set(0)
w.submit()
body_txt = w.txt_fb.get("1.0", "end")
print("HIDDEN_AFTER_SUBMIT:", ("显然等于2" not in body_txt and "正确答案" not in body_txt))
w.toggle_explain()
body_txt = w.txt_fb.get("1.0", "end")
print("SHOWN_AFTER_CLICK:", ("显然等于2" in body_txt))
w.toggle_explain()
body_txt = w.txt_fb.get("1.0", "end")
print("HIDDEN_AGAIN:", ("显然等于2" not in body_txt))
w.destroy()

# 知识点自检（不弹真实窗口，只验证题目池）
pool = app._real_questions_for(app.study_item, pts)
print("REAL_POOL:", len(pool), pool[0].get("paper") if pool else "", pool[0].get("type") if pool else "")

root.destroy()
io.open(data_path, "w", encoding="utf-8").write(backup)
print("UI_TEST_OK")
