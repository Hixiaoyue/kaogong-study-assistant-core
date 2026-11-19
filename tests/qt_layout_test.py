# -*- coding: utf-8 -*-
"""布局回归测试：三列分区、PS 式面板切换条、工作区预设、窗口最小尺寸"""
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
win.resize(1480, 940)
win.show()
for _ in range(12):
    app.processEvents()

fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ((" " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


# 1. 19 个面板全在默认布局里可见
check("19 个面板", len(win._docks) == 19, len(win._docks))
check("全部可见", all(d.isVisible() for d in win._docks))

# 2. 三列：左 < 中 < 右
card, video, quiz = win.dock_card.geometry(), win.dock_video.geometry(), win.dock_quiz.geometry()
check("三列顺序", card.x() < video.x() < quiz.x(),
      f"{card.x()}>{video.x()}>{quiz.x()}")
check("学习台最宽", video.width() > card.width() and video.width() > quiz.width(),
      f"{card.width()}/{video.width()}/{quiz.width()}")

# 3. 每列上下分块（纵坐标不重叠）
check("左列分上下", win.dock_tasks.geometry().y() >= card.y() + card.height() - 8,
      f"tasks.y={win.dock_tasks.geometry().y()} card.bottom={card.y() + card.height()}")
check("中列分上下", win.dock_trans.geometry().y() >= video.y() + video.height() - 8)
check("右列分上下", win.dock_levels.geometry().y() >= quiz.y() + quiz.height() - 8)

# 4. 底栏在下方、横跨整窗
cal = win.dock_cal.geometry()
check("底栏在下", cal.y() > video.y() + video.height())
check("底栏横跨", cal.width() > video.width() * 1.5, cal.width())

# 5. 窗口不被面板撑大
mw = win.minimumSizeHint().width()
check("最小宽度可容纳 1480", mw <= 1480, mw)
check("实际宽度未超屏", win.width() <= 1600, win.width())

# 6. PS 式面板切换条
bar = win.findChild(QToolBar, "PanelBar")
check("面板条存在", bar is not None)
check("面板条 19 个按钮", len(win._panel_btns) == 19, len(win._panel_btns))
b0 = win._panel_btns[0]
b0.click()
app.processEvents()
check("点图标收起面板", win.dock_card.isHidden())
check("按钮状态同步", not b0.isChecked())
b0.click()
app.processEvents()
check("再点图标展开面板", win.dock_card.isVisible())

# 7. 工作区预设
win.apply_workspace("quiz")
app.processEvents()
vis = [d.objectName() for d in win._docks if d.isVisible()]
check("刷题模式只留刷题相关", "dockQuiz" in vis and "dockVideo" not in vis, vis)
win.apply_workspace("all")
app.processEvents()
check("全部面板恢复", sum(1 for d in win._docks if d.isVisible()) == 19)

# 8. 重置布局
win.dock_card.hide()
win.reset_layout()
app.processEvents()
check("重置布局恢复", win.dock_card.isVisible())

# 9. 快捷操作栏：图标 + 文字，点一下执行
tb = win.findChild(QToolBar, "actionToolBar")
check("快捷操作栏存在", tb is not None)
texts = [b.text() for b in tb.findChildren(app_qt.QToolButton)] if tb else []
for t in ("播放 / 暂停", "全屏", "字幕", "记一句", "转写本讲", "模拟考", "今日学习", "复习"):
    check("快捷按钮 " + t, any(t in x for x in texts), texts)

# 10. 左侧面板条每个按钮都有文字名
names = [b.text() for b in win._panel_btns]
check("面板条都有文字", all(names) and len(names) == 19, names)
check("面板条含关键面板", {"今日学习", "学习台", "刷题中心", "新手地图", "设置"} <= set(names), names)

# 11. 新手地图内容
guide_texts = [lb.text() for lb in win.dock_guide.findChildren(app_qt.QLabel)]
blob = "\n".join(guide_texts)
check("新手地图有标题", "新手小白地图" in blob)
check("新手地图有优先级", "资料分析" in blob and "判断推理" in blob)
check("新手地图有每日安排", "60 分钟" in blob)
check("新手地图有每周动作", "模拟考" in blob)

io.open(data_path, "w", encoding="utf-8").write(backup)
print("----")
print("LAYOUT_OK" if not fails else "LAYOUT_FAIL: " + ",".join(fails))
