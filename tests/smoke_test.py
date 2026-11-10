# -*- coding: utf-8 -*-
"""v3 渲染冒烟测试"""
import importlib.util
import io
import os
import sys
import tkinter as tk

APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read() if os.path.exists(data_path) else None

spec = importlib.util.spec_from_file_location("kaogong_app", os.path.join(APP_DIR, "app.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

root = tk.Tk()
app = mod.App(root)
# 让弹窗不阻塞测试
mod.messagebox.showinfo = lambda *a, **k: None
mod.messagebox.showwarning = lambda *a, **k: None
mod.messagebox.showerror = lambda *a, **k: None
mod.messagebox.askyesno = lambda *a, **k: True
# 不真的打开播放器
mod.os.startfile = lambda *a, **k: None
print("BUILD_OK tabs=", len(app.nb.tabs()))
for i in range(len(app.nb.tabs())):
    app.nb.select(i)
    root.update()
print("TABS_OK")

for n in range(1, 19):
    app.render_level(n)
    root.update()
print("LEVELS_OK")

app.cal_shift(-1); root.update()
app.cal_shift(1); app.cal_today(); root.update()
print("CAL_OK")

# 课程库
subs = app._subjects()
print("SUBJECTS", len(subs), "TOTAL_ITEMS", sum(len(s["items"]) for s in subs))
missing_video = 0
missing_notes = 0
for s in subs:
    for it in s["items"]:
        if not os.path.exists(app._video_path(it)):
            missing_video += 1
        if it.get("notes") and not os.path.exists(os.path.join(app.course["root"], it["notes"])):
            missing_notes += 1
print("MISSING video=", missing_video, "notes=", missing_notes)
for i in range(len(subs)):
    app.lst_subject.selection_clear(0, "end")
    app.lst_subject.selection_set(i)
    app.fill_course_items()
    root.update()
print("COURSES_OK sub_label=", app.lbl_course_sub.cget("text"))
print("COURSE_HDR:", app.lbl_course_dir.cget("text"))

# 勾选/取消第一讲
app.lst_subject.selection_clear(0, "end")
app.lst_subject.selection_set(0)
app.fill_course_items()
first = app._course_view["0"]
before = app._course_done(first)
app.tree_course.selection_set("0")
app.tree_course.focus("0")
app.toggle_course()
mid = app._course_done(first)
app.tree_course.selection_set("0")
app.tree_course.focus("0")
app.toggle_course()
after = app._course_done(first)
print("TOGGLE", before, mid, after, "xp=", app.data["xp"])

print("NEXT_STEP:", app._next_step())

# 真题窗口（挑一道带材料的）
qs = app.hn["questions"] if app.hn else []
pick = [q for q in qs if q.get("material")][:2] + [q for q in qs if not q.get("material")][:2]
print("HN_POOL", len(qs), "sample", len(pick))
if pick:
    w = mod.QuizWindow(root, app, pick[:3], "真题测试", lambda c, t, ws: None, source="历年真题")
    root.update()
    w.destroy()
print("REAL_QUIZ_OK")

# 通关结算
app._on_exam_finish(1, 5, 5, [])
print("EXAM clear=", app._level_state(1)["clear"], "xp=", app.data["xp"])

app.refresh_levels(); app.refresh_progress(); app.refresh_calendar(); app.refresh_header()
root.update()

# 计时
app.timer_set(25); root.update(); app.timer_reset()
root.update()
root.destroy()

if backup is not None:
    io.open(data_path, "w", encoding="utf-8").write(backup)
    print("DATA_RESTORED")
print("RENDER_OK")
