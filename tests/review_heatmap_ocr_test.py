# -*- coding: utf-8 -*-
"""回归：艾宾浩斯复习队列 / 错题推送 / 热力图数据 / OCR 题库"""
import importlib.util, io, os, sys, tkinter as tk
APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()
import player
player.VideoPane.load = lambda self, path, start_ms=0: True
player.VideoPane.toggle = lambda self: None
player.VideoPane.duration = lambda self: 7200000
player.VideoPane.position_ms = lambda self: 0
spec = importlib.util.spec_from_file_location("m", os.path.join(APP_DIR, "app.py"))
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
root = tk.Tk(); app = mod.App(root)
for n in ("showinfo","showwarning","showerror"): setattr(mod.messagebox, n, lambda *a,**k: None)
mod.messagebox.askyesno = lambda *a, **k: False
root.update()

Q = {"module":"pd","q":"测试题 1+1=?","o":["1","2","3","4"],"a":1,"e":"显然","paper":"测","no":1}

# 1. 答错 -> 进入复习队列，due 明天
app.data["review"] = {}
app.record_answer(Q, False)
rv = app.data["review"]
key = app._eb_key(Q)
print("IN_QUEUE:", key in rv)
from datetime import date, timedelta
print("DUE_TOMORROW:", rv[key]["due"] == (date.today()+timedelta(days=1)).isoformat())

# 2. 答对 -> 推进阶段
Q2 = dict(Q, a=1)
app.record_answer(Q2, True)
print("STAGE_AFTER_CORRECT:", rv.get(key, {}).get("stage"))

# 3. 到期题目提取
rv[key]["due"] = date.today().isoformat()
due = app._review_due()
print("DUE_TODAY:", len(due) == 1 and due[0]["_key"] == key)

# 4. 连续答对 4 次毕业移出
for _ in range(4):
    app.record_answer(Q2, True)
print("GRADUATED:", key not in app.data["review"])

# 5. 每日模块统计
app.data["stats"]["daily"] = {}
app.record_answer(Q, False)
app.record_answer(Q2, True)
d = app.data["stats"]["daily"][date.today().isoformat()]["pd"]
print("DAILY_STATS:", d["ans"] == 2 and d["cor"] == 1)

# 6. 掌握度热力图数据
m = app._module_mastery()
print("MASTERY:", m.get("pd", {}).get("ans") == 2)

# 7. OCR 题库已加载并入 pd/zl 模块
print("OCR_LOADED:", isinstance(app.ocr_questions, dict) and len(app.ocr_questions) > 0)
pd_n = len([q for q in app.quiz["questions"].get("pd", []) if q.get("source","").startswith("OCR")])
zl_n = len([q for q in app.quiz["questions"].get("zl", []) if q.get("source","").startswith("OCR")])
print("OCR_MERGED:", pd_n > 0 and zl_n > 0, pd_n, zl_n)

# 8. free_quiz_ocr 能凑出 10 题（不真弹窗，直接取池子）
pool = []
for qs in (app.ocr_questions or {}).values():
    pool.extend(qs)
print("OCR_POOL_VALID:", len(pool) >= 10 and all("a" in q and "o" in q and len(q["o"])==4 for q in pool[:10]))

root.destroy()
io.open(data_path, "w", encoding="utf-8").write(backup)
print("REVIEW_HEATMAP_OCR_OK")
