# -*- coding: utf-8 -*-
"""播放器全屏 / 字幕开关 离屏冒烟测试"""
import io, os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
APP_DIR = r"C:\Users\Administrator\Desktop\考公学习助手"
sys.path.insert(0, APP_DIR)
data_path = os.path.join(APP_DIR, "data.json")
backup = io.open(data_path, encoding="utf-8").read()

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QMessageBox

import app_qt

QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.exec = lambda _self: 0

app = QApplication([])
win = app_qt.MainWindow()
win.show()
app.processEvents()

pane = win.video
fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ((" " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


# 1. 控件存在
check("btn_sub 存在", hasattr(pane, "btn_sub"))
check("btn_fs 存在", hasattr(pane, "btn_fs"))
check("字幕默认开", pane.btn_sub.isChecked() and "开" in pane.btn_sub.text(),
      pane.btn_sub.text())
check("全屏按钮文案", pane.btn_fs.text() == "⛶ 全屏", pane.btn_fs.text())

# 2. 字幕开关切换
pane.set_subtitle(False)
check("关闭字幕文案", not pane.btn_sub.isChecked() and "关" in pane.btn_sub.text(),
      pane.btn_sub.text())
check("关闭状态记录", pane._sub_on is False)
pane.set_subtitle(True)
check("重新打开字幕", pane._sub_on is True and "开" in pane.btn_sub.text())

# 3. 全屏进入 / 退出
orig_parent = pane.video.parent()
pane.enter_fullscreen()
app.processEvents()
check("进入全屏：video 换父窗口", pane.video.parent() is pane._fs and pane._fs is not None)
check("进入全屏：按钮变为退出", pane.btn_fs.text() == "⛶ 退出全屏", pane.btn_fs.text())
check("进入全屏：布局中已移出", pane._outer.indexOf(pane.video) == -1)

pane.exit_fullscreen()
app.processEvents()
check("退出全屏：video 回到面板", pane.video.parent() is pane)
check("退出全屏：布局位置恢复", pane._outer.indexOf(pane.video) == 0)
check("退出全屏：按钮复原", pane.btn_fs.text() == "⛶ 全屏")
check("退出全屏：框已清空", pane._fs is None)

# 4. Esc 退出全屏
pane.enter_fullscreen()
app.processEvents()
ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
pane.eventFilter(pane._fs, ev)
app.processEvents()
check("Esc 退出全屏", pane._fs is None and pane.video.parent() is pane)

# 5. 双击画面进入全屏
pane.eventFilter(pane.video, QEvent(QEvent.MouseButtonDblClick))
app.processEvents()
check("双击进入全屏", pane._fs is not None)
pane.eventFilter(pane._fs, QEvent(QEvent.MouseButtonDblClick))
app.processEvents()
check("双击退出全屏", pane._fs is None)

# 6. srt 路径挂载
srt = ""
for subj in ("资料分析", "判断推理", "言语理解", "数量关系", "常识判断"):
    d = os.path.join(APP_DIR, "转写", subj)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".srt"):
                srt = os.path.join(d, f)
                break
    if srt:
        break
check("找到测试 srt", bool(srt), srt)
if srt:
    pane._sub_path = srt
    check("_sub_path 赋值", pane._sub_path == srt)
    pane._attach_subtitle()          # VLC 可用时应无异常
    pane._ensure_subtitle_track()
    check("字幕接口调用不崩", True)

# 7. 打开一讲后 load 会带 srt（不实际播放，只验证调用链签名）
items = list(win.store.video_index.values())
if items:
    import inspect
    sig = inspect.signature(pane.load)
    check("load 支持 srt 参数", "srt" in sig.parameters)

win.video.release()
io.open(data_path, "w", encoding="utf-8").write(backup)

print("----")
print("PLAYER_SMOKE_OK" if not fails else "PLAYER_SMOKE_FAIL: " + ",".join(fails))
