# -*- coding: utf-8 -*-
"""Qt 原型离屏冒烟测试：面板/主题/数据层/文稿/要点/复习/布局持久化"""
import io, os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()

from PySide6.QtWidgets import QApplication, QMessageBox
import app_qt

# 打桩模态弹窗，防止离屏测试卡死
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.exec = lambda _self: 0  # 防 offscreen 下自定义弹窗卡死

app = QApplication([])
win = app_qt.MainWindow()
win.show()
app.processEvents()

# 1. 十七个面板全部存在且可浮动/移动/关闭
docks = win._docks
print("DOCKS:", len(docks) == 18)
ok_flags = all(
    d.isFloating() is False and
    (d.features() & app_qt.QDockWidget.DockWidgetFloatable) and
    (d.features() & app_qt.QDockWidget.DockWidgetMovable) and
    (d.features() & app_qt.QDockWidget.DockWidgetClosable)
    for d in docks)
print("DOCK_FEATURES:", ok_flags)

# 2. 默认深色主题
ss = QApplication.instance().styleSheet()
print("DARK_DEFAULT:", "#0B0D12" in ss and win.store.colors["name"] == "dark")

# 3. 今日讲卡有内容
t = win.lbl_card_title.text()
print("CARD_TITLE:", bool(t.strip()), t.split("\n")[0][:20])
print("CARD_META:", "分钟" in win.lbl_card_meta.text())

# 4. 任务勾选链路
tasks = win.store.tasks_for_today()
print("TASKS_COUNT:", len(win._task_checks) == len(tasks), len(tasks))
if win._task_checks:
    before = win.store.day_record().get("checks", [])
    win._task_checks[0].setChecked(True)
    app.processEvents()
    after = win.store.day_record().get("checks", [])
    print("TASK_SAVE:", bool(after and after[0] is True))

# 5. 复习队列与答题窗数据
due = win.store.review_due()
print("REVIEW_LABEL:", str(len(due)) in win.lbl_review_sum.text())
Q = {"module": "pd", "q": "Qt冒烟测试题", "o": ["1", "2", "3", "4"], "a": 1, "e": "显然"}
win.store.data["review"] = {}
win.store.record_answer(Q, False)
print("EB_QUEUE:", win.store._eb_key(Q) in win.store.data["review"])
from datetime import date
win.store.data["review"][win.store._eb_key(Q)]["due"] = date.today().isoformat()
win.refresh_review()
print("REVIEW_REFRESH:", win.list_review.count() >= 1)

# 6. 文稿加载（若今日讲有字幕）
item = win.today_item
srt = win.store.srt_of(item) if item else ""
if srt:
    win._load_srt(item)
    print("TRANSCRIPT:", win.list_trans.count() > 0, win.list_trans.count())
    win.jump_to_ms(1000 * 60 * 10)  # 首句在 9:33（片头无语音），跳 10 分钟应命中
    print("SEEK_HIGHLIGHT:", win.seg_idx >= 0)
else:
    print("TRANSCRIPT: SKIP(无字幕)")

# 7. 要点渲染
win.render_points(item)
html = win.tb_points.toHtml()
print("POINTS:", ("重点" in html) or ("提纲" in html) or ("知识点" in html))

# 8. 主题切换到浅色并持久化
win.toggle_theme()
ss = QApplication.instance().styleSheet()
print("LIGHT_THEME:", "#F5F5F7" in ss)
print("THEME_SAVED:", win.store.data["settings"].get("qt_theme") == "light")
win.toggle_theme()

# 9. 布局保存/恢复
win._persist_state()
st = win.store.data["settings"]
print("STATE_SAVED:", bool(st.get("qt_state")) and bool(st.get("qt_geo")))
win.dock_video.setFloating(True)
app.processEvents()
print("FLOAT_OK:", win.dock_video.isFloating())
win.reset_layout()
app.processEvents()
print("RESET_LAYOUT:", not win.dock_video.isFloating())

# 10. 笔记保存
win.edit_note.setPlainText("Qt 原型笔记测试")
win.save_note(silent=True)
key = (win.study_item or win.today_item)["video"]
print("NOTE_SAVED:", win.store.data["notes"].get(key, {}).get("text") == "Qt 原型笔记测试")

# 11. 刷题中心：题库加载 + 模块按钮 + OCR 并入
store = win.store
print("QUIZ_LOADED:", len(store.quiz.get("questions", {})) >= 6)
ocr_in = len([q for q in store.quiz["questions"].get("pd", []) if str(q.get("source", "")).startswith("OCR")])
print("OCR_MERGED:", ocr_in > 0, ocr_in)
print("MOD_BUTTONS:", win.quiz_mod_row.count() >= 8)
qs = store.pick("pd", 5)
print("PICK5:", len(qs) == 5 and all("a" in q and len(q.get("o", [])) == 4 for q in qs))
print("MASTERY_FN:", isinstance(store.module_mastery(), dict))
win.toggle_heatmap()
print("HEATMAP:", win.heatmap.isVisible())
win.toggle_heatmap()

# 12. 历年真题：分布表 + 抽题
print("REAL_TABLE:", win.table_real.rowCount() >= 2 and win.table_real.columnCount() == 8)
print("REAL_POOL:", isinstance(store.hn, dict) and len(store.hn.get("questions", [])) > 500)

# 13. 闯关：18 关列表 + 面板渲染 + 通关判定链路
print("LEVELS_LIST:", win.list_levels.count() == 18)
win.list_levels.setCurrentRow(0)
app.processEvents()
print("LEVEL_PANEL:", win.level_lay.count() > 5)
st = store.level_state(1)
print("LEVEL_UNLOCK:", store.is_unlocked(1) is True and store.is_unlocked(2) == bool(store.level_state(1).get("clear")))
win._on_exam_finish(1, 4, 5, [])
app.processEvents()
print("EXAM_PASS:", store.level_state(1).get("clear") is True and store.is_unlocked(2))
store.data["levels"] = {}
store.save()

# 14. 课程库：科目列表 + 讲次表 + 详情
print("SUBJECTS:", win.list_subject.count() == len(store.course.get("subjects", [])))
win.list_subject.setCurrentRow(0)
app.processEvents()
print("COURSE_ROWS:", win.table_course.rowCount() > 0)
item0 = win._selected_course()
print("COURSE_DETAIL:", bool(win.lbl_detail_title.text().strip()) and bool(item0))
win.toggle_course()
app.processEvents()
print("COURSE_TOGGLE:", store.course_done(item0) is True)
win.toggle_course()
app.processEvents()

# 15. 真题笔记：索引加载 + 筛选 + 详情
print("NOTES_LOAD:", win._ensure_notes() and len(win.note_items) > 20000)
win.refresh_notes()
app.processEvents()
print("NOTES_FILTER:", win.list_notes.count() > 0 and win.lbl_note_count.text().startswith("命中"))
win.list_notes.setCurrentRow(0)
app.processEvents()
html = win.tb_note.toHtml()
print("NOTE_DETAIL:", ("题干" in html) or ("选项" in html) or ("真题" in html))
# 错题↔笔记联动
win.store.data["wrong"] = [{"module": "zl", "q": win.note_items[0]["title"][:30],
                            "o": ["1", "2", "3", "4"], "a": 0, "e": "", "ts": "2026-11-10"}]
win.refresh_quiz()
win.list_wrong.setCurrentRow(0)
hits = win._wrong_notes_search(win.list_wrong.currentItem().data(256) or "")
print("WRONG_LINK:", len(hits) >= 1)

# 16. 日历 / 战绩 / 建议 / 设置
print("CAL_TITLE:", "年" in win.lbl_cal.text() and "月" in win.lbl_cal.text())
win._cal_shift(1)
win._cal_today()
print("CAL_BACK:", win.cal.year == __import__("datetime").date.today().year)
win.show_day(__import__("datetime").date.today())
print("CAL_DAY:", bool(win.tb_day.toPlainText().strip()))
win.refresh_progress()
print("PROG_CARDS:", win.prog_lay.count() >= 6)
win.refresh_route()
print("ROUTE:", bool(win.lbl_next.text().strip()) and "弯路" in win.tb_route.toHtml())
win._apply_ui_scale(115)
print("SCALE_SAVED:", abs(win.store.data["settings"].get("ui_scale", 0) - 1.15) < 0.001)
win._apply_ui_scale(100)

# 17. 设置面板存在主题切换按钮
print("SETTINGS_DOCK:", win.dock_settings is not None and win.sp_min_wd.value() >= 30)

# 收尾：让 closeEvent 的退出挽留不弹窗（任务视为 0 项）
win.store.tasks_for_today = lambda: []
win._import_checks = []
win.close()
app.processEvents()
io.open(data_path, "w", encoding="utf-8").write(backup)
print("QT_SMOKE_OK")
