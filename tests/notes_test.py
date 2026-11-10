# -*- coding: utf-8 -*-
"""真题笔记页签回归：索引加载 / 筛选 / 详情渲染 / 图片 / 激励条"""
import importlib.util
import io
import os
import shutil
import sys
import tkinter as tk

APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
TMP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp_notes_lib")
sys.path.insert(0, APP_DIR)

data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()

if os.path.isdir(TMP):
    shutil.rmtree(TMP, ignore_errors=True)
os.makedirs(os.path.join(TMP, "10-真题", "资料分析"))
os.makedirs(os.path.join(TMP, "20-考点", "数量关系"))
os.makedirs(os.path.join(TMP, "90-图片"))

from PIL import Image
Image.new("RGB", (40, 20), (200, 220, 255)).save(os.path.join(TMP, "90-图片", "a.png"))

REAL = u"""---
qid: 2024-GK-ZL-001
试卷: 2024年国考行测
地区: 国考
年份: 2024
考点: 基期量计算
tags: [资料分析, 基期]
---

# 基期量计算 001

## 推理链
1. 判定题型为求基期量
2. 公式：基期 = 现期 / (1 + R)

## 最快解法
直除首位即可，1200/1.2 = 1000

## 易错点
忘记把增长率加 1

## 母题抽象
A = B / (1 + R)

## 题干
2024 年某地 GDP 为 1200 亿元，同比增长 20%，2023 年为多少？
<img src="../../../90-图片/a.png" width="300">

## 选项
A. 900
B. 1000 ✅
C. 1100
D. 1200

## 官方解析
1200 / 1.2 = 1000，故选 B。
"""
KP = u"""---
年份: 2024
地区: 国考
考点: 工程问题
---

# 工程问题核心模型

## 推理链
总量 = 效率 × 时间
"""
io.open(os.path.join(TMP, "10-真题", "资料分析", "q1.md"), "w", encoding="utf-8").write(REAL)
io.open(os.path.join(TMP, "20-考点", "数量关系", "k1.md"), "w", encoding="utf-8").write(KP)

import note_lib
idx = note_lib.build_index(TMP, os.path.join(TMP, "索引.json"))
note_lib.LIB_DIR = TMP
note_lib.INDEX_PATH = os.path.join(TMP, "索引.json")
print("INDEX:", idx["count"], [i["kind"] for i in idx["items"]])

import player
player.VideoPane.load = lambda self, path, start_ms=0: True
player.VideoPane.toggle = lambda self: None
player.VideoPane.duration = lambda self: 7200000
player.VideoPane.position_ms = lambda self: 0

spec = importlib.util.spec_from_file_location("kaogong_app_notes", os.path.join(APP_DIR, "app.py"))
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
print("LOADED:", app._notes_loaded, "items=", len(app.note_items))
print("LISTBOX:", app.lb_notes.size(), "count_label=", app.lbl_note_count.cget("text"))
print("SRC:", app.lbl_notes_src.cget("text")[:40])

body = app.txt_note_doc.get("1.0", "end")
checks = {
    "title": "基期量计算" in body,
    "reason": "推理链" in body,
    "fast": "最快解法" in body,
    "trap": "易错点" in body,
    "abs": "母题抽象" in body,
    "answer": "正确答案：B" in body,
    "ok_mark": "✅" in body,
    "analysis": "1200 / 1.2" in body,
}
print("RENDER:", checks, "imgs=", len(app._note_imgs))

app.cb_note_kind.set("考点")
app.refresh_notes()
root.update()
print("FILTER_KP:", app.lb_notes.size(), app.lbl_note_count.cget("text"))
app.cb_note_kind.set("全部")
app.refresh_notes()
root.update()

app.ent_note.insert(0, "工程")
app.refresh_notes()
root.update()
print("KW:", app.lb_notes.size(), "txt_has_title=", "工程问题核心模型" in app.txt_note_doc.get("1.0", "end"))
app.ent_note.delete(0, "end")
app.refresh_notes()

app.random_note()
root.update()
print("RANDOM_OK:", len(app.txt_note_doc.get("1.0", "end").strip()) > 0)

# 激励条
for v in app.checks:
    v.set(True)
for _i, v in getattr(app, "import_checks", []):
    v.set(True)
app._refresh_motiv()
root.update()
print("MOTIV:", app.lbl_motiv.cget("text")[:30], "|", app.lbl_motiv_goal.cget("text"),
      "| pb=", round(app.pb_today["value"]))

root.destroy()
io.open(data_path, "w", encoding="utf-8").write(backup)
shutil.rmtree(TMP, ignore_errors=True)
print("NOTES_TEST_OK")
