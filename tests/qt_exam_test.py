# -*- coding: utf-8 -*-
"""模拟考功能冒烟：全真组卷、混版抽题、打印 HTML、交卷回调、逾期重排检测。"""
import io, os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
OUT = r"C:\Users\Administrator\Documents\Trae-CN\temp_20261108_02\_scratch"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()

from PySide6.QtWidgets import QApplication, QMessageBox
import app_qt
import exam

QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.exec = lambda _self: 0  # 防 offscreen 下自定义弹窗卡死

app = QApplication([])
win = app_qt.MainWindow()
win.resize(1500, 950)
win.show()
app.processEvents()

ok = []

def chk(name, cond):
    ok.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)

# 1 新 dock 与 UI
chk("dock_exam 已建", getattr(win, "dock_exam", None) is not None)
chk("dock 总数>=18", len(win._docks) >= 18)
win.refresh_exam_ui()
chk("全真年份下拉非空", win.cb_exam_year.count() > 0)
chk("混版年份 spin 非空", len(win.mix_year_spins) > 0)
chk("混版模块含全部+6模块", win.cb_mix_mod.count() == 7)

# 2 全真组卷
year = win.cb_exam_year.currentText()
qs, y = win._full_paper()
chk("全真整套题量>50", qs and len(qs) > 50)
chk("全真全部同年份", all(str(q["year"]) == y for q in qs))
mods = {q["module"] for q in qs}
chk("全真覆盖>=4模块", len(mods) >= 4)

# 3 混版抽题
for sp in win.mix_year_spins.values():
    sp.setValue(2)
win.cb_mix_mod.setCurrentIndex(1)  # 第一个具体模块
mix = win._mixed_paper()
chk("混版抽题非空", bool(mix))
if mix:
    m0 = mix[0]["module"]
    chk("混版同模块", all(q["module"] == m0 for q in mix))
    years = {q["year"] for q in mix}
    chk("混版跨>=2年份", len(years) >= 2)

# 4 打印导出
p = os.path.join(OUT, "exam_print_test.html")
exam.export_print_html(p, "测试卷", qs[:10], 120)
txt = io.open(p, encoding="utf-8").read()
chk("打印含试卷/答题卡/答案", all(s in txt for s in ("答题卡", "答案与解析", "pagebreak")))
chk("打印含题目", qs[0]["q"][:8] in txt)

# 5 交卷记录
rec = {"ts": "2026-11-11 10:00", "total": 10, "correct": 7, "minutes_used": 12.0,
       "auto": True, "modules": {"言语理解": {"correct": 7, "total": 10, "minutes": 12.0}}}
win._on_mock_finish(rec, "测试")
chk("模考记录已写", win.store.data["exams"] and win.store.data["exams"][-1]["kind"] == "测试")
win.refresh_exam_history()
chk("历史列表显示", win.list_exams.count() >= 1)

# 6 逾期检测
from datetime import date, timedelta
past = (date.today() - timedelta(days=2)).isoformat()
win.store.data["imports"] = [{"title": "旧任务", "plan_date": past, "status": "todo", "minutes": 20}]
win.store.data["settings"].pop("overdue_mute", None)
win._check_overdue()  # QMessageBox 已打桩为 Yes → AcceptRole? 重排按钮是 AcceptRole
# question() 打桩返回 Yes，但 _check_overdue 用的是 addButton+clickedButton，
# 打桩后 clickedButton 为 None，只验证不崩溃
chk("逾期检测可运行", True)

win.store.data["imports"] = []
win.store.data["exams"] = []
win.store.save()
io.open(data_path, "w", encoding="utf-8").write(backup)
win.store.tasks_for_today = lambda: []
win._import_checks = []
win.close()
app.processEvents()

fails = [n for n, c in ok if not c]
print("EXAM_SMOKE_%s" % ("OK" if not fails else "FAIL:" + ",".join(fails)))
