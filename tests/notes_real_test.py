# -*- coding: utf-8 -*-
"""真库验证：索引 22377 条、筛选、搜索、详情渲染（含图片）"""
import importlib.util
import io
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
player.VideoPane.duration = lambda self: 7200000
player.VideoPane.position_ms = lambda self: 0

spec = importlib.util.spec_from_file_location("kaogong_app_real_notes", os.path.join(APP_DIR, "app.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
for name in ("showinfo", "showwarning", "showerror"):
    setattr(mod.messagebox, name, lambda *a, **k: None)
mod.messagebox.askyesno = lambda *a, **k: False

root = tk.Tk()
app = mod.App(root)
root.update()
app.nb.select(app.tab_notes)
root.update()

print("TOTAL:", len(app.note_items))
print("MODS:", app.cb_note_mod.cget("values")[:8])
print("YEARS:", app.cb_note_year.cget("values")[:8])
print("COUNT_LABEL:", app.lbl_note_count.cget("text"))
print("FIRST_ITEM:", app.lb_notes.get(0))

app.cb_note_kind.set("真题")
app.refresh_notes()
root.update()
print("REAL_ONLY:", app.lbl_note_count.cget("text"))

app.cb_note_mod.set("资料分析")
app.refresh_notes()
root.update()
print("ZL_REAL:", app.lbl_note_count.cget("text"), "| first=", app.lb_notes.get(0))
body = app.txt_note_doc.get("1.0", "end")
print("RENDER_LEN:", len(body), "imgs=", len(app._note_imgs),
      "has_reason=", "推理链" in body or "最快解法" in body,
      "has_answer=", "正确答案" in body)

app.ent_note.insert(0, "基期")
app.refresh_notes()
root.update()
print("KW_JI:", app.lbl_note_count.cget("text"))
print("KW_BODY:", app.txt_note_doc.get("1.0", "end")[:60].replace("\n", " "))

root.destroy()
io.open(data_path, "w", encoding="utf-8").write(backup)
print("REAL_NOTES_OK")
