# -*- coding: utf-8 -*-
"""回归：导入学习资料 + 游戏化奖励（连击 / 宝箱 / 升级 / 任务结算）"""
import importlib.util
import io
import os
import sys
import tempfile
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

spec = importlib.util.spec_from_file_location("kaogong_app3", os.path.join(APP_DIR, "app.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

root = tk.Tk()
app = mod.App(root)
for name in ("showinfo", "showwarning", "showerror"):
    setattr(mod.messagebox, name, lambda *a, **k: None)
mod.messagebox.askyesno = lambda *a, **k: False
root.update()

# ---- 连击 ----
app.data["combo"] = 0
app.data["combo_best"] = 0
xp0 = app.data["xp"]
q = {"q": "T1", "o": ["a", "b", "c", "d"], "a": 0, "e": ""}
for _ in range(4):
    app.record_answer(q, True)
print("COMBO_AFTER_4:", app.data["combo"], "best=", app.data["combo_best"])
print("XP_GAIN_COMBO:", app.data["xp"] - xp0, "EXPECT>0")
app.record_answer({"q": "T2", "o": ["a"], "a": 0}, False)
print("COMBO_RESET:", app.data["combo"] == 0)

# ---- 宝箱 ----
app.data["chests"] = {}
app.checks = [tk.BooleanVar(value=True)]
xp1 = app.data["xp"]
app.open_chest()
root.update()
today = app.today.isoformat()
print("CHEST_OPENED:", today in app.data["chests"], "gain=", app.data["xp"] - xp1)
xp2 = app.data["xp"]
app.open_chest()
print("CHEST_ONCE:", app.data["xp"] == xp2)

# ---- 导入资料（CSV 走 Excel 分支） ----
tmp = tempfile.mkdtemp()
csv_path = os.path.join(tmp, "测试资料.csv")
io.open(csv_path, "w", encoding="utf-8").write("题目,答案\n1+1,2\n")
rec = app._parse_material(csv_path)
print("PARSE_KIND:", rec["kind"], "minutes=", rec["minutes"], "copied=", os.path.exists(rec["path"]))
app._finish_import([rec], 0)
root.update()
imp = app.data["imports"][-1]
print("IMPORT_SAVED:", imp["status"], imp["plan_date"], "|", imp["task"][:24])
print("IMPORT_CHECKS_RENDERED:", len(app.import_checks))
print("IMPORT_SUMMARY:", app.lbl_import.cget("text"))

# ---- 今日结算（未完成的导入任务应被保存） ----
app.mark_dirty()
app.save_today()
rec_day = app.data["days"][today]
print("DAY_IMPORT_CHECKS_SAVED:", bool(rec_day.get("import_checks")),
      "value=", rec_day.get("import_checks"))

xp3 = app.data["xp"]
mid, var = app.import_checks[0]
var.set(True)
app._on_import_check(mid, var)
print("IMPORT_DONE_XP:", imp["status"] == "done", app.data["xp"] - xp3)
app._on_import_check(mid, var)  # 再点不应重复加
print("IMPORT_NO_DOUBLE:", app.data["xp"] - xp3 == 20)

# ---- toast / 徽章 ----
app._toast("测试提示")
root.update()
app.check_badges()
print("BADGES:", len(app.data["badges"]), "/", len(mod.BADGES))

root.destroy()
io.open(data_path, "w", encoding="utf-8").write(backup)
print("REWARD_IMPORT_TEST_OK")
