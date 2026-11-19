# -*- coding: utf-8 -*-
"""布局回归测试：三列清爽布局、默认隐藏次要面板、面板菜单、工作区、新手地图"""
import io, os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()

from PySide6.QtWidgets import QApplication, QMessageBox, QToolBar
import app_qt

QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.exec = lambda _self: 0

app = QApplication([])
win = app_qt.MainWindow()
win.showNormal()
win.resize(1480, 940)
win.show()
win.reset_layout()
for _ in range(12):
    app.processEvents()

fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ((" " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


DEFAULT_ON = {"dockCard", "dockTasks", "dockImports", "dockReview", "dockGuide",
              "dockVideo", "dockTrans", "dockNotes", "dockPoints",
              "dockQuiz", "dockReal", "dockExam"}

# 1. 面板总数与默认可见数（只留三栏，其余收起）
check("19 个面板", len(win._docks) == 19, len(win._docks))
vis = {d.objectName() for d in win._docks if d.isVisible()}
check("默认只显示 12 个", vis == DEFAULT_ON, sorted(vis))
check("次要面板默认收起",
      all(not d.isVisible() for d in (win.dock_levels, win.dock_courses,
                                      win.dock_noteslib, win.dock_cal,
                                      win.dock_prog, win.dock_route, win.dock_settings)))

# 2. 三列：左 < 中 < 右
card, video, quiz = win.dock_card.geometry(), win.dock_video.geometry(), win.dock_quiz.geometry()
check("三列顺序", card.x() < video.x() < quiz.x(),
      f"{card.x()}>{video.x()}>{quiz.x()}")
check("学习台最宽", video.width() > card.width() and video.width() > quiz.width(),
      f"{card.width()}/{video.width()}/{quiz.width()}")

# 3. 每列上下分块
check("左列分上下", win.dock_tasks.geometry().y() >= card.y() + card.height() - 8)
check("中列分上下", win.dock_trans.geometry().y() >= video.y() + video.height() - 8)
check("右列分上下", win.dock_real.geometry().y() >= quiz.y() + quiz.height() - 8)

# 4. 窗口不被面板撑大
mw = win.minimumSizeHint().width()
check("最小宽度可容纳 1480", mw <= 1480, mw)
check("实际宽度未超屏", win.width() <= 1600, win.width())

# 5. 顶部只有一条主工具栏
bars = [b for b in win.findChildren(QToolBar) if b.isVisible()]
check("只保留一条工具栏", len(bars) == 1, [b.objectName() for b in bars])
check("新手地图按钮", hasattr(win, "btn_guide"))
check("重置布局按钮", hasattr(win, "btn_reset"))
check("面板菜单按钮", win.btn_panels.menu() is not None)

# 6. 面板菜单可以重新打开次要面板
win._toggle_dock(win.dock_cal, True)
app.processEvents()
check("菜单可打开日历", win.dock_cal.isVisible()
      and win.dockWidgetArea(win.dock_cal) != app_qt.Qt.NoDockWidgetArea)
win._toggle_dock(win.dock_cal, False)
app.processEvents()
check("再点可收起日历", not win.dock_cal.isVisible())

# 7. 工作区预设
win.apply_workspace("quiz")
app.processEvents()
vis = [d.objectName() for d in win._docks if d.isVisible()]
check("刷题模式只留刷题相关", "dockQuiz" in vis and "dockVideo" not in vis, vis)
win.apply_workspace("all")
app.processEvents()
check("全部面板恢复", sum(1 for d in win._docks if d.isVisible()) == 19)
win.apply_workspace("study")
app.processEvents()
vis = {d.objectName() for d in win._docks if d.isVisible()}
check("学习模式回到三栏", vis == DEFAULT_ON, sorted(vis))

# 8. 重置布局
win.dock_card.hide()
win.reset_layout()
app.processEvents()
check("重置布局恢复", win.dock_card.isVisible())

# 9. 标签页用短名，避免窄栏截断
tab_texts = [d.windowTitle() for d in win._docks]
check("标签用短名", "任务" in tab_texts and "刷题" in tab_texts and "新手地图" in tab_texts)
check("标题栏保留全名", win.dock_tasks.full_title == "✅ 今日任务")

# 10. 新手地图内容
guide_texts = [lb.text() for lb in win.dock_guide.findChildren(app_qt.QLabel)]
blob = "\n".join(guide_texts)
check("新手地图有标题", "新手小白地图" in blob)
check("新手地图有优先级", "资料分析" in blob and "判断推理" in blob)
check("新手地图有每日安排", "60 分钟" in blob)
check("新手地图有每周动作", "模拟考" in blob)

io.open(data_path, "w", encoding="utf-8").write(backup)
print("----")
print("LAYOUT_OK" if not fails else "LAYOUT_FAIL: " + ",".join(fails))
