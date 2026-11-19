# -*- coding: utf-8 -*-
"""考公学习助手 · PySide6 原型（今日学习 + 学习台）

设计目标：
1. 所有区块都是 QDockWidget —— 像 PS 面板一样可拉伸、拖出成浮窗、吸附回去；
2. 深色高级感（默认）/ 苹果浅色 双主题，写进 data.json settings.qt_theme；
3. 布局（面板位置、浮窗、窗口尺寸）自动保存进 settings.qt_state，下次原样恢复；
4. 数据层直接读写原有 data.json / plan.json / course_index.json 等，与 tk 版共存互不影响。
"""
import bisect
import calendar as cal_mod
import glob
import html as html_mod
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import webbrowser
from datetime import date, datetime, timedelta
from string import Template

from PySide6.QtCore import QByteArray, QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal, \
    QPropertyAnimation, QEasingCurve, QProcess, QUrl
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, \
    QPixmap, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDockWidget,
    QFileDialog, QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider,
    QSpinBox, QSplitter, QTabBar, QTabWidget, QTableWidget, QTableWidgetItem, QTextBrowser, QToolBar,
    QToolButton, QVBoxLayout, QWidget,
)

BASE = os.path.dirname(os.path.abspath(__file__))
PLAN_FILE = os.path.join(BASE, "plan.json")
COURSE_FILE = os.path.join(BASE, "course_index.json")
DATA_FILE = os.path.join(BASE, "data.json")
META_FILE = os.path.join(BASE, "lecture_meta.json")
KNOW_FILE = os.path.join(BASE, "knowledge.json")
TRANSCRIPT_DIR = os.path.join(BASE, "转写")
CACHE_DIR = os.path.join(BASE, "缓存")
NOTES_CACHE = os.path.join(CACHE_DIR, "lecture_notes.json")
TIDX_FILE = os.path.join(TRANSCRIPT_DIR, "index.json")
QUIZ_FILE = os.path.join(BASE, "quiz.json")
HN_FILE = os.path.join(BASE, "quiz_hn.json")
OCR_FILE = os.path.join(BASE, "资料", "题库", "ocr_questions.json")
ADVICE_FILE = os.path.join(BASE, "advice.json")
LAYOUT_VER = 6

RANKS = [
    (0, "备考新兵"), (300, "行测学徒"), (700, "刷题工兵"), (1200, "错题猎人"),
    (1800, "考场老兵"), (2500, "冲刺尖兵"), (3400, "上岸预备役"), (4500, "准上岸"),
]
QUOTES = [
    "今天不必学很多，但要真的开始。", "上岸不是某一天爆发，而是每天都来。",
    "先把最小的一步走完，动力会跟上。", "你与上岸之间，只差今天这一讲。",
    "做完 25 分钟，你会感谢现在的自己。", "错题不是打击，是命题人给你的提示。",
    "慢一点没关系，别停在这里。", "把不会的题，变成明天的会。",
    "情绪会波动，计划不会背叛你。", "今天多懂一个知识点，考场就少慌一秒。",
    "先完成，再完美。", "稳定输出，比偶尔拼命更接近上岸。",
    "你不需要状态好，只需要开始。", "每一次打勾，都是给未来的自己投票。",
    "再坚持一讲，排名就往前走一点。",
]
EB_INTERVALS = (1, 3, 7, 15)
BADGES = [
    ("clear1", "开门红", "通过第 1 关"),
    ("clear5", "五关斩将", "通过 5 关"),
    ("base", "筑基成功", "通过第 1—7 关"),
    ("acc50", "百题斩", "累计答对 50 题"),
    ("acc150", "千锤百炼", "累计答对 150 题"),
    ("streak3", "三日不辍", "连续打卡 3 天"),
    ("streak7", "七日成习", "连续打卡 7 天"),
    ("perfect", "满分通关", "一次通关考全对"),
    ("wrong0", "错题清零", "错题本清空（做题≥20）"),
    ("focus", "沉浸 100 分钟", "单日专注 ≥ 100 分钟"),
    ("lesson20", "课时收割机", "学完 20 个课时"),
    ("real50", "真题战士", "做 50 道真题"),
    ("combo10", "连击大师", "单次连击答对 10 题"),
    ("chest3", "宝箱猎人", "累计开启 3 天宝箱"),
    ("import3", "资料管家", "导入 3 份学习资料"),
]
SUBJ_MODULE = {"zl": "zl", "zl_ss": "zl", "pd_lj": "pd", "pd_tt": "pd",
               "pd_dy": "pd", "pd_lb": "pd", "yy_pd": "yy", "yy_ljtk": "yy",
               "sl": "sl", "sztl": "sl", "mind": "mix"}
VLC_PATHS = [os.path.join(BASE, "运行库", "vlc"),
             r"C:\Program Files\VideoLAN\VLC", r"C:\Program Files (x86)\VideoLAN\VLC"]
BACKUP_DIR = os.path.join(BASE, "备份")
RUNTIME_DIR = os.path.join(BASE, "运行库")


def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def backup_data(keep=30):
    """把 data.json 复制一份进 备份/，只保留最近 keep 份。返回备份路径，失败返回空串。"""
    if not os.path.exists(DATA_FILE):
        return ""
    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        dst = os.path.join(BACKUP_DIR, "data_%s.json" % datetime.now().strftime("%Y%m%d_%H%M%S"))
        shutil.copy2(DATA_FILE, dst)
    except Exception:
        return ""
    olds = sorted(glob.glob(os.path.join(BACKUP_DIR, "data_*.json")))
    for p in olds[:-keep]:
        try:
            os.remove(p)
        except Exception:
            pass
    return dst


def latest_backup():
    items = sorted(glob.glob(os.path.join(BACKUP_DIR, "data_*.json")))
    return items[-1] if items else ""


def rank_of(xp):
    name, idx = RANKS[0][1], 0
    for i, (need, n) in enumerate(RANKS):
        if xp >= need:
            name, idx = n, i
    return name, idx


def fmt_ms(ms):
    sec = max(0, int(ms // 1000))
    return "%02d:%02d" % (sec // 60, sec % 60)


def parse_srt_file(path):
    """极简 SRT 解析：返回 [{'start': 秒float, 'end': 秒, 'text': str}]"""
    try:
        raw = open(path, "r", encoding="utf-8-sig", errors="ignore").read()
    except Exception:
        return []
    out = []

    def to_sec(t):
        try:
            h, m, rest = t.strip().split(":")
            s, ms = rest.replace(".", ",").split(",")
            return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0
        except Exception:
            return 0.0

    for block in re.split(r"\n\s*\n", raw.replace("\r\n", "\n")):
        lines = [x.strip() for x in block.strip().split("\n") if x.strip()]
        if len(lines) < 2 or "-->" not in lines[0] and "-->" not in (lines[1] if len(lines) > 1 else ""):
            continue
        ti = 0 if "-->" in lines[0] else 1
        a, _, b = lines[ti].partition("-->")
        text = " ".join(lines[ti + 1:]).strip()
        if text:
            out.append({"start": to_sec(a), "end": to_sec(b), "text": text})
    return out


# ---------------------------------------------------------------- 主题
DARK = dict(
    name="dark", tb="#11141D", bg="#0B0D12", bg2="#10141D", card="#171C29",
    line="#272E40", text="#E9EBF4", muted="#98A1B6", faint="#5F6880",
    accent="#5B8CFF", accent2="#8A5CFF", accentH="#6E9AFF",
    sel="rgba(91,140,255,0.30)", hover="rgba(255,255,255,0.05)",
    btn="#1E2536", btnh="#262F47", btnp="#1A2130",
    track="#232A3C", thumb="#2E3650", thumbh="#3C4767",
    chipbg="rgba(91,140,255,0.14)", ok="#3ECF8E", bad="#FF6B6B", warn="#FFB454",
    baddim="rgba(255,107,107,0.22)", video="#000000",
)
LIGHT = dict(
    name="light", tb="#FBFBFD", bg="#F5F5F7", bg2="#FBFBFD", card="#FFFFFF",
    line="#E5E5EA", text="#1D1D1F", muted="#6E6E73", faint="#9A9AA0",
    accent="#0071E3", accent2="#5E5CE6", accentH="#1A82E8",
    sel="rgba(0,113,227,0.14)", hover="rgba(0,0,0,0.035)",
    btn="#F2F2F7", btnh="#E8E8ED", btnp="#E0E0E6",
    track="#E5E5EA", thumb="#C7C7CC", thumbh="#AEAEB2",
    chipbg="rgba(0,113,227,0.10)", ok="#248A3D", bad="#D70015", warn="#B45309",
    baddim="rgba(215,0,21,0.12)", video="#000000",
)
THEMES = {"dark": DARK, "light": LIGHT}

QSS_TPL = Template(r"""
* { font-family: "Microsoft YaHei UI", "PingFang SC", sans-serif; }
QMainWindow, QDialog { background: $bg; }
QMainWindow::separator { background: $bg2; width: 4px; height: 4px; }
QMainWindow::separator:hover { background: $accent; }
QWidget { color: $text; }
QToolTip { background: $card; color: $text; border: 1px solid $line; padding: 5px 9px; }

QToolBar { background: $tb; border-bottom: 1px solid $line; padding: 8px 10px; spacing: 8px; }
QToolBar QLabel { background: transparent; }
QToolBar QToolButton { background: transparent; border: 1px solid transparent; border-radius: 7px;
    padding: 6px 10px; color: $muted; }
QToolBar QToolButton:hover { background: $hover; color: $text; border-color: $line; }

QToolBar#actionToolBar { background: $bg2; border-bottom: 1px solid $line;
    padding: 4px 8px; spacing: 4px; }
QToolBar#actionToolBar QToolButton { padding: 4px 10px; border-radius: 7px;
    font-size: 9.5pt; color: $muted; }
QToolBar#actionToolBar QToolButton:hover { background: $hover; color: $text; border-color: $line; }

QToolBar#PanelBar { background: $tb; border-right: 1px solid $line; padding: 6px 4px; spacing: 3px; }
QToolBar#PanelBar QPushButton { text-align: left; padding: 2px 6px; border: 1px solid transparent;
    border-radius: 7px; background: transparent; color: $muted; font-size: 9pt; }
QToolBar#PanelBar QPushButton:hover { background: $hover; color: $text; border-color: $line; }
QToolBar#PanelBar QPushButton:checked { background: $chipbg; border-color: $accent; color: $text; }
QToolBar#PanelBar::separator { background: $line; height: 1px; margin: 5px 6px; }

QDockWidget { color: $text; font-weight: 700; font-size: 10pt; }
QDockWidget::title { background: $tb; padding: 8px 12px; border-bottom: 1px solid $line;
    border-top-left-radius: 10px; border-top-right-radius: 10px; }
QDockWidget::close-button, QDockWidget::float-button { border: none; border-radius: 7px;
    padding: 0px; background: transparent; }
QDockWidget::close-button:hover { background: $baddim; }
QDockWidget::float-button:hover { background: $sel; }
#DockTitleBar { background: $tb; border-bottom: 1px solid $line;
    border-top-left-radius: 10px; border-top-right-radius: 10px; }
#DockTitleText { background: transparent; color: $text; font-weight: 700; font-size: 10pt; }
#DockFloatBtn, #DockCloseBtn { background: transparent; border: none; border-radius: 8px;
    padding: 0px; }
#DockFloatBtn:hover { background: $sel; }
#DockFloatBtn:pressed { background: $chipbg; }
#DockCloseBtn:hover { background: $baddim; }
#DockCloseBtn:pressed { background: $baddim; }
#DockBody { background: $bg; }
QScrollArea#DockScroll { background: transparent; border: none; }
QScrollArea#DockScroll > QWidget > QWidget { background: $bg; }

QTabBar::tab { background: $tb; color: $muted; padding: 6px 10px; font-size: 9pt;
    border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 1px; }
QTabBar::tab:selected { background: $card; color: $text; }
QTabBar::tab:hover:!selected { color: $text; }

QPushButton[class="chipbtn"] { background: transparent; border: 1px solid $line;
    color: $muted; padding: 5px 8px; border-radius: 7px; font-size: 9.5pt; }
QPushButton[class="chipbtn"]:hover { color: $text; border-color: $accent; background: $hover; }

#GuideCard { background: $card; border: 1px solid $line; border-radius: 10px; }
#GuideBadge { background: $chipbg; color: $accent; border-radius: 13px;
    font-size: 10pt; font-weight: 700; }
#GuideKey { color: $muted; font-size: 9.5pt; }
#GuideVal { color: $text; font-size: 9.5pt; }

QPushButton { background: $btn; border: 1px solid $line; border-radius: 8px;
    padding: 7px 14px; color: $text; }
QPushButton:hover { background: $btnh; border-color: $accent; }
QPushButton:pressed { background: $btnp; }
QPushButton:disabled { color: $faint; background: $bg2; border-color: $line; }
QPushButton[class="primary"] { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 $accent, stop:1 $accent2); border: none; color: #FFFFFF; font-weight: 700;
    padding: 10px 20px; border-radius: 10px; font-size: 11pt; }
QPushButton[class="primary"]:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 $accentH, stop:1 $accent2); }
QPushButton[class="ghost"] { background: transparent; border: 1px solid $line; color: $muted; }
QPushButton[class="ghost"]:hover { color: $text; border-color: $accent; background: $hover; }
QPushButton[class="mini"] { padding: 4px 10px; border-radius: 6px; color: $muted; }
QPushButton[class="mini"]:hover { color: $text; }

QListWidget, QPlainTextEdit, QTextBrowser { background: $card; border: 1px solid $line;
    border-radius: 10px; padding: 6px; selection-background-color: $sel; outline: 0; }
QListWidget::item { padding: 6px 8px; border-radius: 6px; color: $text; }
QListWidget::item:hover { background: $hover; }
QListWidget::item:selected { background: $sel; border-left: 3px solid $accent; }

QCheckBox { spacing: 8px; padding: 5px 2px; background: transparent; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 5px;
    border: 1.5px solid $faint; background: transparent; }
QCheckBox::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked { border: none; background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 $accent, stop:1 $accent2); }

QProgressBar { background: $track; border: none; border-radius: 4px; max-height: 8px;
    min-height: 8px; color: transparent; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 $accent, stop:1 $accent2); border-radius: 4px; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $thumb; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $thumbh; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $thumb; border-radius: 5px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: $thumbh; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
QScrollArea { border: none; background: transparent; }

QMenu { background: $card; border: 1px solid $line; border-radius: 9px; padding: 6px; }
QMenu::item { padding: 7px 24px 7px 18px; border-radius: 5px; color: $text; }
QMenu::item:selected { background: $sel; }
QMenu::separator { height: 1px; background: $line; margin: 5px 10px; }

QSplitter::handle { background: $line; }
QFrame#VideoPane { background: $video; border-radius: 10px; }

QLabel[class="h1"] { font-size: 19pt; font-weight: 800; }
QLabel[class="h2"] { font-size: 12.5pt; font-weight: 700; }
QLabel[class="muted"] { color: $muted; }
QLabel[class="faint"] { color: $faint; }
QLabel[class="quote"] { color: $muted; font-style: italic; }
QLabel[class="chip"] { background: $chipbg; color: $accent; border-radius: 8px;
    padding: 3px 10px; font-weight: 700; }
QLabel[class="ok"] { color: $ok; }
QLabel[class="warn"] { color: $warn; }
QLabel#NowBar { background: $chipbg; color: $text; border-radius: 10px; padding: 10px 14px; }
QLabel#Toast { background: rgba(20,24,34,230); color: #FFFFFF; border-radius: 12px;
    padding: 10px 20px; font-weight: 600; }
QFrame#Card { background: $card; border: 1px solid $line; border-radius: 12px; }

QComboBox { background: $btn; border: 1px solid $line; border-radius: 7px;
    padding: 5px 10px; color: $text; min-width: 64px; }
QComboBox:hover { border-color: $accent; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: $card; border: 1px solid $line;
    selection-background-color: $sel; color: $text; outline: 0; }

QLineEdit, QSpinBox { background: $btn; border: 1px solid $line; border-radius: 7px;
    padding: 6px 10px; color: $text; selection-background-color: $sel; }
QLineEdit:focus, QSpinBox:focus { border-color: $accent; }
QSpinBox::up-button, QSpinBox::down-button { width: 16px; border: none; }

QTableWidget { background: $card; border: 1px solid $line; border-radius: 10px;
    gridline-color: $line; selection-background-color: $sel; outline: 0; }
QTableWidget::item { padding: 5px 8px; color: $text; border: none; }
QTableWidget::item:selected { background: $sel; }
QHeaderView::section { background: $tb; color: $muted; border: none;
    border-bottom: 1px solid $line; padding: 7px 8px; font-weight: 600; }

QSlider::groove:horizontal { background: $track; height: 6px; border-radius: 3px; }
QSlider::handle:horizontal { background: $accent; width: 18px; height: 18px;
    margin: -7px 0; border-radius: 9px; }
QSlider::handle:horizontal:hover { background: $accentH; }
QSlider::sub-page:horizontal { background: $accent; border-radius: 3px; }
""")


# ---------------------------------------------------------------- 数据层
class Store:
    """读写 data.json 与课程/计划配置，逻辑与 tk 版 app.py 对齐。"""

    def __init__(self):
        self.plan = load_json(PLAN_FILE, {}) or {}
        self.course = load_json(COURSE_FILE, {}) or {}
        self.meta = load_json(META_FILE, {}) or {}
        self.knowledge = load_json(KNOW_FILE, {}) or {}
        self.tidx = load_json(TIDX_FILE, {}) or {}
        self.notes_cache = load_json(NOTES_CACHE, {}) or {}
        self.advice = load_json(ADVICE_FILE, {"items": []}) or {"items": []}
        self.data = load_json(DATA_FILE, {}) or {}
        d = self.data
        for k, v in (("days", {}), ("levels", {}), ("wrong", []), ("xp", 0),
                     ("courses", {}), ("notes", {}), ("settings", {}), ("progress", {}),
                     ("combo", 0), ("combo_best", 0), ("chests", {}), ("imports", []),
                     ("review", {}), ("week_checks", {}), ("badges", {}),
                     ("sessions", []), ("lecture_quiz", {}), ("exams", [])):
            d.setdefault(k, v)
        d.setdefault("stats", {"answered": 0, "correct": 0})
        d["stats"].setdefault("daily", {})
        if not isinstance(d.get("wrong"), list):
            d["wrong"] = []

        # 题库：原创专项 + 河南真题 + OCR 题本（并入对应模块）
        self.quiz = load_json(QUIZ_FILE, {}) or {}
        self.hn = load_json(HN_FILE, None)
        self.ocr_questions = load_json(OCR_FILE, {}) or {}
        qq = self.quiz.setdefault("questions", {})
        if isinstance(self.ocr_questions, dict):
            for mod, qs in self.ocr_questions.items():
                if mod in qq and isinstance(qs, list):
                    qq[mod].extend(qs)

        self._index_course()

        self.start_date = datetime.strptime(
            self.plan.get("start_date", "2026-11-09"), "%Y-%m-%d").date()
        self.exam_date = datetime.strptime(
            self.plan.get("exam_date", "2027-03-13"), "%Y-%m-%d").date()
        self.today = date.today()
        weeks = self.plan.get("weeks", [{}])
        self.week_no = max(1, min(len(weeks), (self.today - self.start_date).days // 7 + 1))

    def save(self):
        save_json(DATA_FILE, self.data)

    def _index_course(self):
        self.course_items = {}
        self.video_index = {}
        for s in self.course.get("subjects", []):
            for seq, it in enumerate(s.get("items", []), 1):
                rec = dict(it)
                rec["subject"] = s["key"]
                rec["subject_name"] = s["name"]
                rec["seq"] = seq
                self.course_items[(s["key"], seq)] = rec
                if int(it.get("no") or 0) > 0:
                    self.course_items[(s["key"], it.get("no"), it.get("part") or "")] = rec
                    self.course_items[(s["key"], it.get("no"), "")] = rec
                self.video_index[it["video"]] = rec

    def reload_course(self):
        """重新读取 course_index.json（换课程目录 / 重新生成索引后调用）。"""
        self.course = load_json(COURSE_FILE, {}) or {}
        self._index_course()
        return self.course

    # ---------- 今日 ----------
    def week_plan(self, n=None):
        return self.plan["weeks"][(n or self.week_no) - 1]

    def tasks_for_today(self):
        wp = self.week_plan()
        return list(wp.get("weekend") if self.today.weekday() >= 5 else wp.get("daily") or [])

    def day_record(self, d=None):
        key = (d or self.today).isoformat()
        rec = self.data["days"].setdefault(key, {"checks": [], "q": "", "acc": "", "note": ""})
        rec.setdefault("checks", [])
        rec.setdefault("focus", 0)
        return rec

    def is_complete(self, d):
        rec = self.data["days"].get(d.isoformat())
        return bool(rec and rec.get("checks") and all(rec["checks"]))

    def streak(self):
        cur = self.today if self.is_complete(self.today) else self.today - timedelta(days=1)
        n = 0
        while self.is_complete(cur):
            n += 1
            cur -= timedelta(days=1)
        return n

    def rank(self):
        return rank_of(self.data.get("xp", 0))

    def add_xp(self, n):
        n = int(n)
        if n <= 0:
            return None
        old = self.rank()[1]
        self.data["xp"] = self.data.get("xp", 0) + n
        new = self.rank()[1]
        return old, new

    # ---------- 课程 / 讲次 ----------
    def course_of(self, les):
        if not isinstance(les, dict):
            return None
        return (self.course_items.get((les.get("subject", ""), les.get("no", 0),
                                      les.get("part", "") or ""))
                or self.course_items.get((les.get("subject", ""), les.get("no", 0), "")))

    def all_lectures(self):
        out = []
        for n, wp in enumerate(self.plan.get("weeks", []), 1):
            for les in wp.get("lessons", []):
                out.append((n, self.course_of(les), les))
        return out

    def current_lecture(self):
        lets = self.all_lectures()
        for n, item, les in lets:
            if item and not self.course_done(item):
                return n, item, les
        for n, item, les in lets:
            if item:
                return n, item, les
        return None, None, None

    def course_done(self, item):
        return bool(item) and bool(self.data["courses"].get(item["video"], {}).get("done"))

    def set_course_done(self, item, done):
        rec = self.data["courses"].setdefault(item["video"], {})
        rec["done"] = done
        if done:
            rec["ts"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        else:
            rec.pop("ts", None)

    def video_path(self, item):
        return os.path.join(self.course.get("root", ""), item["video"]) if item else ""

    def srt_of(self, item):
        if not item:
            return ""
        rec = self.tidx.get(item["video"])
        if rec and rec.get("srt"):
            p = os.path.join(BASE, rec["srt"])
            if os.path.exists(p):
                return p
        p = os.path.join(TRANSCRIPT_DIR, item.get("subject", ""),
                         f"{item.get('no', 0)}{item.get('part') or ''}.srt")
        return p if os.path.exists(p) else ""

    @staticmethod
    def lecture_name(item, les=None):
        if not item:
            return (les or {}).get("name", "")
        part = item.get("part") or ""
        return f"{item.get('subject_name', '')} 第{item.get('no')}讲" + \
               (part if part in ("上", "下") else "")

    # ---------- 导入资料 ----------
    def day_capacity(self, d):
        st = self.data.get("settings", {}) or {}
        ov = (st.get("time_overrides") or {}).get(d.isoformat())
        if ov:
            return max(10, int(ov))
        return max(10, int(st.get("minutes_weekend" if d.weekday() >= 5
                                  else "minutes_weekday", 180 if d.weekday() >= 5 else 90)))

    def imports_due(self):
        today = date.today().isoformat()
        out = [m for m in self.data.get("imports", [])
               if m.get("status") != "done" and (m.get("plan_date") or today) <= today]
        out.sort(key=lambda m: (m.get("plan_date", ""), m.get("added", "")))
        return out[:8]

    @staticmethod
    def import_task_text(r):
        kind, name, mins = r.get("kind"), r.get("name", "资料"), r.get("minutes", 20)
        return {"video": f"看完视频《{name}》约 {mins} 分钟，记 3 条要点",
                "pdf": f"精读《{name}》约 {mins} 分钟，做完随手练",
                "image": f"过一遍图片资料《{name}》约 {mins} 分钟",
                "word": f"整理《{name}》要点约 {mins} 分钟",
                "excel": f"过一遍表格《{name}》约 {mins} 分钟"}.get(
            kind, f"学习《{name}》约 {mins} 分钟")

    # ---------- 艾宾浩斯 ----------
    def review_due(self, today=None):
        today = today or date.today().isoformat()
        due = [dict(r, _key=k) for k, r in self.data.get("review", {}).items()
               if r.get("due", today) <= today]
        random.shuffle(due)
        return due

    @staticmethod
    def _eb_key(q):
        if q.get("paper") and q.get("no"):
            return f"{q['paper']}#{q['no']}"
        if q.get("q"):
            return "Q:" + q["q"][:30]
        return f"{id(q)}"

    def _schedule_review(self, q, correct=False):
        key = self._eb_key(q)
        today = date.today()
        rv = self.data["review"]
        cur = rv.get(key)
        if correct:
            if not cur:
                return
            stage = cur.get("stage", 0) + 1
            if stage >= len(EB_INTERVALS):
                rv.pop(key, None)
                return
            due = today + timedelta(days=EB_INTERVALS[stage])
            rv[key] = {"stage": stage, "due": due.isoformat(), "last": today.isoformat(),
                       "q": q.get("q", ""), "o": q.get("o", []), "a": q.get("a", 0),
                       "e": q.get("e", ""), "module": q.get("module", "")}
        else:
            due = today + timedelta(days=EB_INTERVALS[0])
            rv[key] = {"stage": 0, "due": due.isoformat(), "last": today.isoformat(),
                       "q": q.get("q", ""), "o": q.get("o", []), "a": q.get("a", 0),
                       "e": q.get("e", ""), "module": q.get("module", "")}

    def record_answer(self, q, ok):
        key = q["q"]
        mod = q.get("module", "") or "mix"
        daily = self.data["stats"].setdefault("daily", {})
        rec = daily.setdefault(date.today().isoformat(), {}).setdefault(
            mod, {"ans": 0, "cor": 0})
        rec["ans"] += 1
        if ok:
            rec["cor"] += 1
        self._schedule_review(q, correct=ok)
        gained = 0
        if ok:
            self.data["wrong"] = [w for w in self.data["wrong"] if w["q"] != key]
            combo = int(self.data.get("combo", 0) or 0) + 1
            self.data["combo"] = combo
            if combo > int(self.data.get("combo_best", 0) or 0):
                self.data["combo_best"] = combo
            if combo >= 2:
                gained = min(combo, 10) * 2
                self.add_xp(gained)
        else:
            self.data["combo"] = 0
            exist = [w for w in self.data["wrong"] if w["q"] == key]
            if exist:
                exist[0]["n"] = exist[0].get("n", 1) + 1
            else:
                self.data["wrong"].append(
                    {"module": q.get("module", ""), "q": q["q"], "o": q["o"],
                     "a": q["a"], "e": q.get("e", ""), "n": 1,
                     "material": q.get("material", ""), "paper": q.get("paper", ""),
                     "ts": datetime.now().strftime("%Y-%m-%d %H:%M")})
        return gained

    # ---------- 知识点匹配 ----------
    @staticmethod
    def _title_tokens(text):
        parts = re.findall(r"[一-龥]{2,}", text or "")
        stop = {"基础", "专项", "训练", "综合", "概述", "讲解", "第一讲", "第二讲"}
        return [p for p in parts if p not in stop][:8]

    def match_points(self, item, segs):
        if not item or not self.knowledge:
            return []
        mod = SUBJ_MODULE.get(item.get("subject", ""), "mix")
        pool = list(self.knowledge.get(mod) or []) + list(self.knowledge.get("mix") or [])
        title = (item.get("title") or "") + " " + (item.get("subject_name") or "")
        blob = " ".join(s.get("text", "") for s in segs) if segs else ""
        scored, seen = [], set()
        for p in pool:
            if p.get("id") in seen:
                continue
            seen.add(p.get("id"))
            score = 0
            for tag in p.get("tags", []):
                if not tag:
                    continue
                if tag in title:
                    score += 4
                elif tag in blob:
                    score += 1
            scored.append((score, p))
        scored.sort(key=lambda x: -x[0])
        hit = [p for s, p in scored if s > 0][:5]
        return hit or [p for s, p in scored[:3]]

    @staticmethod
    def ts_to_ms(t):
        try:
            nums = [int(x) for x in str(t or "").strip().split(":")]
        except Exception:
            return None
        if len(nums) == 2:
            return (nums[0] * 60 + nums[1]) * 1000
        if len(nums) == 3:
            return (nums[0] * 3600 + nums[1] * 60 + nums[2]) * 1000
        return None

    # ---------- 题库 ----------
    def module_questions(self, mod):
        qs = self.quiz.get("questions", {})
        if mod == "mix":
            pool = []
            for v in qs.values():
                pool.extend(v)
            return pool
        return list(qs.get(mod, []))

    def pick(self, mod, k=5):
        pool = [dict(q, module=q.get("module") or mod) for q in self.module_questions(mod)]
        if len(pool) <= k:
            random.shuffle(pool)
            return pool
        return random.sample(pool, k)

    def module_name(self, mod):
        return self.quiz.get("modules", {}).get(mod, {}).get("name", mod or "综合")

    # ---------- 闯关 ----------
    def level_state(self, n):
        st = self.data["levels"].setdefault(str(n), {})
        st.setdefault("clear", False)
        st.setdefault("best", 0)
        st.setdefault("lessons", [])
        st.setdefault("notes", {})
        return st

    def is_unlocked(self, n):
        return n <= 1 or self.level_state(n - 1).get("clear", False)

    def cleared_count(self):
        return sum(1 for n in range(1, len(self.plan.get("weeks", [])) + 1)
                   if self.level_state(n).get("clear"))

    def lessons_done(self):
        return sum(1 for v in self.data.get("courses", {}).values() if v.get("done"))

    # ---------- 统计 ----------
    def module_mastery(self):
        out = {}
        for _d, mods in self.data["stats"].get("daily", {}).items():
            for m, r in mods.items():
                rec = out.setdefault(m, {"ans": 0, "cor": 0})
                rec["ans"] += r.get("ans", 0)
                rec["cor"] += r.get("cor", 0)
        return out

    def day_minutes(self, d):
        rec = self.data["days"].get(d.isoformat(), {})
        return int(rec.get("focus", 0)) + int(rec.get("app", 0))

    def next_step(self):
        for n in range(1, len(self.plan.get("weeks", [])) + 1):
            st = self.level_state(n)
            if st.get("clear"):
                continue
            if not self.is_unlocked(n):
                break
            wp = self.plan["weeks"][n - 1]
            lessons = wp.get("lessons") or self.quiz["levels"][n - 1].get("lessons", [])
            for i, les in enumerate(lessons):
                item = self.course_of(les)
                done = self.course_done(item) if item else \
                    (bool(st["lessons"][i]) if i < len(st["lessons"]) else False)
                name = les.get("name") or (item or {}).get("title", "")
                if not done:
                    return f"现在做：第 {n} 关《{wp['theme']}》→「{name}」"
            return f"现在做：第 {n} 关课时已看完 → 点「开始通关考」，对 4 题过关"
        return "18 关全部通关，现在只做两件事：整套真题限时 + 错题清零。"

    def replan_imports(self, save=True):
        day = date.today()
        used = 0
        cap = self.day_capacity(day)
        for m in self.data.get("imports", []):
            if m.get("status") == "done":
                continue
            mins = int(m.get("minutes", 20))
            if used and used + mins > cap:
                day += timedelta(days=1)
                used = 0
                cap = self.day_capacity(day)
            m["plan_date"] = day.isoformat()
            used += mins
        if save:
            self.save()


# ---------------------------------------------------------------- 时间线
class Timeline(QWidget):
    seeked = Signal(float)
    previewed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(26)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.ratio = 0.0
        self.hover = -1.0
        self._drag = False
        self.colors = dict(DARK)

    def set_colors(self, c):
        self.colors = c
        self.update()

    def set_ratio(self, r):
        self.ratio = max(0.0, min(1.0, r))
        self.update()

    def _at(self, x):
        return max(0.0, min(1.0, (x - 8) / max(1, self.width() - 16)))

    def paintEvent(self, _e):
        c = self.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width() - 16, self.height()
        cy = h / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["track"]))
        p.drawRoundedRect(8, int(cy - 3), w, 6, 3, 3)
        if self.ratio > 0:
            g = QLinearGradient(8, 0, 8 + w, 0)
            g.setColorAt(0, QColor(c["accent"]))
            g.setColorAt(1, QColor(c["accent2"]))
            p.setBrush(g)
            p.drawRoundedRect(8, int(cy - 3), int(w * self.ratio), 6, 3, 3)
        p.setPen(QPen(QColor(c["faint"]), 1))
        for f in (0.25, 0.5, 0.75):
            x = 8 + w * f
            p.drawLine(int(x), int(cy - 5), int(x), int(cy + 5))
        if 0 <= self.hover <= 1:
            p.setPen(QPen(QColor(c["faint"]), 1, Qt.DashLine))
            x = 8 + w * self.hover
            p.drawLine(int(x), 2, int(x), h - 2)
        if self.ratio > 0:
            x = 8 + w * self.ratio
            p.setPen(QPen(QColor(c["accent"]), 2))
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(int(x - 6), int(cy - 6), 12, 12)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = True
            self.seeked.emit(self._at(e.position().x()))

    def mouseMoveEvent(self, e):
        r = self._at(e.position().x())
        if self._drag:
            self.seeked.emit(r)
        else:
            self.hover = r
            self.previewed.emit(r)
            self.update()

    def mouseReleaseEvent(self, _e):
        self._drag = False

    def leaveEvent(self, _e):
        self.hover = -1.0
        self.update()


# ---------------------------------------------------------------- 视频
class VideoPane(QFrame):
    timeTick = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoPane")
        self.available = False
        self.player = None
        self.instance = None
        self._vlc = None
        self._rate = 1.0
        self._fs = None
        self._sub_on = True
        self._sub_path = ""

        lay = QVBoxLayout(self)
        self._outer = lay
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)
        self.video = QWidget(self)
        self.video.setStyleSheet("background:#000000;border-radius:8px;")
        self.video.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.video.setAttribute(Qt.WA_DontCreateNativeAncestors)
        self.video.installEventFilter(self)
        lay.addWidget(self.video, 1)

        self.tip = QLabel("", self)
        self.tip.setAlignment(Qt.AlignCenter)
        self.tip.setStyleSheet("color:#8B93A7;background:transparent;font-size:11pt;")
        self.tip.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.tip.hide()

        self.timeline = Timeline(self)
        lay.addWidget(self.timeline)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.btn_play = QPushButton("▶")
        self.btn_play.setFixedWidth(64)
        self.btn_play.clicked.connect(self.toggle)
        row.addWidget(self.btn_play)
        for text, delta in (("−10s", -10000), ("+10s", 10000)):
            b = QPushButton(text)
            b.setProperty("class", "mini")
            b.clicked.connect(lambda _=False, d=delta: self.jump(d))
            row.addWidget(b)
        row.addSpacing(8)
        self.cb_rate = QComboBox()
        for r in (0.75, 1.0, 1.25, 1.5, 2.0):
            self.cb_rate.addItem(f"{r:g}x", r)
        self.cb_rate.setCurrentIndex(1)
        self.cb_rate.setFixedWidth(82)
        self.cb_rate.setToolTip("播放速度")
        self.cb_rate.currentIndexChanged.connect(
            lambda i: self.set_rate(self.cb_rate.itemData(i)))
        row.addWidget(self.cb_rate)
        row.addSpacing(8)
        self.btn_sub = QPushButton("字幕 开")
        self.btn_sub.setProperty("class", "mini")
        self.btn_sub.setCheckable(True)
        self.btn_sub.setChecked(True)
        self.btn_sub.setToolTip("显示 / 隐藏视频里的内嵌字幕（本讲需已转写）")
        self.btn_sub.clicked.connect(lambda _=False: self.set_subtitle())
        row.addWidget(self.btn_sub)
        self.btn_fs = QPushButton("⛶ 全屏")
        self.btn_fs.setProperty("class", "mini")
        self.btn_fs.setToolTip("全屏播放：Esc 或双击画面退出")
        self.btn_fs.clicked.connect(self.toggle_fullscreen)
        row.addWidget(self.btn_fs)
        row.addStretch(1)
        self.lbl_time = QLabel("00:00/00:00")
        self.lbl_time.setProperty("class", "muted")
        self.lbl_time.setMinimumWidth(110)
        self.lbl_time.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self.lbl_time)
        lay.addLayout(row)

        try:
            for p in VLC_PATHS:
                if os.path.exists(os.path.join(p, "libvlc.dll")):
                    os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")
                    plugins = os.path.join(p, "plugins")
                    if os.path.isdir(plugins):
                        os.environ["VLC_PLUGIN_PATH"] = plugins
                    break
            import vlc
            self._vlc = vlc
            self.instance = vlc.Instance(["--no-video-title-show", "--quiet", "--no-osd"])
            self.player = self.instance.media_player_new()
            self.available = True
        except Exception as e:
            self.tip.setText("未检测到 VLC 播放器\n\n请安装 64 位 VLC 后重启程序")
            self.tip.show()

        self.timer = QTimer(self)
        self.timer.setInterval(400)
        self.timer.timeout.connect(self._poll)
        self.timer.start()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.video.parent() is self:
            self.tip.setGeometry(self.video.geometry())

    def minimumSizeHint(self):
        # 控制栏按钮多，默认最小宽度会被撑到 800+，这里放开让面板可自由缩窄
        return QSize(320, 180)

    def _bind(self):
        if self.available:
            try:
                self.player.set_hwnd(int(self.video.winId()))
            except Exception:
                pass

    def load(self, path, start_ms=0, srt=""):
        if not self.available:
            return False
        if not str(path).startswith(("http", "rtsp", "rtmp")) and not os.path.exists(path):
            self.tip.setText("文件不存在：\n" + path)
            self.tip.show()
            return False
        try:
            self.player.set_media(self.instance.media_new(path))
            self._sub_path = srt if (srt and os.path.exists(srt)) else ""
            self._attach_subtitle()
            self._bind()
            self.player.play()
            QTimer.singleShot(700, self._ensure_subtitle_track)
            if start_ms and start_ms > 2000:
                QTimer.singleShot(1200, lambda: self.seek_ms(start_ms))
            self.tip.hide()
            return True
        except Exception as e:
            self.tip.setText("播放失败：" + str(e))
            self.tip.show()
            return False

    # ---------- 字幕 ----------
    def _attach_subtitle(self):
        """把本讲 srt 作为外挂字幕挂到 VLC，视频里就能看到字幕。"""
        if not (self.available and self._sub_path):
            return
        try:
            self.player.add_slave(self._vlc.MediaSlaveType.subtitle, self._sub_path, True)
        except Exception:
            pass

    def _ensure_subtitle_track(self):
        """播放后兜底：外挂字幕若没自动挂上，直接按文件加载一次。"""
        if not (self.available and self._sub_path):
            return
        try:
            if self.player.video_get_spu_count() <= 1:
                self.player.video_set_subtitle_file(self._sub_path)
        except Exception:
            pass
        if not self._sub_on:
            QTimer.singleShot(200, lambda: self._apply_spu(False))

    def _spu_ids(self):
        ids = []
        try:
            desc = self.player.video_get_spu_description() or []
        except Exception:
            desc = []
        for it in desc:
            try:
                sid = int(it[0])
            except Exception:
                continue
            if sid >= 0:
                ids.append(sid)
        return ids

    def _apply_spu(self, on):
        if not self.available:
            return
        try:
            if not on:
                self.player.video_set_spu(-1)
                return
            ids = self._spu_ids()
            if ids:
                self.player.video_set_spu(ids[-1])
        except Exception:
            pass

    def set_subtitle(self, on=None):
        if on is None:
            on = self.btn_sub.isChecked()
        self._sub_on = bool(on)
        self.btn_sub.setChecked(self._sub_on)
        self.btn_sub.setText("字幕 开" if self._sub_on else "字幕 关")
        self._apply_spu(self._sub_on)

    # ---------- 全屏 ----------
    def toggle_fullscreen(self):
        if self._fs is None:
            self.enter_fullscreen()
        else:
            self.exit_fullscreen()

    def enter_fullscreen(self):
        if self._fs is not None:
            return
        w = QWidget(None, Qt.Window | Qt.FramelessWindowHint)
        w.setAttribute(Qt.WA_DeleteOnClose, False)
        w.setStyleSheet("background:#000000;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.video.setParent(w)
        self.video.setStyleSheet("background:#000000;border-radius:0;")
        lay.addWidget(self.video)
        w.installEventFilter(self)
        self._fs = w
        self.btn_fs.setText("⛶ 退出全屏")
        w.showFullScreen()
        QTimer.singleShot(80, self._bind)

    def exit_fullscreen(self):
        w = self._fs
        if w is None:
            return
        self._fs = None
        w.removeEventFilter(self)
        self.video.setStyleSheet("background:#000000;border-radius:8px;")
        self._outer.insertWidget(0, self.video, 1)
        self.video.show()
        w.hide()
        w.deleteLater()
        self.btn_fs.setText("⛶ 全屏")
        QTimer.singleShot(80, self._bind)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Close and obj is self._fs:
            self.exit_fullscreen()
            return False
        if t == QEvent.KeyPress and self._fs is not None and ev.key() == Qt.Key_Escape:
            self.exit_fullscreen()
            return True
        if t == QEvent.MouseButtonDblClick and (obj is self.video or obj is self._fs):
            self.toggle_fullscreen()
            return True
        return super().eventFilter(obj, ev)

    def toggle(self):
        if self.available:
            self.player.pause() if self.player.is_playing() else self.player.play()

    def play(self):
        if self.available:
            self.player.play()

    def jump(self, delta):
        self.seek_ms(self.position_ms() + delta)

    def seek_ms(self, ms):
        if self.available:
            try:
                self.player.set_time(int(max(0, ms)))
            except Exception:
                pass

    def position_ms(self):
        try:
            return max(0, int(self.player.get_time())) if self.available else 0
        except Exception:
            return 0

    def duration(self):
        try:
            d = int(self.player.get_length()) if self.available else 0
            return d if d > 0 else 0
        except Exception:
            return 0

    def set_rate(self, x):
        if self.available:
            try:
                self.player.set_rate(float(x))
            except Exception:
                pass
        self._rate = float(x)
        idx = self.cb_rate.findData(self._rate)
        if idx >= 0 and idx != self.cb_rate.currentIndex():
            self.cb_rate.blockSignals(True)
            self.cb_rate.setCurrentIndex(idx)
            self.cb_rate.blockSignals(False)

    def _poll(self):
        if not self.available:
            return
        try:
            self.btn_play.setText("⏸" if self.player.is_playing() else "▶")
            self.timeTick.emit(self.position_ms(), self.duration())
        except Exception:
            pass

    def release(self):
        self.exit_fullscreen()
        if self.available:
            try:
                self.player.stop()
                self.player.release()
                self.instance.release()
            except Exception:
                pass
            self.available = False


# ---------------------------------------------------------------- 答题窗
class QuizDialog(QDialog):
    """通用答题窗：选项 → 判定对错 → 解析默认收起（点按钮展开）。
    与 tk 版 QuizWindow 对齐：对 +10 XP / 错 +2 XP，写全局统计与真题计数，
    结束时回调 on_finish(correct, total, wrongs)。"""

    def __init__(self, parent, store, questions, title="复习",
                 on_finish=None, source=""):
        super().__init__(parent)
        self.store = store
        self.questions = questions
        self.on_finish = on_finish
        self.source = source
        self.idx = 0
        self.correct = 0
        self.wrongs = []
        self.answered = False
        self.exp_open = False
        self.setWindowTitle(title)
        self.setMinimumSize(600, 480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(12)
        row0 = QHBoxLayout()
        self.lbl_prog = QLabel("")
        self.lbl_prog.setProperty("class", "muted")
        row0.addWidget(self.lbl_prog)
        row0.addStretch(1)
        if source:
            chip = QLabel(source)
            chip.setProperty("class", "chip")
            row0.addWidget(chip)
        lay.addLayout(row0)
        self.lbl_q = QLabel("")
        self.lbl_q.setProperty("class", "h2")
        self.lbl_q.setWordWrap(True)
        lay.addWidget(self.lbl_q)
        self.opt_btns = []
        for i in range(4):
            b = QPushButton("")
            b.setCheckable(True)
            b.setStyleSheet("text-align:left;padding:10px 14px;")
            b.clicked.connect(lambda _=False, k=i: self._pick(k))
            lay.addWidget(b)
            self.opt_btns.append(b)
        self.lbl_fb = QLabel("")
        self.lbl_fb.setWordWrap(True)
        lay.addWidget(self.lbl_fb)
        self.tb_exp = QTextBrowser()
        self.tb_exp.setMaximumHeight(140)
        self.tb_exp.hide()
        lay.addWidget(self.tb_exp)
        row = QHBoxLayout()
        self.btn_exp = QPushButton("查看解析")
        self.btn_exp.setProperty("class", "ghost")
        self.btn_exp.clicked.connect(self._toggle_exp)
        self.btn_exp.hide()
        self.btn_submit = QPushButton("提交")
        self.btn_submit.setProperty("class", "primary")
        self.btn_submit.clicked.connect(self._submit)
        self.btn_next = QPushButton("下一题 →")
        self.btn_next.clicked.connect(self._next)
        self.btn_next.hide()
        row.addWidget(self.btn_exp)
        row.addStretch(1)
        row.addWidget(self.btn_submit)
        row.addWidget(self.btn_next)
        lay.addLayout(row)
        self._show()

    def _pick(self, k):
        if self.answered:
            return
        for i, b in enumerate(self.opt_btns):
            b.setChecked(i == k)

    def _show(self):
        q = self.questions[self.idx]
        self.answered = False
        self.exp_open = False
        self.lbl_prog.setText(f"第 {self.idx + 1} / {len(self.questions)} 题")
        self.lbl_q.setText(q.get("q", ""))
        for i, b in enumerate(self.opt_btns):
            o = q.get("o", [])
            b.setText(chr(65 + i) + ".  " + (o[i] if i < len(o) else ""))
            b.setChecked(False)
            b.setEnabled(True)
            b.setStyleSheet("text-align:left;padding:10px 14px;")
        self.lbl_fb.setText("")
        self.tb_exp.hide()
        self.btn_exp.hide()
        self.btn_submit.show()
        self.btn_next.hide()

    def _submit(self):
        if self.answered:
            return
        sel = next((i for i, b in enumerate(self.opt_btns) if b.isChecked()), -1)
        if sel < 0:
            return
        self.answered = True
        q = self.questions[self.idx]
        ok = sel == q.get("a", 0)
        self._last_ok = ok
        if ok:
            self.correct += 1
            self.store.add_xp(10)
        else:
            self.wrongs.append(q)
            self.store.add_xp(2)
        st = self.store.data.setdefault("stats", {"answered": 0, "correct": 0})
        st["answered"] = st.get("answered", 0) + 1
        if ok:
            st["correct"] = st.get("correct", 0) + 1
        if q.get("paper"):
            st["real"] = st.get("real", 0) + 1
        self.store.record_answer(q, ok)
        self.store.save()
        c = getattr(self.store, "colors", DARK)
        for i, b in enumerate(self.opt_btns):
            b.setEnabled(False)
            if i == q.get("a", 0):
                b.setStyleSheet(f"text-align:left;padding:10px 14px;border:1.5px solid {c['ok']};")
            elif i == sel:
                b.setStyleSheet(f"text-align:left;padding:10px 14px;border:1.5px solid {c['bad']};")
        self.lbl_fb.setProperty("class", "ok" if ok else "warn")
        self.lbl_fb.setText("✓ 答对了 +10 XP" if ok else "✗ 答错了 +2 XP，已进错题本")
        self.btn_exp.show()
        self.btn_submit.hide()
        self.btn_next.show()
        self.btn_next.setText("看结果 →" if self.idx + 1 >= len(self.questions) else "下一题 →")

    def _toggle_exp(self):
        if not self.answered:
            return
        self.exp_open = not self.exp_open
        if self.exp_open:
            q = self.questions[self.idx]
            exp = q.get("e") or "见原卷。"
            paper = f"<br><span style='opacity:.7'>—— {q['paper']} 第 {q.get('no', '')} 题</span>" \
                if q.get("paper") else ""
            self.tb_exp.setHtml(f"<b>正确答案：{chr(65 + q.get('a', 0))}</b><br>{exp}{paper}")
            self.tb_exp.show()
            self.btn_exp.setText("收起解析")
        else:
            self.tb_exp.hide()
            self.btn_exp.setText("查看解析")

    def _next(self):
        self.idx += 1
        if self.idx >= len(self.questions):
            if self.on_finish:
                try:
                    self.on_finish(self.correct, len(self.questions), self.wrongs)
                except Exception:
                    pass
            self.accept()
        else:
            self._show()


# ---------------------------------------------------------------- 面板标题栏
def dock_btn_icon(kind, color, size=72):
    """手绘面板标题栏图标（矢量绘制，任意缩放都清晰）。
    kind: close 关闭 / float 浮出 / dock 吸附回主界面"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(size * 0.10)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    if kind == "close":
        m = size * 0.30
        p.drawLine(QPointF(m, m), QPointF(size - m, size - m))
        p.drawLine(QPointF(size - m, m), QPointF(m, size - m))
        p.end()
        return QIcon(pm)

    if kind == "float":
        # 「浮出」：左下一个小面板 + 一条冲向右上角的箭头
        p.drawRoundedRect(QRectF(size * 0.10, size * 0.50, size * 0.40, size * 0.40),
                          size * 0.09, size * 0.09)
        tip = QPointF(size * 0.82, size * 0.18)
        p.drawLine(QPointF(size * 0.42, size * 0.58), tip)
        p.drawLine(tip, QPointF(size * 0.82, size * 0.40))
        p.drawLine(tip, QPointF(size * 0.60, size * 0.18))
    else:
        # 「吸回」：一条底座 + 一支向下的箭头
        p.drawLine(QPointF(size * 0.18, size * 0.80), QPointF(size * 0.82, size * 0.80))
        tip = QPointF(size * 0.50, size * 0.62)
        p.drawLine(QPointF(size * 0.50, size * 0.18), tip)
        p.drawLine(tip, QPointF(size * 0.32, size * 0.44))
        p.drawLine(tip, QPointF(size * 0.68, size * 0.44))
    p.end()
    return QIcon(pm)


def emoji_icon(ch, size=18):
    """把 emoji 画成小图标，放到带文字的按钮前面。"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.TextAntialiasing)
    f = QFont("Segoe UI Emoji")
    f.setPixelSize(max(10, int(size * 0.92)))
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, ch)
    p.end()
    return QIcon(pm)


class DockTitleBar(QWidget):
    """自绘面板标题栏：标题 + 「浮出/吸附」+「关闭」两个 26px 按钮。

    不用 Qt 系统标题按钮，避免不同样式下图标缩成一个点、点不准的问题。
    """

    def __init__(self, dock, title, store):
        super().__init__(dock)
        self.dock = dock
        self.store = store
        self.setObjectName("DockTitleBar")
        self.setFixedHeight(40)
        self.setToolTip("按住可拖动换位，双击可浮出/吸回")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 8, 0)
        lay.setSpacing(4)

        self.lbl = QLabel(title, self)
        self.lbl.setObjectName("DockTitleText")
        self.lbl.setMinimumWidth(0)
        self.lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        lay.addWidget(self.lbl, 1)

        self.btn_float = QToolButton(self)
        self.btn_float.setObjectName("DockFloatBtn")
        self.btn_close = QToolButton(self)
        self.btn_close.setObjectName("DockCloseBtn")
        for b in (self.btn_float, self.btn_close):
            b.setFixedSize(26, 26)
            b.setIconSize(QSize(18, 18))
            b.setCursor(Qt.PointingHandCursor)
            b.setAutoRaise(True)
            b.setFocusPolicy(Qt.NoFocus)
            lay.addWidget(b, 0)

        self.btn_float.clicked.connect(self._toggle_float)
        self.btn_close.clicked.connect(dock.close)
        dock.topLevelChanged.connect(lambda _f: self.sync())
        self.sync()

    def _toggle_float(self):
        d = self.dock
        d.setFloating(not d.isFloating())
        if d.isFloating():
            d.show()
            d.raise_()
            d.activateWindow()
        self.sync()

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._toggle_float()
            ev.accept()
            return
        super().mouseDoubleClickEvent(ev)

    def sync(self):
        c = self.store.colors
        if self.dock.isFloating():
            self.btn_float.setIcon(dock_btn_icon("dock", c["muted"]))
            self.btn_float.setToolTip("吸附回主界面")
        else:
            self.btn_float.setIcon(dock_btn_icon("float", c["muted"]))
            self.btn_float.setToolTip("浮出为独立窗口")
        self.btn_close.setIcon(dock_btn_icon("close", c["muted"]))
        self.btn_close.setToolTip("关闭面板（可在顶部「🧩 面板」里找回）")


# ---------------------------------------------------------------- 自绘组件
class HeatmapWidget(QWidget):
    """知识点掌握度热力图：行=模块（按作答量排序），列=最近 14 天。"""

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.setMinimumHeight(180)

    def paintEvent(self, _e):
        c = getattr(self.store, "colors", DARK)
        daily = self.store.data["stats"].get("daily", {})
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not daily:
            p.setPen(QColor(c["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "先做几轮题，掌握度热力图就会有内容")
            p.end()
            return
        days = sorted(daily.keys())[-14:]
        mastery = self.store.module_mastery()
        modules = sorted(mastery.keys(), key=lambda m: -mastery[m].get("ans", 0))[:8]
        if not modules:
            p.setPen(QColor(c["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "暂无按模块的答题记录")
            p.end()
            return
        left, top = 96, 26
        cw = max(30, min(64, (self.width() - left - 10) // max(1, len(days))))
        ch = max(22, min(34, (self.height() - top - 26) // max(1, len(modules))))
        f = QFont(p.font())
        f.setPointSizeF(max(7.5, f.pointSizeF() - 1.5))
        p.setFont(f)
        for i, d in enumerate(days):
            p.setPen(QColor(c["faint"]))
            p.drawText(left + i * cw, top - 14, cw, 14, Qt.AlignCenter, d[-5:])
        for ri, m in enumerate(modules):
            y = top + ri * ch
            p.setPen(QColor(c["text"]))
            p.drawText(0, y, left - 8, ch, Qt.AlignRight | Qt.AlignVCenter,
                       self.store.module_name(m))
            for ci, d in enumerate(days):
                rec = daily.get(d, {}).get(m, {})
                ans, cor = rec.get("ans", 0), rec.get("cor", 0)
                rect = (left + ci * cw + 1, y + 1, cw - 3, ch - 3)
                if ans == 0:
                    p.fillRect(*rect, QColor(c["track"]))
                else:
                    rate = cor / ans
                    g = int(120 + 100 * rate)
                    r = int(220 - 160 * rate)
                    p.fillRect(*rect, QColor(r, g, 138))
                    p.setPen(QColor("#FFFFFF") if rate > 0.5 else QColor(c["text"]))
                    p.drawText(left + ci * cw + 1, y + 1, cw - 3, ch - 3,
                               Qt.AlignCenter, f"{rate * 100:.0f}")
        p.end()


class MonthCalendar(QWidget):
    """月历热力格：颜色=学习分钟数，✓=任务全清；点击发 dayClicked(date)。"""

    dayClicked = Signal(object)

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        today = date.today()
        self.year, self.month = today.year, today.month
        self.selected = today
        self.setMinimumHeight(300)
        self._cells = []

    def shift(self, delta):
        m = self.month + delta
        y = self.year
        if m < 1:
            m, y = 12, y - 1
        elif m > 12:
            m, y = 1, y + 1
        self.year, self.month = y, m
        self.update()

    def go_today(self):
        t = date.today()
        self.year, self.month = t.year, t.month
        self.selected = t
        self.update()

    def paintEvent(self, _e):
        c = getattr(self.store, "colors", DARK)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        heads = ["一", "二", "三", "四", "五", "六", "日"]
        cw = self.width() / 7.0
        top = 24
        ch = (self.height() - top) / 7.0
        f = QFont(p.font())
        f.setPointSizeF(max(8.0, f.pointSizeF() - 1.0))
        p.setFont(f)
        for i, h in enumerate(heads):
            p.setPen(QColor(c["faint"]))
            p.drawText(int(i * cw), 0, int(cw), top - 4, Qt.AlignCenter, h)
        self._cells = []
        weeks = cal_mod.Calendar(firstweekday=0).monthdayscalendar(self.year, self.month)
        today = date.today()
        for r, week in enumerate(weeks):
            for col, day in enumerate(week):
                if day == 0:
                    continue
                d = date(self.year, self.month, day)
                x, y = int(col * cw) + 2, int(top + r * ch) + 2
                w, h = int(cw) - 5, int(ch) - 5
                mins = self.store.day_minutes(d)
                complete = self.store.is_complete(d)
                if mins >= 90:
                    bg = QColor(c["accent"])
                elif mins >= 45:
                    bg = QColor(c["accentH"])
                elif mins > 0:
                    bg = QColor(c["chipbg"])
                else:
                    bg = QColor(c["card"])
                p.fillRect(x, y, w, h, bg)
                pen = QColor("#FFFFFF") if mins >= 45 else QColor(c["text"])
                p.setPen(pen)
                txt = str(day) + (f"  {mins}′" if mins else "") + ("  ✓" if complete else "")
                p.drawText(x, y, w, h, Qt.AlignCenter, txt)
                if d == today or d == self.selected:
                    p.setPen(QPen(QColor(c["accent"]), 2))
                    p.drawRect(x, y, w, h)
                self._cells.append((x, y, w, h, d))
        p.end()

    def mousePressEvent(self, e):
        pos = e.position()
        for x, y, w, h, d in self._cells:
            if x <= pos.x() <= x + w and y <= pos.y() <= y + h:
                self.selected = d
                self.update()
                self.dayClicked.emit(d)
                break


# ---------------------------------------------------------------- 主窗口
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("考公学习助手 · Qt")
        self.resize(1480, 940)
        self.store = Store()
        self.store.colors = THEMES[self.store.data.get("settings", {}).get("qt_theme", "dark")]
        if self.store.colors["name"] not in THEMES:
            self.store.colors = DARK
        self.study_item = None
        self.today_item = None
        self.segs = []
        self.seg_starts = []
        self.seg_idx = -1
        self._note_dirty = False
        self._last_resume_save = 0
        self._task_checks = []
        self._import_checks = []
        self._default_state = None
        self.note_lib = None
        self.note_items = []
        self._note_view = []
        self.trans_proc = None
        self._level_lesson_checks = []

        self.setDockNestingEnabled(True)
        self.setAnimated(True)

        self._build_toolbar()
        self._build_action_bar()
        self._build_docks()
        self._default_layout()
        self._build_panel_bar()
        self._default_state = self.saveState()
        self._restore_state()
        self.apply_theme(self.store.colors["name"], save=False)
        self.refresh_all()

        self.autosave = QTimer(self)
        self.autosave.setInterval(15000)
        self.autosave.timeout.connect(self._autosave_note)
        self.autosave.start()
        QTimer.singleShot(1800, self._maybe_wrong_push)
        QTimer.singleShot(2600, self._check_overdue)

    def _check_overdue(self):
        """启动后检查：有逾期未完成的导入任务时，主动提示顺延重排。"""
        st = self.store.data.setdefault("settings", {})
        today = date.today()
        if st.get("overdue_mute") == today.isoformat():
            return
        overdue = [m for m in self.store.data.get("imports", [])
                   if m.get("status") != "done"
                   and m.get("plan_date") and m["plan_date"] < today.isoformat()]
        if not overdue:
            return
        first = min(m["plan_date"] for m in overdue)
        days = (today - date.fromisoformat(first)).days + 1
        box = QMessageBox(self)
        box.setWindowTitle("计划落后提醒")
        box.setIcon(QMessageBox.Information)
        box.setText(f"有 {len(overdue)} 项任务逾期未做，最早可追溯到 {days} 天前。\n"
                    "要把所有未完成的任务从今天起按每日时长重新排开吗？")
        btn_re = box.addButton("顺延重排（推荐）", QMessageBox.AcceptRole)
        box.addButton("保持原计划，今天补做", QMessageBox.RejectRole)
        btn_mute = box.addButton("今天不再提示", QMessageBox.DestructiveRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_re:
            self.store.replan_imports(save=True)
            self.refresh_imports()
            self._toast("已把未完成任务从今天起顺延重排", 4000)
        elif clicked is btn_mute:
            st["overdue_mute"] = today.isoformat()
            self.store.save()

    # ---------- 工具栏 ----------
    def _build_toolbar(self):
        tb = QToolBar("主工具栏", self)
        tb.setObjectName("mainToolBar")
        tb.setMovable(False)
        tb.setFloatable(False)
        self.addToolBar(Qt.TopToolBarArea, tb)

        t = QLabel("考公学习助手")
        t.setProperty("class", "h2")
        tb.addWidget(t)
        chip = QLabel("Qt 原型")
        chip.setProperty("class", "chip")
        tb.addWidget(chip)
        tb.addSeparator()

        self.lbl_today = QLabel("今日 0/0")
        tb.addWidget(self.lbl_today)
        self.pb_today = QProgressBar()
        self.pb_today.setFixedWidth(110)
        tb.addWidget(self.pb_today)
        self.lbl_streak = QLabel("")
        self.lbl_streak.setProperty("class", "muted")
        tb.addWidget(self.lbl_streak)
        self.lbl_days = QLabel("")
        self.lbl_days.setProperty("class", "muted")
        tb.addWidget(self.lbl_days)
        tb.addSeparator()

        self.lbl_lv = QLabel("Lv.1")
        self.lbl_lv.setProperty("class", "chip")
        tb.addWidget(self.lbl_lv)
        self.pb_xp = QProgressBar()
        self.pb_xp.setFixedWidth(130)
        tb.addWidget(self.pb_xp)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)

        self.btn_theme = QToolButton()
        self.btn_theme.setText("☀️ 浅色")
        self.btn_theme.clicked.connect(self.toggle_theme)
        tb.addWidget(self.btn_theme)

        self.btn_panels = QToolButton()
        self.btn_panels.setText("🧩 面板")
        self.btn_panels.setPopupMode(QToolButton.InstantPopup)
        tb.addWidget(self.btn_panels)

    # ---------- 快捷操作栏（图标 + 文字，点一下就执行） ----------
    def _build_action_bar(self):
        bar = QToolBar("快捷操作", self)
        bar.setObjectName("actionToolBar")
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setAllowedAreas(Qt.TopToolBarArea)
        bar.setMinimumHeight(40)
        self.addToolBarBreak(Qt.TopToolBarArea)
        self.addToolBar(Qt.TopToolBarArea, bar)
        for emoji, label, tip, slot in (
                ("🗺️", "新手地图", "先看这个：学习顺序优先级和每天怎么学", lambda: self._raise_dock(self.dock_guide)),
                ("▶", "播放 / 暂停", "播放或暂停当前视频", lambda: self.video.toggle()),
                ("⛶", "全屏", "全屏播放，按 Esc 或双击画面退出", lambda: self.video.toggle_fullscreen()),
                ("💬", "字幕", "打开 / 关闭视频里的字幕", self._toggle_subtitle_top),
                ("✍️", "记一句", "把当前这句字幕记进笔记", self.note_current_seg),
                ("🎙", "转写本讲", "语音识别生成这一讲的字幕", self.transcribe_current),
                ("🧪", "模拟考", "全真模拟考 / 混版组卷 / 打印", lambda: self._raise_dock(self.dock_exam)),
                ("🎯", "今日学习", "打开今天安排的这一讲", self.start_today),
                ("🧠", "复习", "开始艾宾浩斯复习", self.start_review)):
            b = QToolButton()
            b.setText(f"{emoji} {label}")
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, s=slot: s())
            bar.addWidget(b)
        sp = QWidget()
        sp.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        bar.addWidget(sp)

    def _build_panels_menu(self):
        m = QMenu(self)
        for d in self._docks:
            act = m.addAction(getattr(d, "full_title", d.windowTitle()))
            act.setCheckable(True)
            act.setChecked(not d.isHidden())
            act.triggered.connect(lambda checked=False, dd=d: self._toggle_dock(dd, checked))
            d.visibilityChanged.connect(act.setChecked)
        m.addSeparator()
        for name, label in (("study", "📖 学习模式"), ("quiz", "📝 刷题模式"),
                            ("review", "🔁 复盘模式"), ("all", "🧩 全部面板")):
            act = QAction(label, self)
            act.triggered.connect(lambda _=False, n=name: self.apply_workspace(n))
            m.addAction(act)
        m.addSeparator()
        act = QAction("↩︎ 重置为默认布局", self)
        act.triggered.connect(self.reset_layout)
        m.addAction(act)
        self.btn_panels.setMenu(m)

    # ---------- 面板切换条（PS 左侧工具条式，带文字） ----------
    def _build_panel_bar(self):
        bar = QToolBar("面板切换", self)
        bar.setObjectName("PanelBar")
        bar.setOrientation(Qt.Vertical)
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setFixedWidth(104)
        self.addToolBar(Qt.LeftToolBarArea, bar)
        self._panel_btns = []
        sep_after = {3, 7, 13}   # 左列 / 中列 / 右列 之后各断一次
        for i, d in enumerate(self._docks):
            title = getattr(d, "full_title", d.windowTitle())
            parts = title.split(" ", 1)
            emoji = parts[0]
            name = parts[1] if len(parts) > 1 else title
            b = QPushButton(name)
            b.setIcon(emoji_icon(emoji))
            b.setIconSize(QSize(18, 18))
            b.setProperty("class", "panel")
            b.setCheckable(True)
            b.setChecked(not d.isHidden())
            b.setFixedHeight(32)
            b.setToolTip(f"{name}（点击显示 / 收起）")
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda checked=False, dd=d: self._toggle_dock(dd, checked))
            d.visibilityChanged.connect(lambda vis, bb=b: bb.setChecked(vis))
            bar.addWidget(b)
            self._panel_btns.append(b)
            if i in sep_after:
                bar.addSeparator()
        bar.addSeparator()
        b = QPushButton("⟲ 重置布局")
        b.setProperty("class", "panel")
        b.setFixedHeight(32)
        b.setToolTip("恢复默认的面板排布")
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(self.reset_layout)
        bar.addWidget(b)

    def _toggle_dock(self, d, show=True):
        if show:
            d.show()
            d.raise_()
            return
        w = d.widget()
        # 面板在标签组里但被别的页盖住：先切到这里，而不是直接收起
        if d.isVisible() and w is not None and not w.isVisible():
            d.raise_()
            try:
                self._panel_btns[self._docks.index(d)].setChecked(True)
            except Exception:
                pass
            return
        d.hide()

    def _raise_dock(self, d):
        d.show()
        d.raise_()

    def apply_workspace(self, name):
        groups = {
            "study": [self.dock_card, self.dock_tasks, self.dock_imports, self.dock_review,
                      self.dock_video, self.dock_trans, self.dock_notes, self.dock_points],
            "quiz": [self.dock_quiz, self.dock_real, self.dock_exam, self.dock_levels,
                     self.dock_courses, self.dock_noteslib, self.dock_card, self.dock_tasks,
                     self.dock_prog],
            "review": [self.dock_notes, self.dock_points, self.dock_trans,
                       self.dock_noteslib, self.dock_cal, self.dock_prog,
                       self.dock_route, self.dock_card],
        }
        labels = {"study": "学习模式", "quiz": "刷题模式",
                  "review": "复盘模式", "all": "全部面板"}
        keep = groups.get(name) or list(self._docks)
        for d in self._docks:
            d.setVisible(d in keep)
        self._toast(f"已切换到{labels.get(name, name)}", 1800)

    def _toggle_subtitle_top(self):
        on = not self.video._sub_on
        self.video.set_subtitle(on)
        self._toast("视频字幕已" + ("打开" if on else "关闭"), 1500)

    # ---------- 面板标题栏 ----------
    def _polish_dock_title(self, d):
        tb = getattr(d, "titlebar", None)
        if tb is not None:
            tb.sync()

    def _refresh_dock_titles(self):
        for d in getattr(self, "_docks", []):
            self._polish_dock_title(d)

    # ---------- 面板 ----------
    # 内容较高/较宽的面板套一层滚动区：面板缩小时内部滚动，而不是把窗口撑大
    SCROLL_DOCKS = {"dockTasks", "dockImports", "dockReview", "dockPoints", "dockQuiz",
                    "dockReal", "dockExam", "dockLevels", "dockCourses", "dockNotesLib",
                    "dockCal", "dockProg", "dockRoute", "dockSettings", "dockGuide"}

    def _mkdock(self, obj, title):
        d = QDockWidget(title, self)
        d.setObjectName(obj)
        d.full_title = title
        body = QWidget()
        body.setObjectName("DockBody")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(10)
        if obj in self.SCROLL_DOCKS:
            sa = QScrollArea()
            sa.setObjectName("DockScroll")
            sa.setWidgetResizable(True)
            sa.setFrameShape(QFrame.NoFrame)
            sa.setWidget(body)
            d.setWidget(sa)
        else:
            d.setWidget(body)
        tb = DockTitleBar(d, title, self.store)
        d.setTitleBarWidget(tb)
        d.titlebar = tb
        return d, lay

    def _build_docks(self):
        self._docks = []

        # 1 今日讲卡
        self.dock_card, lay = self._mkdock("dockCard", "🎯 今日学习")
        self.lbl_quote = QLabel("")
        self.lbl_quote.setProperty("class", "quote")
        self.lbl_quote.setWordWrap(True)
        lay.addWidget(self.lbl_quote)
        self.lbl_card_chip = QLabel("")
        self.lbl_card_chip.setProperty("class", "chip")
        lay.addWidget(self.lbl_card_chip, 0, Qt.AlignLeft)
        self.lbl_card_title = QLabel("加载中…")
        self.lbl_card_title.setProperty("class", "h1")
        self.lbl_card_title.setWordWrap(True)
        lay.addWidget(self.lbl_card_title)
        self.lbl_card_meta = QLabel("")
        self.lbl_card_meta.setProperty("class", "muted")
        self.lbl_card_meta.setWordWrap(True)
        lay.addWidget(self.lbl_card_meta)
        card = QFrame()
        card.setObjectName("Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 10, 12, 10)
        self.lbl_card_points = QLabel("")
        self.lbl_card_points.setWordWrap(True)
        self.lbl_card_points.setProperty("class", "muted")
        cl.addWidget(self.lbl_card_points)
        lay.addWidget(card)
        self.lbl_card_quiz = QLabel("")
        self.lbl_card_quiz.setProperty("class", "faint")
        lay.addWidget(self.lbl_card_quiz)
        self.btn_start = QPushButton("▶ 开始今天的学习")
        self.btn_start.setProperty("class", "primary")
        self.btn_start.clicked.connect(self.start_today)
        lay.addWidget(self.btn_start)
        row = QHBoxLayout()
        self.btn_resume = QPushButton("⏩ 继续上次学习")
        self.btn_resume.setProperty("class", "ghost")
        self.btn_resume.clicked.connect(self.resume_study)
        self.btn_finish = QPushButton("✅ 完成本讲 +30XP")
        self.btn_finish.setProperty("class", "ghost")
        self.btn_finish.clicked.connect(self.finish_lecture)
        row.addWidget(self.btn_resume)
        row.addWidget(self.btn_finish)
        lay.addLayout(row)
        lay.addStretch(1)

        # 2 今日任务
        self.dock_tasks, lay = self._mkdock("dockTasks", "✅ 今日任务")
        scr = QScrollArea()
        scr.setWidgetResizable(True)
        self.tasks_box = QWidget()
        self.tasks_box.setObjectName("DockBody")
        self.tasks_lay = QVBoxLayout(self.tasks_box)
        self.tasks_lay.setContentsMargins(2, 2, 2, 2)
        self.tasks_lay.setSpacing(4)
        scr.setWidget(self.tasks_box)
        lay.addWidget(scr, 1)
        self.lbl_tasks_state = QLabel("")
        self.lbl_tasks_state.setProperty("class", "faint")
        lay.addWidget(self.lbl_tasks_state)
        self.btn_chest = QPushButton("🎁 开今日宝箱")
        self.btn_chest.setProperty("class", "ghost")
        self.btn_chest.clicked.connect(self.open_chest)
        lay.addWidget(self.btn_chest)

        # 3 导入资料
        self.dock_imports, lay = self._mkdock("dockImports", "📥 导入资料")
        self.lbl_import_sum = QLabel("")
        self.lbl_import_sum.setProperty("class", "muted")
        self.lbl_import_sum.setWordWrap(True)
        lay.addWidget(self.lbl_import_sum)
        iscr = QScrollArea()
        iscr.setWidgetResizable(True)
        self.imports_box = QWidget()
        self.imports_box.setObjectName("DockBody")
        self.imports_lay = QVBoxLayout(self.imports_box)
        self.imports_lay.setContentsMargins(2, 2, 2, 2)
        self.imports_lay.setSpacing(4)
        iscr.setWidget(self.imports_box)
        lay.addWidget(iscr, 1)

        # 4 今日复习
        self.dock_review, lay = self._mkdock("dockReview", "🧠 今日复习")
        self.lbl_review_sum = QLabel("")
        self.lbl_review_sum.setProperty("class", "muted")
        self.lbl_review_sum.setWordWrap(True)
        lay.addWidget(self.lbl_review_sum)
        self.list_review = QListWidget()
        lay.addWidget(self.list_review, 1)
        self.btn_review = QPushButton("▶ 开始复习")
        self.btn_review.setProperty("class", "primary")
        self.btn_review.clicked.connect(self.start_review)
        lay.addWidget(self.btn_review)

        # 5 视频
        self.dock_video, lay = self._mkdock("dockVideo", "🎬 学习台")
        lay.setContentsMargins(8, 8, 8, 8)
        self.video = VideoPane()
        self.video.timeTick.connect(self.on_time)
        self.video.timeline.seeked.connect(self.seek_ratio)
        self.video.timeline.previewed.connect(self.preview_ratio)
        lay.addWidget(self.video, 1)

        # 6 同步文稿
        self.dock_trans, lay = self._mkdock("dockTrans", "📜 同步文稿")
        self.lbl_now = QLabel("播放时这里显示当前这句，方便边看边记")
        self.lbl_now.setObjectName("NowBar")
        self.lbl_now.setWordWrap(True)
        lay.addWidget(self.lbl_now)
        self.list_trans = QListWidget()
        self.list_trans.itemClicked.connect(self._trans_click)
        lay.addWidget(self.list_trans, 1)

        # 7 笔记
        self.dock_notes, lay = self._mkdock("dockNotes", "✍️ 我的笔记")
        row = QHBoxLayout()
        b = QPushButton("➕ 记下当前句")
        b.setProperty("class", "ghost")
        b.clicked.connect(self.note_current_seg)
        row.addWidget(b)
        b2 = QPushButton("💾 保存")
        b2.setProperty("class", "ghost")
        b2.clicked.connect(lambda: self.save_note(silent=False))
        row.addWidget(b2)
        row.addStretch(1)
        self.lbl_note_state = QLabel("")
        self.lbl_note_state.setProperty("class", "faint")
        row.addWidget(self.lbl_note_state)
        lay.addLayout(row)
        self.edit_note = QPlainTextEdit()
        self.edit_note.setPlaceholderText("边看边记，15 秒自动保存一次…")
        self.edit_note.textChanged.connect(self._note_changed)
        lay.addWidget(self.edit_note, 1)

        # 8 要点
        self.dock_points, lay = self._mkdock("dockPoints", "💡 本讲要点")
        prow = QHBoxLayout()
        self.btn_self_quiz = QPushButton("📝 本讲自测")
        self.btn_self_quiz.setProperty("class", "ghost")
        self.btn_self_quiz.clicked.connect(lambda: self.self_quiz())
        self.btn_transcribe = QPushButton("🎙 转写本讲")
        self.btn_transcribe.setProperty("class", "ghost")
        self.btn_transcribe.clicked.connect(self.transcribe_current)
        prow.addWidget(self.btn_self_quiz)
        prow.addWidget(self.btn_transcribe)
        prow.addStretch(1)
        self.lbl_trans = QLabel("")
        self.lbl_trans.setProperty("class", "faint")
        prow.addWidget(self.lbl_trans)
        lay.addLayout(prow)
        self.tb_points = QTextBrowser()
        self.tb_points.setOpenLinks(False)
        self.tb_points.anchorClicked.connect(self._points_link)
        lay.addWidget(self.tb_points, 1)

        # 9 刷题中心
        self.dock_quiz, lay = self._mkdock("dockQuiz", "📝 刷题中心")
        self.lbl_qstat = QLabel("")
        self.lbl_qstat.setProperty("class", "muted")
        self.lbl_qstat.setWordWrap(True)
        lay.addWidget(self.lbl_qstat)
        self.quiz_mod_row = QGridLayout()
        self.quiz_mod_row.setSpacing(6)
        lay.addLayout(self.quiz_mod_row)
        lay.addWidget(self._mklabel("错题本", "h2"))
        wrow = QGridLayout()
        wrow.setSpacing(6)
        for short, tip, slot, cls in (
                ("重做", "把错题本里的题再做一遍", self.review_wrong, "primary"),
                ("艾宾浩斯", "按记忆曲线复习到期的题", self.start_review, "chipbtn"),
                ("热力图", "看各模块最近两周的掌握度", self.toggle_heatmap, "chipbtn"),
                ("真题精析", "跳到真题笔记库看这道题的解析", self.wrong_link_notes, "chipbtn"),
                ("清空", "清空错题本", self.clear_wrong, "mini")):
            b = QPushButton(short)
            b.setProperty("class", cls)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            self._add_wrap(wrow, b, 3)
        lay.addLayout(wrow)
        self.list_wrong = QListWidget()
        self.list_wrong.itemDoubleClicked.connect(lambda _i: self.wrong_link_notes())
        lay.addWidget(self.list_wrong, 1)
        hint = QLabel("双击错题可联动真题笔记库精析")
        hint.setProperty("class", "faint")
        lay.addWidget(hint)
        self.heatmap = HeatmapWidget(self.store)
        self.heatmap.setVisible(False)
        self.heatmap.setFixedHeight(240)
        lay.addWidget(self.heatmap)

        # 10 历年真题
        self.dock_real, lay = self._mkdock("dockReal", "📜 历年真题")
        self.lbl_real_src = QLabel("")
        self.lbl_real_src.setProperty("class", "muted")
        self.lbl_real_src.setWordWrap(True)
        lay.addWidget(self.lbl_real_src)
        rrow = QHBoxLayout()
        rrow.addWidget(self._mklabel("年份", "muted"))
        self.cb_year = QComboBox()
        self.cb_year.addItems(["全部"] + [str(y) for y in range(2026, 2020, -1)])
        self.cb_year.currentTextChanged.connect(lambda _t: self.refresh_real())
        rrow.addWidget(self.cb_year)
        rrow.addWidget(self._mklabel("题量", "muted"))
        self.cb_count = QComboBox()
        self.cb_count.addItems(["10 题", "20 题", "30 题"])
        rrow.addWidget(self.cb_count)
        rrow.addStretch(1)
        lay.addLayout(rrow)
        self.real_mod_row = QGridLayout()
        self.real_mod_row.setSpacing(6)
        lay.addLayout(self.real_mod_row)
        self.table_real = QTableWidget(0, 8)
        self.table_real.setHorizontalHeaderLabels(
            ["年份", "政治理论", "常识判断", "言语理解", "数量关系", "判断推理", "资料分析", "小计"])
        self.table_real.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_real.verticalHeader().setVisible(False)
        self.table_real.setEditTriggers(QAbstractItemView.NoEditTriggers)
        lay.addWidget(self.table_real, 1)
        note = QLabel("提示：资料分析题原始材料多含图表，纯文本无法呈现，只保留文字材料题。")
        note.setProperty("class", "faint")
        note.setWordWrap(True)
        lay.addWidget(note)

        # 10.5 模拟考（全真周本 + 混版组卷 + 打印）
        self.dock_exam, lay = self._mkdock("dockExam", "🧪 模拟考")
        ex_tabs = QTabWidget()
        lay.addWidget(ex_tabs, 1)

        # --- Tab 1 全真模拟考 ---
        t1 = QWidget()
        f1 = QVBoxLayout(t1)
        f1.setContentsMargins(6, 8, 6, 6)
        f1.setSpacing(8)
        f1.addWidget(self._mklabel("整套真题 · 限时作答（周本）", "h2"))
        row = QHBoxLayout()
        row.addWidget(self._mklabel("年份", "muted"))
        self.cb_exam_year = QComboBox()
        row.addWidget(self.cb_exam_year)
        row.addWidget(self._mklabel("时长", "muted"))
        self.sp_exam_min = QSpinBox()
        self.sp_exam_min.setRange(30, 300)
        self.sp_exam_min.setValue(120)
        self.sp_exam_min.setSuffix(" 分钟")
        row.addWidget(self.sp_exam_min)
        row.addStretch(1)
        f1.addLayout(row)
        row = QHBoxLayout()
        for text, slot, cls in (("📝 开始全真模考", self._start_full_exam, "primary"),
                                ("🖨️ 导出打印卷", self._print_full_exam, "")):
            b = QPushButton(text)
            if cls:
                b.setProperty("class", cls)
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addStretch(1)
        f1.addLayout(row)
        tip = QLabel("全真模式：该年整套题按模块排好，倒计时自动收卷，交卷后按模块给正确率和耗时。\n"
                     "「导出打印卷」生成 HTML（试卷＋答题卡＋答案解析），用浏览器打开后 Ctrl+P 打印，可线下纸笔模拟。")
        tip.setProperty("class", "faint")
        tip.setWordWrap(True)
        f1.addWidget(tip)
        f1.addStretch(1)
        ex_tabs.addTab(t1, "全真模拟考")

        # --- Tab 2 混版组卷 ---
        t2 = QWidget()
        f2 = QVBoxLayout(t2)
        f2.setContentsMargins(6, 8, 6, 6)
        f2.setSpacing(8)
        f2.addWidget(self._mklabel("同题型跨年份混抽", "h2"))
        row = QHBoxLayout()
        row.addWidget(self._mklabel("题型模块", "muted"))
        self.cb_mix_mod = QComboBox()
        row.addWidget(self.cb_mix_mod)
        row.addWidget(self._mklabel("每年抽", "muted"))
        self.sp_mix_per = QSpinBox()
        self.sp_mix_per.setRange(0, 20)
        self.sp_mix_per.setValue(2)
        self.sp_mix_per.setSuffix(" 题")
        row.addWidget(self.sp_mix_per)
        b = QPushButton("应用到所有年份")
        b.setProperty("class", "mini")
        b.clicked.connect(self._mix_apply_per)
        row.addWidget(b)
        row.addStretch(1)
        f2.addLayout(row)
        self.mix_year_spins = {}
        grid = QGridLayout()
        grid.setSpacing(6)
        self._mix_grid = grid
        f2.addLayout(grid)
        self.lbl_mix_preview = QLabel("")
        self.lbl_mix_preview.setProperty("class", "muted")
        self.lbl_mix_preview.setWordWrap(True)
        f2.addWidget(self.lbl_mix_preview)
        row = QHBoxLayout()
        for text, slot, cls in (("📝 生成并在网页作答", self._start_mixed_exam, "primary"),
                                ("🖨️ 生成并导出打印", self._print_mixed_exam, "")):
            b = QPushButton(text)
            if cls:
                b.setProperty("class", cls)
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addStretch(1)
        f2.addLayout(row)
        tip = QLabel("混版卷：同一个题型从不同年份里抽题（比如 12 年 2 题、13 年 3 题…），"
                     "打破整卷顺序，专治「背题号」。生成后同样可在线限时或打印。")
        tip.setProperty("class", "faint")
        tip.setWordWrap(True)
        f2.addWidget(tip)
        f2.addStretch(1)
        ex_tabs.addTab(t2, "混版组卷")

        lay.addWidget(self._mklabel("模考记录", "h2"))
        self.list_exams = QListWidget()
        self.list_exams.setMaximumHeight(120)
        lay.addWidget(self.list_exams)

        # 11 闯关地图
        self.dock_levels, lay = self._mkdock("dockLevels", "🗺️ 闯关地图")
        lsplit = QSplitter(Qt.Vertical)
        self.list_levels = QListWidget()
        self.list_levels.setMaximumHeight(170)
        self.list_levels.currentRowChanged.connect(self._on_level_select)
        lsplit.addWidget(self.list_levels)
        lscr = QScrollArea()
        lscr.setWidgetResizable(True)
        self.level_panel = QWidget()
        self.level_panel.setObjectName("DockBody")
        self.level_lay = QVBoxLayout(self.level_panel)
        self.level_lay.setContentsMargins(6, 6, 6, 6)
        self.level_lay.setSpacing(8)
        lscr.setWidget(self.level_panel)
        lsplit.addWidget(lscr)
        lsplit.setStretchFactor(1, 1)
        lay.addWidget(lsplit, 1)

        # 12 课程库
        self.dock_courses, lay = self._mkdock("dockCourses", "🎓 课程库")
        self.lbl_course_dir = QLabel("")
        self.lbl_course_dir.setProperty("class", "muted")
        self.lbl_course_dir.setWordWrap(True)
        lay.addWidget(self.lbl_course_dir)
        crow = QHBoxLayout()
        for text, slot in (("打开课程文件夹", self.open_course_dir),
                           ("刷新状态", self.refresh_courses),
                           ("讲义文件夹", self.open_subject_docs)):
            b = QPushButton(text)
            b.setProperty("class", "ghost")
            b.clicked.connect(slot)
            crow.addWidget(b)
        crow.addStretch(1)
        lay.addLayout(crow)
        csplit = QSplitter(Qt.Horizontal)
        self.list_subject = QListWidget()
        self.list_subject.setMaximumWidth(190)
        self.list_subject.currentRowChanged.connect(lambda _r: self.fill_course_items())
        csplit.addWidget(self.list_subject)
        self.table_course = QTableWidget(0, 4)
        self.table_course.setHorizontalHeaderLabels(["讲次", "主题", "时长", "状态"])
        self.table_course.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_course.verticalHeader().setVisible(False)
        self.table_course.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table_course.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_course.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table_course.itemSelectionChanged.connect(self._refresh_course_detail)
        self.table_course.itemDoubleClicked.connect(lambda _i: self.open_selected_study())
        csplit.addWidget(self.table_course)
        dwrap = QWidget()
        dwrap.setObjectName("DockBody")
        dlay = QVBoxLayout(dwrap)
        dlay.setContentsMargins(8, 4, 8, 8)
        self.lbl_detail_title = QLabel("本讲详情")
        self.lbl_detail_title.setProperty("class", "h2")
        self.lbl_detail_title.setWordWrap(True)
        dlay.addWidget(self.lbl_detail_title)
        self.lbl_detail_meta = QLabel("")
        self.lbl_detail_meta.setProperty("class", "muted")
        self.lbl_detail_meta.setWordWrap(True)
        dlay.addWidget(self.lbl_detail_meta)
        self.tb_detail = QTextBrowser()
        dlay.addWidget(self.tb_detail, 1)
        dbtn = QHBoxLayout()
        b = QPushButton("进入学习台")
        b.setProperty("class", "primary")
        b.clicked.connect(self.open_selected_study)
        dbtn.addWidget(b)
        b = QPushButton("转写本讲")
        b.setProperty("class", "ghost")
        b.clicked.connect(self.transcribe_selected)
        dbtn.addWidget(b)
        b = QPushButton("标记已学")
        b.setProperty("class", "ghost")
        b.clicked.connect(self.toggle_course)
        dbtn.addWidget(b)
        b = QPushButton("打开笔记")
        b.setProperty("class", "ghost")
        b.clicked.connect(self.open_selected_note)
        dbtn.addWidget(b)
        dlay.addLayout(dbtn)
        csplit.addWidget(dwrap)
        csplit.setStretchFactor(1, 1)
        lay.addWidget(csplit, 1)

        # 13 真题笔记
        self.dock_noteslib, lay = self._mkdock("dockNotesLib", "📚 真题笔记")
        self.lbl_notes_src = QLabel("笔记索引按需加载…")
        self.lbl_notes_src.setProperty("class", "muted")
        self.lbl_notes_src.setWordWrap(True)
        lay.addWidget(self.lbl_notes_src)
        nrow = QHBoxLayout()
        self.ent_note = QLineEdit()
        self.ent_note.setPlaceholderText("关键词，回车搜索")
        self.ent_note.returnPressed.connect(self.refresh_notes)
        nrow.addWidget(self.ent_note, 1)
        self.cb_note_kind = QComboBox()
        self.cb_note_kind.addItems(["全部", "真题", "考点", "材料"])
        self.cb_note_kind.currentTextChanged.connect(lambda _t: self.refresh_notes())
        nrow.addWidget(self.cb_note_kind)
        self.cb_note_mod = QComboBox()
        self.cb_note_mod.addItem("全部")
        self.cb_note_mod.currentTextChanged.connect(lambda _t: self.refresh_notes())
        nrow.addWidget(self.cb_note_mod)
        self.cb_note_year = QComboBox()
        self.cb_note_year.addItem("全部")
        self.cb_note_year.currentTextChanged.connect(lambda _t: self.refresh_notes())
        nrow.addWidget(self.cb_note_year)
        b = QPushButton("搜索")
        b.setProperty("class", "primary")
        b.clicked.connect(self.refresh_notes)
        nrow.addWidget(b)
        b = QPushButton("随机一题")
        b.setProperty("class", "ghost")
        b.clicked.connect(self.random_note)
        nrow.addWidget(b)
        lay.addLayout(nrow)
        self.lbl_note_count = QLabel("")
        self.lbl_note_count.setProperty("class", "faint")
        lay.addWidget(self.lbl_note_count)
        nsplit = QSplitter(Qt.Horizontal)
        self.list_notes = QListWidget()
        self.list_notes.setMaximumWidth(360)
        self.list_notes.currentRowChanged.connect(self._on_note_select)
        nsplit.addWidget(self.list_notes)
        self.tb_note = QTextBrowser()
        self.tb_note.setOpenExternalLinks(False)
        nsplit.addWidget(self.tb_note)
        nsplit.setStretchFactor(1, 1)
        lay.addWidget(nsplit, 1)

        # 14 学习日历
        self.dock_cal, lay = self._mkdock("dockCal", "📅 学习日历")
        calrow = QHBoxLayout()
        b = QPushButton("◀")
        b.setProperty("class", "ghost")
        b.clicked.connect(lambda: self._cal_shift(-1))
        calrow.addWidget(b)
        self.lbl_cal = QLabel("")
        self.lbl_cal.setProperty("class", "h2")
        calrow.addWidget(self.lbl_cal)
        b = QPushButton("▶")
        b.setProperty("class", "ghost")
        b.clicked.connect(lambda: self._cal_shift(1))
        calrow.addWidget(b)
        b = QPushButton("回到本月")
        b.setProperty("class", "ghost")
        b.clicked.connect(self._cal_today)
        calrow.addWidget(b)
        self.lbl_cal_sum = QLabel("")
        self.lbl_cal_sum.setProperty("class", "muted")
        calrow.addWidget(self.lbl_cal_sum, 1)
        lay.addLayout(calrow)
        self.cal = MonthCalendar(self.store)
        self.cal.dayClicked.connect(self.show_day)
        lay.addWidget(self.cal, 1)
        self.tb_day = QTextBrowser()
        self.tb_day.setMaximumHeight(150)
        lay.addWidget(self.tb_day)

        # 15 战绩
        self.dock_prog, lay = self._mkdock("dockProg", "🏆 战绩")
        pscr = QScrollArea()
        pscr.setWidgetResizable(True)
        self.prog_box = QWidget()
        self.prog_box.setObjectName("DockBody")
        self.prog_lay = QVBoxLayout(self.prog_box)
        self.prog_lay.setContentsMargins(4, 4, 4, 8)
        self.prog_lay.setSpacing(10)
        pscr.setWidget(self.prog_box)
        lay.addWidget(pscr, 1)

        # 16 学习顺序
        self.dock_route, lay = self._mkdock("dockRoute", "🧭 学习顺序")
        self.lbl_next = QLabel("")
        self.lbl_next.setObjectName("NowBar")
        self.lbl_next.setWordWrap(True)
        lay.addWidget(self.lbl_next)
        b = QPushButton("按顺序开始 →")
        b.setProperty("class", "primary")
        b.clicked.connect(self.goto_current_level)
        lay.addWidget(b)
        self.tb_route = QTextBrowser()
        self.tb_route.setOpenLinks(False)
        self.tb_route.anchorClicked.connect(self._route_link)
        lay.addWidget(self.tb_route, 1)

        # 17 设置
        self.dock_settings, lay = self._mkdock("dockSettings", "⚙️ 设置")
        lay.addWidget(self._mklabel("主题", "h2"))
        trow = QHBoxLayout()
        self.btn_theme_dark = QPushButton("🌙 深色高级")
        self.btn_theme_dark.clicked.connect(lambda: self.apply_theme("dark"))
        self.btn_theme_light = QPushButton("☀️ 苹果浅色")
        self.btn_theme_light.clicked.connect(lambda: self.apply_theme("light"))
        trow.addWidget(self.btn_theme_dark)
        trow.addWidget(self.btn_theme_light)
        trow.addStretch(1)
        lay.addLayout(trow)
        lay.addWidget(self._mklabel("界面与字体缩放（重启后完全生效）", "h2"))
        srow = QHBoxLayout()
        self.scale_ui = QSlider(Qt.Horizontal)
        self.scale_ui.setRange(80, 180)
        self.scale_ui.setSingleStep(5)
        cur = int(round(float(self.store.data.get("settings", {}).get("ui_scale", 1.0)) * 100))
        self.scale_ui.setValue(cur)
        self.scale_ui.valueChanged.connect(self._on_scale_move)
        srow.addWidget(self.scale_ui, 1)
        self.lbl_scale_val = QLabel(f"{cur}%")
        self.lbl_scale_val.setProperty("class", "chip")
        srow.addWidget(self.lbl_scale_val)
        lay.addLayout(srow)
        prow2 = QHBoxLayout()
        for pct in (90, 100, 115, 130, 150):
            b = QPushButton(f"{pct}%")
            b.setProperty("class", "mini")
            b.clicked.connect(lambda _=False, p=pct: self._apply_ui_scale(p))
            prow2.addWidget(b)
        prow2.addStretch(1)
        lay.addLayout(prow2)
        lay.addWidget(self._mklabel("学习时间与任务分配", "h2"))
        mrow = QHBoxLayout()
        mrow.addWidget(self._mklabel("工作日每天", "muted"))
        st = self.store.data.get("settings", {}) or {}
        self.sp_min_wd = QSpinBox()
        self.sp_min_wd.setRange(30, 600)
        self.sp_min_wd.setSingleStep(10)
        self.sp_min_wd.setValue(int(st.get("minutes_weekday", 90)))
        mrow.addWidget(self.sp_min_wd)
        mrow.addWidget(self._mklabel("分钟　周末每天", "muted"))
        self.sp_min_we = QSpinBox()
        self.sp_min_we.setRange(30, 900)
        self.sp_min_we.setSingleStep(10)
        self.sp_min_we.setValue(int(st.get("minutes_weekend", 180)))
        mrow.addWidget(self.sp_min_we)
        mrow.addWidget(self._mklabel("分钟", "muted"))
        b = QPushButton("保存并重排任务")
        b.setProperty("class", "primary")
        b.clicked.connect(self._save_study_time)
        mrow.addWidget(b)
        mrow.addStretch(1)
        lay.addLayout(mrow)
        lay.addWidget(self._mklabel("数据备份", "h2"))
        self.lbl_backup = self._mklabel("", "muted")
        self.lbl_backup.setWordWrap(True)
        lay.addWidget(self.lbl_backup)
        brow = QHBoxLayout()
        for text, slot in (("立即备份", self._do_backup),
                           ("恢复备份", self._do_restore),
                           ("打开备份目录", self._open_backup_dir)):
            b = QPushButton(text)
            b.setProperty("class", "mini")
            b.clicked.connect(slot)
            brow.addWidget(b)
        brow.addStretch(1)
        lay.addLayout(brow)

        lay.addWidget(self._mklabel("课程视频目录", "h2"))
        self.lbl_course_root = self._mklabel("", "muted")
        self.lbl_course_root.setWordWrap(True)
        lay.addWidget(self.lbl_course_root)
        crow = QHBoxLayout()
        for text, slot in (("选择课程目录", self._choose_course_root),
                           ("打开课程目录", self._open_course_root)):
            b = QPushButton(text)
            b.setProperty("class", "mini")
            b.clicked.connect(slot)
            crow.addWidget(b)
        crow.addStretch(1)
        lay.addLayout(crow)

        lay.addWidget(self._mklabel("运行环境", "h2"))
        self.lbl_runtime = self._mklabel("", "muted")
        self.lbl_runtime.setWordWrap(True)
        lay.addWidget(self.lbl_runtime)
        rrow = QHBoxLayout()
        for text, slot in (("一键准备运行库", self._prep_runtime),
                           ("重新检测", self._refresh_env_labels)):
            b = QPushButton(text)
            b.setProperty("class", "mini")
            b.clicked.connect(slot)
            rrow.addWidget(b)
        rrow.addStretch(1)
        lay.addLayout(rrow)
        tip = QLabel("所有面板都是 Dock：拖标题栏可换位，双击标题栏可弹出成浮窗；"
                     "「面板」菜单可显示/隐藏或重置布局，布局自动保存。")
        tip.setProperty("class", "faint")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        lay.addStretch(1)
        self._refresh_env_labels()

        # 19 新手地图
        self.dock_guide, lay = self._mkdock("dockGuide", "🗺️ 新手地图")
        self._build_guide(lay)

        # 标签页用短名，避免窄列里被省略号截断；标题栏和面板条仍显示全名
        short_names = {
            self.dock_tasks: "任务", self.dock_imports: "导入",
            self.dock_review: "复习", self.dock_guide: "新手地图",
            self.dock_trans: "文稿", self.dock_notes: "笔记",
            self.dock_points: "要点", self.dock_quiz: "刷题",
            self.dock_real: "真题", self.dock_exam: "模考",
            self.dock_levels: "闯关", self.dock_courses: "课程",
            self.dock_noteslib: "笔记库", self.dock_cal: "日历",
            self.dock_prog: "战绩", self.dock_route: "顺序",
            self.dock_settings: "设置",
        }
        for d, s in short_names.items():
            d.setWindowTitle(s)
            d.titlebar.lbl.setText(d.full_title)

        for d in (self.dock_card, self.dock_tasks, self.dock_imports, self.dock_review,
                  self.dock_video, self.dock_trans, self.dock_notes, self.dock_points,
                  self.dock_quiz, self.dock_real, self.dock_exam, self.dock_levels, self.dock_courses,
                  self.dock_noteslib, self.dock_cal, self.dock_prog, self.dock_route,
                  self.dock_settings, self.dock_guide):
            d.setFeatures(QDockWidget.DockWidgetMovable |
                          QDockWidget.DockWidgetFloatable |
                          QDockWidget.DockWidgetClosable)
            d.setAllowedAreas(Qt.AllDockWidgetAreas)
            self._docks.append(d)
            self._polish_dock_title(d)

    def _guide_card(self, lay, step, title, body=None, rows=None, buttons=()):
        """一张卡片：圆形序号 + 标题 + 说明/键值行 + 操作按钮。"""
        card = QFrame()
        card.setObjectName("GuideCard")
        v = QVBoxLayout(card)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(8)
        badge = QLabel(step)
        badge.setObjectName("GuideBadge")
        badge.setAlignment(Qt.AlignCenter)
        badge.setFixedSize(24, 24)
        head.addWidget(badge, 0, Qt.AlignTop)
        t = QLabel(title)
        t.setProperty("class", "h2")
        t.setWordWrap(True)
        head.addWidget(t, 1)
        v.addLayout(head)

        if body:
            b = QLabel(body)
            b.setWordWrap(True)
            b.setProperty("class", "muted")
            v.addWidget(b)

        if rows:
            grid = QGridLayout()
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(6)
            for r, (k, val) in enumerate(rows):
                kl = QLabel(k)
                kl.setObjectName("GuideKey")
                kl.setWordWrap(True)
                vl = QLabel(val)
                vl.setObjectName("GuideVal")
                vl.setWordWrap(True)
                grid.addWidget(kl, r, 0)
                grid.addWidget(vl, r, 1)
            grid.setColumnStretch(1, 1)
            v.addLayout(grid)

        if buttons:
            hr = QHBoxLayout()
            hr.setSpacing(8)
            for text, cls, slot in buttons:
                pb = QPushButton(text)
                pb.setProperty("class", cls)
                pb.clicked.connect(lambda _=False, s=slot: s())
                hr.addWidget(pb)
            hr.addStretch(1)
            v.addLayout(hr)
        lay.addWidget(card)

    def _build_guide(self, lay):
        """新手小白地图：先做什么、按什么优先级学、每天/每周怎么安排。"""
        title = QLabel("新手小白地图")
        title.setProperty("class", "h2")
        lay.addWidget(title)
        lay.addWidget(self._mklabel(
            "这套软件把「看课 → 记笔记 → 刷题 → 复习 → 模考」串成闭环，"
            "每个面板只负责一环。照下面 5 张卡片走，别一上来就乱刷题。", "muted"))

        self._guide_card(
            lay, "1", "先把课跑起来（只做一次）",
            "到「⚙️ 设置」选课程目录，软件自动解析全部讲次，并优先转写第 1 讲，"
            "其余在后台排队；转好就能直接开学。",
            buttons=[("🛠 选择课程目录", "primary", self._choose_course_root),
                     ("▶ 打开今天这一讲", "ghost", self.start_today)])

        self._guide_card(
            lay, "2", "行测模块学习优先级",
            "先学提分最快、最稳的模块，数量关系放最后。",
            rows=[("① 资料分析", "提分最快：速算 · 增长率 · 比重　　目标 85%"),
                  ("② 判断推理", "题量最大：图形 / 定义 / 类比 / 逻辑　目标 75%"),
                  ("③ 言语理解", "方法 + 语感最稳：主旨 / 细节 / 逻辑填空　目标 75%"),
                  ("④ 数量关系", "只挑简单题型，绝不恋战　　挑 5~8 题"),
                  ("⑤ 常识判断", "碎片时间看，不专门刷　　每天 10 分钟")])

        self._guide_card(
            lay, "3", "每天怎么安排（以 2 小时为例）",
            rows=[("60 分钟 · 看课", "1.25 倍速，边看边用「✍️ 记一句」攒笔记"),
                  ("40 分钟 · 刷题", "刷题中心选当天模块，做完立刻看解析"),
                  ("20 分钟 · 复习", "错题本按艾宾浩斯自动排队，到期就做"),
                  ("收尾", "勾掉「今日任务」，开宝箱攒 XP，别小看它能让你坚持住")],
            buttons=[("📝 去刷题", "ghost", lambda: self._raise_dock(self.dock_quiz)),
                     ("🧠 开始复习", "ghost", self.start_review)])

        self._guide_card(
            lay, "4", "每周固定动作",
            "周六做全真模拟考，周日复盘；计划落后就顺延重排，不要硬堆任务。",
            rows=[("周六 · 模考", "限时 120 分钟整套真题；想线下做就「导出打印卷」，A4 打印带答题卡和解析"),
                  ("周日 · 复盘", "错题重做 + 看「战绩」「掌握度热力图」，找出最弱模块，下周多排 1 讲"),
                  ("落后时", "面板 → 学习模式 → 顺延重排，把任务摊到以后")],
            buttons=[("🧪 打开模拟考", "primary", lambda: self._raise_dock(self.dock_exam))])

        self._guide_card(
            lay, "5", "新手最容易踩的 5 个坑",
            rows=[("×", "一上来就刷整套真题：基础没打牢，正确率低还打击信心"),
                  ("×", "只刷题不看课：方法没学会，同一类题反复错"),
                  ("×", "错题不复习：等于白做，艾宾浩斯队列一定要清"),
                  ("×", "计划落后硬追：一天补三讲，第三天就放弃"),
                  ("×", "追求看完所有课：看完不等于会做，做题 + 复盘才是关键")])

        lay.addStretch(1)

    def _mklabel(self, text, cls=None):
        lb = QLabel(text)
        if cls:
            lb.setProperty("class", cls)
        lb.setWordWrap(True)
        return lb

    @staticmethod
    def _add_wrap(grid, w, per=4):
        """把按钮按每行 per 个塞进网格，窄面板也不会把窗口撑宽。"""
        n = grid.count()
        grid.addWidget(w, n // per, n % per)

    def _default_layout(self):
        for d in self._docks:
            self.removeDockWidget(d)

        # 顺序很关键：先把三列横着分开，再在各列内部纵向切上下两块，
        # 否则纵向切分会横跨整行，面板就被拉成一条条的了。
        self.addDockWidget(Qt.LeftDockWidgetArea, self.dock_card)
        self.splitDockWidget(self.dock_card, self.dock_video, Qt.Horizontal)
        self.splitDockWidget(self.dock_video, self.dock_quiz, Qt.Horizontal)
        self.splitDockWidget(self.dock_card, self.dock_tasks, Qt.Vertical)
        self.splitDockWidget(self.dock_video, self.dock_trans, Qt.Vertical)
        self.splitDockWidget(self.dock_quiz, self.dock_levels, Qt.Vertical)

        # ── 左列：今日学习 上 / 任务·导入·复习 下 ───────────
        self.tabifyDockWidget(self.dock_tasks, self.dock_imports)
        self.tabifyDockWidget(self.dock_tasks, self.dock_review)
        self.tabifyDockWidget(self.dock_tasks, self.dock_guide)
        self.dock_tasks.raise_()

        # ── 中列：学习台 上 / 文稿·笔记·要点 下 ────────────
        self.tabifyDockWidget(self.dock_trans, self.dock_notes)
        self.tabifyDockWidget(self.dock_trans, self.dock_points)
        self.dock_trans.raise_()

        # ── 右列：刷题·真题·模拟考 上 / 闯关·课程·笔记库 下 ──
        self.tabifyDockWidget(self.dock_quiz, self.dock_real)
        self.tabifyDockWidget(self.dock_quiz, self.dock_exam)
        self.tabifyDockWidget(self.dock_levels, self.dock_courses)
        self.tabifyDockWidget(self.dock_levels, self.dock_noteslib)
        self.dock_quiz.raise_()

        # ── 底栏：日历/战绩/顺序/设置 一组标签，横跨整窗 ────
        self.setCorner(Qt.BottomLeftCorner, Qt.BottomDockWidgetArea)
        self.setCorner(Qt.BottomRightCorner, Qt.BottomDockWidgetArea)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.dock_cal)
        self.tabifyDockWidget(self.dock_cal, self.dock_prog)
        self.tabifyDockWidget(self.dock_cal, self.dock_route)
        self.tabifyDockWidget(self.dock_cal, self.dock_settings)
        self.dock_cal.raise_()

        for d in self._docks:
            d.show()
        self.resizeDocks([self.dock_card, self.dock_video, self.dock_quiz],
                         [330, 770, 380], Qt.Horizontal)
        self.resizeDocks([self.dock_card, self.dock_tasks], [560, 300], Qt.Vertical)
        self.resizeDocks([self.dock_video, self.dock_trans], [620, 300], Qt.Vertical)
        self.resizeDocks([self.dock_quiz, self.dock_levels], [380, 380], Qt.Vertical)
        # 标签多了不要挤成省略号，改成可滚动
        for tbar in self.findChildren(QTabBar):
            tbar.setUsesScrollButtons(True)
            tbar.setElideMode(Qt.ElideNone)
        self._build_panels_menu()

    def reset_layout(self):
        if self._default_state:
            self.restoreState(self._default_state)
        self._toast("已恢复默认布局")

    # ---------- 布局/主题持久化 ----------
    def _restore_state(self):
        st = self.store.data.get("settings", {})
        if st.get("qt_layout_ver") != LAYOUT_VER:
            return  # 旧版布局没有新面板，直接用默认布局
        try:
            if st.get("qt_geo"):
                self.restoreGeometry(QByteArray.fromBase64(st["qt_geo"].encode()))
            if st.get("qt_state"):
                self.restoreState(QByteArray.fromBase64(st["qt_state"].encode()))
        except Exception:
            pass

    def _persist_state(self):
        st = self.store.data.setdefault("settings", {})
        st["qt_geo"] = bytes(self.saveGeometry().toBase64()).decode()
        st["qt_state"] = bytes(self.saveState().toBase64()).decode()
        st["qt_layout_ver"] = LAYOUT_VER

    def apply_theme(self, name, save=True):
        colors = THEMES.get(name, DARK)
        self.store.colors = colors
        QApplication.instance().setStyleSheet(QSS_TPL.substitute(colors))
        self.video.timeline.set_colors(colors)
        self._refresh_dock_titles()
        self.btn_theme.setText("☀️ 浅色" if name == "dark" else "🌙 深色")
        if save:
            self.store.data.setdefault("settings", {})["qt_theme"] = name
            self.store.save()
        if self.study_item or self.today_item:
            self.render_points(self.study_item or self.today_item)

    def toggle_theme(self):
        self.apply_theme("light" if self.store.colors["name"] == "dark" else "dark")
        self._toast("已切换到「{}」主题".format(
            "苹果浅色" if self.store.colors["name"] == "light" else "深色高级"))

    # ---------- 刷新 ----------
    def refresh_all(self):
        self.refresh_header()
        self.refresh_card()
        self.refresh_tasks()
        self.refresh_imports()
        self.refresh_review()
        self.refresh_quiz()
        self.refresh_real()
        self.refresh_exam_ui()
        self.refresh_levels()
        self.refresh_courses()
        self.refresh_calendar()
        self.refresh_progress()
        self.refresh_route()

    def refresh_header(self):
        rec = self.store.day_record()
        tasks = self.store.tasks_for_today()
        checks = (rec.get("checks") or []) + [False] * 10
        done = sum(1 for i in range(len(tasks)) if i < len(checks) and checks[i])
        done += sum(1 for _m, cb in self._import_checks if cb.isChecked())
        total = len(tasks) + len(self._import_checks)
        self.lbl_today.setText(f"今日 {done}/{total}")
        self.pb_today.setValue(int(100 * done / total) if total else 0)
        self.lbl_streak.setText(f"🔥 连续 {self.store.streak()} 天")
        self.lbl_days.setText(f"距笔试 {(self.store.exam_date - date.today()).days} 天")
        name, idx = self.store.rank()
        xp = self.store.data.get("xp", 0)
        self.lbl_lv.setText(f"Lv.{idx + 1} {name}")
        prev = RANKS[idx][0]
        nxt = RANKS[idx + 1][0] if idx + 1 < len(RANKS) else prev + 2000
        self.pb_xp.setRange(0, nxt - prev)
        self.pb_xp.setValue(max(0, xp - prev))
        self.pb_xp.setToolTip(f"{xp} XP，下一级 {nxt} XP")

    def refresh_card(self):
        n, item, les = self.store.current_lecture()
        self.today_item = item
        q = QUOTES[date.today().toordinal() % len(QUOTES)]
        rec = self.store.day_record()
        tasks = self.store.tasks_for_today()
        done = sum(1 for x in (rec.get("checks") or [])[:len(tasks)] if x)
        if tasks and done >= len(tasks):
            lead = "今日已全清 · " + q
        elif done == 0:
            lead = "今日一句：" + q
        elif len(tasks) - done == 1:
            lead = "只差最后 1 项就全清，别把它留到明天。"
        else:
            lead = f"已完成 {done}/{len(tasks)}，再推进一项，离上岸更近一点。"
        self.lbl_quote.setText("“" + lead + "”")
        if not item:
            self.lbl_card_chip.setText("待添加")
            self.lbl_card_title.setText("课程库里还没有讲次")
            self.lbl_card_meta.setText("")
            self.lbl_card_points.setText("先在课程库确认视频已索引。")
            return
        self.lbl_card_chip.setText(f"第 {n} 关 · 本周第 {self.store.week_no} 周")
        self.lbl_card_title.setText(self.store.lecture_name(item, les))
        title = item.get("title") or (les or {}).get("name", "")
        if title:
            self.lbl_card_title.setText(self.store.lecture_name(item, les) + "\n" + title)
        bits = [item.get("subject_name", ""), f"{item.get('mins', '?')} 分钟",
                "字幕 ✓" if self.store.srt_of(item) else "字幕未转写"]
        prog = self.store.data["progress"].get(item["video"], {})
        if prog.get("ms"):
            bits.append("上次看到 " + fmt_ms(prog["ms"]))
        self.lbl_card_meta.setText("　｜　".join(bits))
        m = self.store.meta.get(item.get("subject", ""), {})
        lines = []
        if m.get("key"):
            lines.append("<b>重点</b>　" + m["key"])
        if m.get("hard"):
            lines.append("<b>难点</b>　" + m["hard"])
        if m.get("trap"):
            lines.append("<b>易错</b>　" + m["trap"])
        self.lbl_card_points.setText("<br><br>".join(lines) or "本讲暂无摘要。")
        lq = self.store.data.get("lecture_quiz", {}).get(item["video"])
        self.lbl_card_quiz.setText(
            f"上次自测最好 {lq.get('best', 0)}/5　已做 {lq.get('tries', 0)} 次"
            if lq else "本讲还没自测")
        res = self.store.data.get("settings", {}).get("resume")
        self.btn_resume.setVisible(bool(res and res.get("video")))
        # 启动即展示今日讲要点与已有笔记（未进入学习台前也能看到）
        if not self.study_item:
            self.render_points(item)
            if not self._note_dirty:
                self.edit_note.blockSignals(True)
                self.edit_note.setPlainText(
                    self.store.data["notes"].get(item["video"], {}).get("text", ""))
                self.edit_note.blockSignals(False)

    def refresh_tasks(self):
        while self.tasks_lay.count():
            it = self.tasks_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._task_checks = []
        tasks = self.store.tasks_for_today()
        rec = self.store.day_record()
        saved = rec.get("checks") or []
        for i, t in enumerate(tasks):
            cb = QCheckBox(t)
            cb.setChecked(i < len(saved) and bool(saved[i]))
            cb.toggled.connect(lambda st, k=i: self.on_task_toggle(k, st))
            self.tasks_lay.addWidget(cb)
            self._task_checks.append(cb)
        self.tasks_lay.addStretch(1)
        self.lbl_tasks_state.setText("勾选即保存；全清有连击加成 XP")

    def refresh_imports(self):
        while self.imports_lay.count():
            it = self.imports_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()
            elif it.layout():
                while it.layout().count():
                    sub = it.layout().takeAt(0)
                    if sub.widget():
                        sub.widget().deleteLater()
        self._import_checks = []
        imports = self.store.data.get("imports", [])
        pend = [m for m in imports if m.get("status") != "done"]
        due = self.store.imports_due()
        mins = sum(int(m.get("minutes", 0)) for m in due)
        cap = self.store.day_capacity(date.today())
        self.lbl_import_sum.setText(
            f"共 {len(imports)} 份 · 待学 {len(pend)} 份 · 今日 {len(due)} 份约 {mins} 分钟"
            f"（今日可学 {cap} 分钟）")
        rec = self.store.day_record()
        im_checks = rec.get("import_checks", {}) or {}
        for m in due:
            row = QHBoxLayout()
            cb = QCheckBox(self.store.import_task_text(m))
            cb.setChecked(bool(im_checks.get(m.get("id"))))
            cb.toggled.connect(lambda st, mid=m.get("id"): self.on_import_toggle(mid, st))
            row.addWidget(cb, 1)
            b = QPushButton("打开")
            b.setProperty("class", "mini")
            b.clicked.connect(lambda _=False, p=m.get("path", ""): self._open_path(p))
            row.addWidget(b)
            wrap = QWidget()
            wrap.setObjectName("DockBody")
            wrap.setLayout(row)
            self.imports_lay.addWidget(wrap)
            self._import_checks.append((m, cb))
        if not due:
            lbl = QLabel("今天没有到期的导入资料")
            lbl.setProperty("class", "faint")
            self.imports_lay.addWidget(lbl)
        self.imports_lay.addStretch(1)

    def refresh_review(self):
        due = self.store.review_due()
        total = len(self.store.data.get("review", {}))
        self.lbl_review_sum.setText(
            f"今天有 {len(due)} 道题到期复习（队列共 {total} 题在排）")
        self.list_review.clear()
        for r in due[:12]:
            QListWidgetItem(f"[{r.get('module') or 'mix'}] {r.get('q', '')[:40]}",
                            self.list_review)
        self.btn_review.setEnabled(bool(due))
        self.btn_review.setText(f"▶ 开始复习（{len(due)} 题）" if due else "今日无到期复习")

    # ---------- 交互 ----------
    def on_task_toggle(self, i, state):
        rec = self.store.day_record()
        tasks = self.store.tasks_for_today()
        checks = (rec.get("checks") or []) + [False] * len(tasks)
        checks[i] = bool(state)
        rec["checks"] = checks[:len(tasks)]
        bonus = 0
        if rec["checks"] and all(rec["checks"]) and not rec.get("bonus"):
            rec["bonus"] = True
            bonus = 50 + min(self.store.streak(), 7) * 10
            self.store.add_xp(bonus)
        self.store.save()
        self.refresh_header()
        self.refresh_card()
        if bonus:
            self._toast(f"今日任务全清 +{bonus} XP　连续 {self.store.streak()} 天")

    def on_import_toggle(self, mid, state):
        for m in self.store.data.get("imports", []):
            if m.get("id") == mid:
                m["status"] = "done" if state else "pending"
                if state and not m.get("rewarded"):
                    m["rewarded"] = True
                    self.store.add_xp(20)
                    self._toast(f"资料任务完成 +20 XP　{m.get('name', '')}")
                break
        rec = self.store.day_record()
        rec.setdefault("import_checks", {})[mid] = bool(state)
        self.store.save()
        self.refresh_header()
        self.refresh_imports()

    def _open_path(self, p):
        if p and os.path.exists(p):
            os.startfile(p)
        else:
            QMessageBox.warning(self, "打不开", "文件不存在：\n" + str(p))

    def open_chest(self):
        key = date.today().isoformat()
        chests = self.store.data.setdefault("chests", {})
        if key in chests:
            QMessageBox.information(self, "今日宝箱",
                                    f"今天已经开过了：+{chests[key].get('xp', 0)} XP。")
            return
        rec = self.store.day_record()
        done = sum(1 for x in (rec.get("checks") or []) if x)
        done += sum(1 for _m, cb in self._import_checks if cb.isChecked())
        if done < 1 and rec.get("focus", 0) < 25:
            QMessageBox.information(self, "宝箱还没热",
                                    "先完成 1 个任务，或专注满 25 分钟，再来开箱。")
            return
        xp = random.choice([40, 60, 80, 100, 120])
        crit = random.random() < 0.18
        if crit:
            xp *= 2
        chests[key] = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M"), "xp": xp}
        self.store.add_xp(xp)
        self.store.save()
        self.refresh_header()
        self._toast(f"宝箱开启 +{xp} XP{'　暴击！' if crit else ''}")

    def start_review(self):
        due = self.store.review_due()
        if not due:
            return
        dlg = QuizDialog(self, self.store, due[:10], "🧠 艾宾浩斯复习")
        dlg.exec()
        self.refresh_header()
        self.refresh_review()
        self._toast(f"复习结束：{dlg.correct}/{min(len(due), 10)} 正确")

    # ---------- 学习台 ----------
    def start_today(self):
        if self.today_item:
            self.open_study(self.today_item)

    def resume_study(self):
        res = self.store.data.get("settings", {}).get("resume") or {}
        item = self.store.video_index.get(res.get("video", ""))
        if item:
            self.open_study(item, start_ms=int(res.get("ms", 0)))

    def open_study(self, item, start_ms=None):
        self.save_note(silent=True)
        self.study_item = item
        self.dock_video.setWindowTitle(
            f"🎬 {self.store.lecture_name(item)} · {item.get('title', '')}")
        prog = self.store.data["progress"].get(item["video"], {})
        start = int(prog.get("ms", 0)) if start_ms is None else start_ms
        path = self.store.video_path(item)
        ok = self.video.load(path, start, self.store.srt_of(item))
        self._load_srt(item)
        self.edit_note.blockSignals(True)
        self.edit_note.setPlainText(
            self.store.data["notes"].get(item["video"], {}).get("text", ""))
        self.edit_note.blockSignals(False)
        self._note_dirty = False
        self.render_points(item)
        self.dock_video.show()
        self.dock_video.raise_()
        if ok:
            self._toast(("已续播 " + fmt_ms(start)) if start else "从头播放")
        elif not self.video.available:
            self._toast("VLC 不可用，请安装后重启")

    def _load_srt(self, item):
        self.segs, self.seg_starts, self.seg_idx = [], [], -1
        self.list_trans.clear()
        p = self.store.srt_of(item)
        if not p:
            self.lbl_now.setText("这一讲还没有字幕，可在旧版学习台点「转写本讲」生成")
            return
        self.segs = parse_srt_file(p)
        self.seg_starts = [int(s["start"] * 1000) for s in self.segs]
        for s in self.segs:
            it = QListWidgetItem(f"[{fmt_ms(s['start'] * 1000)}]  {s['text']}")
            it.setData(Qt.UserRole, int(s["start"] * 1000))
            self.list_trans.addItem(it)
        self.lbl_now.setText(f"字幕 {len(self.segs)} 句 · 播放时自动跟随高亮")

    def on_time(self, ms, dur):
        self.video.lbl_time.setText(f"{fmt_ms(ms)}/{fmt_ms(dur)}")
        if dur > 0:
            self.video.timeline.set_ratio(ms / dur)
        if self.seg_starts:
            idx = bisect.bisect_right(self.seg_starts, ms + 400) - 1
            if idx != self.seg_idx and 0 <= idx < self.list_trans.count():
                self.seg_idx = idx
                self.list_trans.setCurrentRow(idx)
                self.list_trans.scrollToItem(
                    self.list_trans.item(idx), QListWidget.PositionAtCenter)
                self.lbl_now.setText(self.segs[idx]["text"])
        now = time.time()
        if self.study_item and now - self._last_resume_save >= 15:
            self._last_resume_save = now
            rec = self.store.data["progress"].setdefault(self.study_item["video"], {})
            rec["ms"] = int(ms)
            rec["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            self.store.data.setdefault("settings", {})["resume"] = {
                "video": self.study_item["video"], "ms": int(ms),
                "date": self.store.today.isoformat(),
                "time": datetime.now().strftime("%H:%M")}
            self.store.save()

    def seek_ratio(self, r):
        dur = self.video.duration()
        if dur > 0:
            self.video.seek_ms(int(dur * r))

    def preview_ratio(self, r):
        dur = self.video.duration()
        if dur > 0:
            self.video.lbl_time.setText(f"{fmt_ms(dur * r)}/{fmt_ms(dur)}")

    def jump_to_ms(self, ms):
        self.video.seek_ms(ms)
        if self.seg_starts:
            idx = bisect.bisect_right(self.seg_starts, ms + 400) - 1
            if 0 <= idx < self.list_trans.count():
                self.seg_idx = idx
                self.list_trans.setCurrentRow(idx)
                self.list_trans.scrollToItem(
                    self.list_trans.item(idx), QListWidget.PositionAtCenter)
                self.lbl_now.setText(self.segs[idx]["text"])

    def _trans_click(self, it):
        self.jump_to_ms(int(it.data(Qt.UserRole) or 0))

    def _points_link(self, url):
        frag = url.fragment() or url.toString().lstrip("#")
        try:
            self.jump_to_ms(int(frag))
        except Exception:
            pass

    # ---------- 笔记 / 要点 ----------
    def _note_changed(self):
        self._note_dirty = True
        self.lbl_note_state.setText("编辑中…")

    def _autosave_note(self):
        if self._note_dirty:
            self.save_note(silent=True)

    def save_note(self, silent=True):
        item = self.study_item or self.today_item
        if not item:
            return
        text = self.edit_note.toPlainText().rstrip()
        rec = self.store.data["notes"].setdefault(item["video"], {})
        if rec.get("text") != text:
            rec["text"] = text
            rec["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            self.store.save()
        self._note_dirty = False
        self.lbl_note_state.setText("已保存 " + rec.get("updated", "")[-5:])
        if not silent:
            self._toast("笔记已保存到这一讲")

    def note_current_seg(self):
        if not self.segs or not (0 <= self.seg_idx < len(self.segs)):
            self._toast("先播放一下，等字幕走到某一句再点")
            return
        seg = self.segs[self.seg_idx]
        line = f"[{fmt_ms(seg['start'] * 1000)}] {seg['text']}"
        cur = self.edit_note.toPlainText().rstrip()
        self.edit_note.setPlainText((cur + "\n" if cur else "") + line)
        self.save_note(silent=True)
        self._toast("已把当前句记到笔记")

    def render_points(self, item):
        c = self.store.colors
        if not item:
            self.tb_points.setHtml("<span style='color:%s'>先选一讲。</span>" % c["muted"])
            return
        H = []
        a = f"color:{c['accent']};text-decoration:none;border-bottom:1px dashed {c['accent']};"
        head = f"color:{c['accent']};font-weight:700;"

        def add_time(ms, label=None):
            H.append(f"<a style='{a}' href='#{ms}'>{label or fmt_ms(ms)}</a>")

        def add_items(lst):
            for x in lst:
                H.append("· ")
                ms = self.store.ts_to_ms(x.get("t"))
                if ms is None:
                    H.append(f"<span style='color:{c['muted']}'>{x.get('t', '')}</span>  ")
                else:
                    add_time(ms, str(x.get("t")))
                    H.append("  ")
                H.append(x.get("text", "") + "<br>")

        data = self.store.notes_cache.get(item["video"])
        if data:
            for key, label in (("outline", "【提纲】"), ("keypoints", "【重点】"),
                               ("difficulties", "【难点 / 易错】"), ("formulas", "【公式 / 口诀】")):
                if data.get(key):
                    H.append(f"<div style='{head}margin-top:10px'>{label}</div>")
                    add_items(data[key])
        else:
            m = self.store.meta.get(item.get("subject", ""), {})
            if m:
                H.append(f"<div style='{head}'>【本讲重点】</div>{m.get('key', '')}<br>")
                H.append(f"<div style='{head}'>【本讲难点】</div>{m.get('hard', '')}<br>")
                H.append(f"<div style='{head}'>【常见坑】</div>{m.get('trap', '')}<br>")
                H.append(f"<span style='color:{c['muted']}'>【建议用时】"
                         f"{m.get('minutes', '')} 分钟　【验收】{m.get('check', '')}</span><br>")
                H.append(f"<span style='color:{c['faint']}'>（科目级摘要；转写本讲后可生成逐句要点）</span><br>")
            else:
                H.append(f"<span style='color:{c['muted']}'>暂无要点。</span><br>")
        points = self.store.match_points(item, self.segs)
        if points:
            H.append(f"<div style='{head}margin-top:10px'>【本讲知识点 · 真题匹配】</div>")
            for p in points:
                H.append("· <b>" + p.get("name", "") + "</b>　")
                for seg in self.segs:
                    if any(t and t in seg.get("text", "") for t in p.get("tags", [])):
                        add_time(int(seg["start"] * 1000))
                        H.append("　")
                        break
                H.append(f"<span style='color:{c['muted']}'>{p.get('brief', '')}</span><br>")
                if p.get("trap"):
                    H.append(f"<span style='color:{c['faint']}'>　　易错：{p['trap']}</span><br>")
        self.tb_points.setHtml("".join(H))

    # ---------- 完成本讲 ----------
    def finish_lecture(self):
        item = self.study_item or self.today_item
        if not item:
            self._toast("先选一讲")
            return
        if self.store.course_done(item):
            self._toast("这一讲已经完成过了")
            return
        self.store.set_course_done(item, True)
        self.store.add_xp(30)
        self.store.save()
        self.refresh_all()
        self._toast(f"本讲完成 +30 XP　{self.store.lecture_name(item)}")

    # ================= 刷题中心 =================
    def _maybe_wrong_push(self):
        try:
            yesterday = (date.today() - timedelta(days=1)).isoformat()
            pending = [w for w in self.store.data.get("wrong", [])
                       if (w.get("ts", "") or "").startswith(yesterday)]
            if pending:
                self._toast(f"昨天有 {len(pending)} 道错题还没重练，点「刷题中心 · 重做错题」", 4200)
        except Exception:
            pass

    def check_badges(self):
        hit = self.store.data["badges"]
        cleared = self.store.cleared_count()
        stats = self.store.data["stats"]
        conds = {
            "clear1": cleared >= 1,
            "clear5": cleared >= 5,
            "base": all(self.store.level_state(n).get("clear") for n in range(1, 8)),
            "acc50": stats.get("correct", 0) >= 50,
            "acc150": stats.get("correct", 0) >= 150,
            "streak3": self.store.streak() >= 3,
            "streak7": self.store.streak() >= 7,
            "wrong0": len(self.store.data["wrong"]) == 0 and stats.get("answered", 0) >= 20,
            "focus": self.store.day_record().get("focus", 0) >= 100,
            "lesson20": self.store.lessons_done() >= 20,
            "real50": stats.get("real", 0) >= 50,
            "combo10": self.store.data.get("combo_best", 0) >= 10,
            "chest3": len(self.store.data.get("chests", {})) >= 3,
            "import3": len(self.store.data.get("imports", [])) >= 3,
        }
        new = []
        for key, name, desc in BADGES:
            if not hit.get(key) and conds.get(key):
                hit[key] = datetime.now().strftime("%Y-%m-%d %H:%M")
                new.append(f"【{name}】{desc}")
                self.store.data["xp"] = self.store.data.get("xp", 0) + 50
        if new:
            self.store.save()
            self.refresh_header()
            self.refresh_progress()
            QMessageBox.information(self, "获得成就", "解锁新成就，+50 XP\n\n" + "\n".join(new))
        return new

    def _build_quiz_mod_buttons(self):
        if self.quiz_mod_row.count():
            return
        for key, info in (self.store.quiz.get("modules") or {}).items():
            if key == "mix":
                continue
            b = QPushButton(info.get("name", key))
            b.setProperty("class", "chipbtn")
            b.clicked.connect(lambda _=False, k=key: self.free_quiz(k))
            self._add_wrap(self.quiz_mod_row, b, 3)
        b = QPushButton("随机 10 题")
        b.setProperty("class", "primary")
        b.clicked.connect(lambda: self.free_quiz("mix"))
        self._add_wrap(self.quiz_mod_row, b, 3)
        ocr_n = sum(len(v) for v in (self.store.ocr_questions or {}).values())
        b = QPushButton(f"OCR 题库（{ocr_n}）")
        b.setProperty("class", "chipbtn")
        b.clicked.connect(self.free_quiz_ocr)
        self._add_wrap(self.quiz_mod_row, b, 3)

    def refresh_quiz(self):
        self._build_quiz_mod_buttons()
        st = self.store.data["stats"]
        ans, cor = st.get("answered", 0), st.get("correct", 0)
        rate = (cor / ans * 100) if ans else 0
        self.lbl_qstat.setText(
            f"累计作答 {ans} 题　答对 {cor} 题　正确率 {rate:.0f}%　｜　"
            f"真题 {st.get('real', 0)} 题　｜　错题本 {len(self.store.data['wrong'])} 题　｜　"
            f"专项题库 {sum(len(v) for v in self.store.quiz.get('questions', {}).values())} 题")
        self.list_wrong.clear()
        for w in self.store.data["wrong"]:
            modname = self.store.module_name(w.get("module", ""))
            q = w["q"]
            text = f"[{modname}] {q[:70]}{'…' if len(q) > 70 else ''}　答案 {chr(65 + w['a'])}"
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, w["q"])
            self.list_wrong.addItem(it)
        if self.heatmap.isVisible():
            self.heatmap.update()

    def toggle_heatmap(self):
        self.heatmap.setVisible(not self.heatmap.isVisible())
        if self.heatmap.isVisible():
            self.heatmap.update()
        self._toast("掌握度热力图已展开" if self.heatmap.isVisible() else "掌握度热力图已收起")

    def free_quiz(self, mod):
        if mod == "mix":
            qs, title = self.store.pick("mix", 10), "随机 10 题"
        else:
            qs = self.store.pick(mod, 10)
            title = self.store.module_name(mod) + " · 专项 10 题"
        if not qs:
            QMessageBox.information(self, "题库为空", "这个模块还没有题目。")
            return
        QuizDialog(self, self.store, qs, title, self._on_free_finish, source="专项练习").exec()

    def free_quiz_ocr(self):
        pool = []
        for qs in (self.store.ocr_questions or {}).values():
            pool.extend(dict(q, source=q.get("source", "OCR")) for q in qs)
        if not pool:
            QMessageBox.information(self, "OCR 题库为空", "还没有 OCR 解析出的题目。")
            return
        qs = random.sample(pool, min(10, len(pool)))
        QuizDialog(self, self.store, qs, "OCR 题库 · 10 题（答案来自解析篇）",
                   self._on_free_finish, source="OCR题库").exec()

    def _on_free_finish(self, correct, total, _wrongs):
        self.store.save()
        self.refresh_header()
        self.refresh_quiz()
        self.refresh_real()
        self.refresh_review()
        self.refresh_calendar()
        self.refresh_progress()
        self.check_badges()
        best = int(self.store.data.get("combo_best", 0) or 0)
        self._toast(f"本轮答对 {correct}/{total}　历史最高连击 x{best}", 3000)

    def review_wrong(self):
        ws = self.store.data["wrong"]
        if not ws:
            QMessageBox.information(self, "错题本是空的", "没有错题，说明你该去开新的关了。")
            return
        qs = [{"q": w["q"], "o": w["o"], "a": w["a"], "e": w.get("e", ""),
               "module": w.get("module", ""), "material": w.get("material", "")} for w in ws]
        random.shuffle(qs)
        QuizDialog(self, self.store, qs, "错题重做", self._on_free_finish, source="错题本").exec()

    def clear_wrong(self):
        if not self.store.data["wrong"]:
            return
        r = QMessageBox.question(self, "确认", "清空错题本？这会丢掉所有错题记录。")
        if r == QMessageBox.Yes:
            self.store.data["wrong"] = []
            self.store.save()
            self.refresh_quiz()
            self.check_badges()

    # ================= 历年真题 =================
    def _build_real_mod_buttons(self):
        if self.real_mod_row.count():
            return
        for key in ("cs", "yy", "sl", "pd", "zl", "zz"):
            name = self.store.quiz.get("modules", {}).get(key, {}).get("name", key)
            b = QPushButton(name)
            b.setProperty("class", "chipbtn")
            b.clicked.connect(lambda _=False, k=key: self.start_real(k))
            self._add_wrap(self.real_mod_row, b, 3)
        b = QPushButton("整卷随机（30 题）")
        b.setProperty("class", "primary")
        b.clicked.connect(lambda: self.start_real("mix"))
        self._add_wrap(self.real_mod_row, b, 3)

    def refresh_real(self):
        self._build_real_mod_buttons()
        hn = self.store.hn
        if not hn:
            self.lbl_real_src.setText("未找到 quiz_hn.json，真题模块暂不可用。")
            return
        qs = hn["questions"]
        self.lbl_real_src.setText(
            f"来源：{hn.get('source', '')}　｜　已导入 {len(qs)} 道可作答真题　｜　"
            f"当前筛选：{self.cb_year.currentText()} 年")
        keys = ["zz", "cs", "yy", "sl", "pd", "zl"]
        years = sorted({q["year"] for q in qs}, reverse=True)
        rows = []
        for y in years:
            row = [str(y)]
            sub = 0
            for k in keys:
                cnt = sum(1 for q in qs if q["year"] == y and q["module"] == k)
                row.append(str(cnt))
                sub += cnt
            row.append(str(sub))
            rows.append(row)
        rows.append(["合计"] + [str(sum(1 for q in qs if q["module"] == k)) for k in keys]
                    + [str(len(qs))])
        self.table_real.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for ci, val in enumerate(row):
                it = QTableWidgetItem(val)
                it.setTextAlignment(Qt.AlignCenter)
                self.table_real.setItem(r, ci, it)

    def start_real(self, mod):
        hn = self.store.hn
        if not hn:
            QMessageBox.information(self, "没有真题", "缺少 quiz_hn.json。")
            return
        qs = hn["questions"]
        year = self.cb_year.currentText()
        if year != "全部":
            qs = [q for q in qs if q["year"] == year]
        if mod != "mix":
            qs = [q for q in qs if q["module"] == mod]
        if not qs:
            QMessageBox.information(self, "没有题目", "当前筛选条件下没有可作答的题，换个年份或模块。")
            return
        n = int(self.cb_count.currentText().split()[0])
        n = min(n, len(qs))
        picked = random.sample(qs, n)
        modname = "整卷随机" if mod == "mix" else self.store.module_name(mod)
        title = f"{modname} · 真题 {n} 题（{year}）"
        QuizDialog(self, self.store, picked, title, self._on_free_finish, source="历年真题").exec()

    # ================= 模拟考（全真 + 混版 + 打印） =================
    def refresh_exam_ui(self):
        hn = self.store.hn
        if not hn:
            self.cb_exam_year.clear()
            self.cb_exam_year.addItem("（缺少 quiz_hn.json）")
            return
        import exam as _exam
        qs = hn["questions"]
        years = sorted({str(q.get("year")) for q in qs if q.get("year")}, reverse=True)
        # 全真：年份下拉
        cur = self.cb_exam_year.currentText()
        self.cb_exam_year.blockSignals(True)
        self.cb_exam_year.clear()
        self.cb_exam_year.addItems(years)
        if cur in years:
            self.cb_exam_year.setCurrentText(cur)
        self.cb_exam_year.blockSignals(False)
        # 混版：模块下拉 + 年份×抽取数
        mods = _exam.MOD_NAMES
        if self.cb_mix_mod.count() == 0:
            self.cb_mix_mod.addItem("全部模块", "")
            for k in _exam.MOD_ORDER:
                self.cb_mix_mod.addItem(mods[k], k)
        if not self.mix_year_spins:
            for i, y in enumerate(years):
                lab = self._mklabel(f"{y} 年", "muted")
                sp = QSpinBox()
                sp.setRange(0, 20)
                sp.setValue(2)
                sp.setSuffix(" 题")
                sp.valueChanged.connect(self._mix_preview)
                self._mix_grid.addWidget(lab, i // 3, (i % 3) * 2)
                self._mix_grid.addWidget(sp, i // 3, (i % 3) * 2 + 1)
                self.mix_year_spins[y] = sp
        self._mix_preview()
        self.refresh_exam_history()

    def refresh_exam_history(self):
        self.list_exams.clear()
        for rec in reversed((self.store.data.get("exams") or [])[-30:]):
            pct = 100.0 * rec["correct"] / max(1, rec["total"])
            worst = ""
            if rec.get("modules"):
                w = min(rec["modules"].items(),
                        key=lambda kv: kv[1]["correct"] / max(1, kv[1]["total"]))
                worst = f"　最弱：{w[0]} {w[1]['correct']}/{w[1]['total']}"
            auto = "（自动收卷）" if rec.get("auto") else ""
            self.list_exams.addItem(
                f"{rec['ts']}{auto}　{rec.get('kind', '全真')}　{rec['correct']}/{rec['total']}"
                f"（{pct:.0f}%）　用时 {rec.get('minutes_used', 0):.0f} 分钟{worst}")

    def _exam_module(self):
        import exam as _exam
        return _exam

    def _full_paper(self):
        hn = self.store.hn
        if not hn:
            QMessageBox.information(self, "没有真题", "缺少 quiz_hn.json。")
            return None, ""
        year = self.cb_exam_year.currentText()
        qs = self._exam_module().build_full_paper(hn["questions"], year)
        if not qs:
            QMessageBox.information(self, "没有题目", f"{year} 年没有可用题目。")
            return None, ""
        return qs, year

    def _start_full_exam(self):
        qs, year = self._full_paper()
        if not qs:
            return
        mins = self.sp_exam_min.value()
        ex = self._exam_module()
        ex.MockExamDialog(self, qs, mins, f"全真模拟考 · {year} 年整套",
                          on_finish=lambda rec: self._on_mock_finish(rec, "全真")).exec()

    def _print_full_exam(self):
        qs, year = self._full_paper()
        if not qs:
            return
        self._export_paper(f"全真模拟卷 · {year} 年整套", qs, self.sp_exam_min.value())

    def _mix_apply_per(self):
        for sp in self.mix_year_spins.values():
            sp.setValue(self.sp_mix_per.value())

    def _mix_preview(self):
        hn = self.store.hn
        if not hn:
            return
        mod = self.cb_mix_mod.currentData() or ""
        qs = hn["questions"]
        parts = []
        total = 0
        for y, sp in self.mix_year_spins.items():
            n = sp.value()
            if not n:
                continue
            pool = [q for q in qs if str(q.get("year")) == y and (not mod or q.get("module") == mod)]
            total += min(n, len(pool))
            parts.append(f"{y}年 抽{n}（有{len(pool)}）")
        self.lbl_mix_preview.setText("　".join(parts) + f"\n合计约 {total} 题")

    def _mixed_paper(self):
        hn = self.store.hn
        if not hn:
            QMessageBox.information(self, "没有真题", "缺少 quiz_hn.json。")
            return None
        mod = self.cb_mix_mod.currentData() or ""
        plan = [(mod, y, sp.value()) for y, sp in self.mix_year_spins.items() if sp.value()]
        qs = self._exam_module().build_mixed_paper(hn["questions"], plan)
        if not qs:
            QMessageBox.information(self, "没有题目", "按当前配置抽不到题，调整模块或年份数量。")
            return None
        return qs

    def _start_mixed_exam(self):
        qs = self._mixed_paper()
        if not qs:
            return
        mins = max(10, round(len(qs) * 1.2))
        modname = self.cb_mix_mod.currentText()
        ex = self._exam_module()
        ex.MockExamDialog(self, qs, mins, f"混版卷 · {modname}",
                          on_finish=lambda rec: self._on_mock_finish(rec, f"混版·{modname}")).exec()

    def _print_mixed_exam(self):
        qs = self._mixed_paper()
        if not qs:
            return
        mins = max(10, round(len(qs) * 1.2))
        self._export_paper(f"混版卷 · {self.cb_mix_mod.currentText()}", qs, mins)

    def _export_paper(self, title, questions, minutes):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = re.sub(r'[\\/:*?"<>|·]', "_", title)
        path = os.path.join(os.path.expanduser("~/Desktop"), f"打印卷_{safe}_{ts}.html")
        self._exam_module().export_print_html(path, title, questions, minutes)
        if QMessageBox.question(
                self, "已生成打印卷",
                f"已导出：\n{path}\n\n试卷 → 答题卡 → 答案解析 三部分已分页。"
                "现在用浏览器打开（Ctrl+P 即可打印）？") == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _on_mock_finish(self, rec, kind):
        rec["kind"] = kind
        self.store.data.setdefault("exams", []).append(rec)
        self.store.add_xp(min(100, rec["correct"]))
        self.store.save()
        self.refresh_exam_history()
        self.refresh_header()
        self.check_badges()
        self._toast(f"模考完成：{rec['correct']}/{rec['total']}，+{min(100, rec['correct'])} XP", 4000)

    # ================= 闯关 =================
    def _clear_layout(self, lay):
        while lay.count():
            item = lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def refresh_levels(self):
        cur = self.list_levels.currentRow()
        self.list_levels.blockSignals(True)
        self.list_levels.clear()
        weeks = self.store.plan.get("weeks", [])
        lv_q = self.store.quiz.get("levels") or []
        for n, wp in enumerate(weeks, 1):
            st = self.store.level_state(n)
            mark = "★" if st.get("clear") else ("▶" if self.store.is_unlocked(n) else "锁")
            mod = lv_q[n - 1].get("module", "") if n - 1 < len(lv_q) else ""
            QListWidgetItem(f" {mark}  第{n:02d}关  {self.store.module_name(mod)} · {wp.get('theme', '')}",
                            self.list_levels)
        self.list_levels.blockSignals(False)
        if weeks:
            sel = cur if 0 <= cur < len(weeks) else self.store.week_no - 1
            self.list_levels.setCurrentRow(sel)

    def _on_level_select(self, row):
        if row >= 0:
            self.render_level(row + 1)

    def render_level(self, n):
        self._clear_layout(self.level_lay)
        weeks = self.store.plan.get("weeks", [])
        lv_q = self.store.quiz.get("levels") or []
        if not (1 <= n <= len(weeks)) or n - 1 >= len(lv_q):
            self.level_lay.addWidget(self._mklabel("左边选一关开始", "muted"))
            return
        wp = weeks[n - 1]
        st = self.store.level_state(n)
        lv = lv_q[n - 1]
        mod = lv.get("module", "")
        modinfo = self.store.quiz.get("modules", {}).get(mod, {})
        unlocked = self.store.is_unlocked(n)
        trow = QHBoxLayout()
        trow.addWidget(self._mklabel(f"第 {n} 关 · {wp.get('theme', '')}", "h2"))
        state_txt = "已通关 ★" if st.get("clear") else ("可挑战" if unlocked else "未解锁")
        sl = QLabel(state_txt)
        sl.setProperty("class", "ok" if st.get("clear") else "muted")
        trow.addWidget(sl)
        trow.addStretch(1)
        self.level_lay.addLayout(trow)
        self.level_lay.addWidget(self._mklabel(
            f"主攻模块：{modinfo.get('name', mod)}　｜　阶段：{wp.get('phase', '')}　｜　"
            f"通关考最好成绩：{st.get('best', 0)}/5", "muted"))
        self.level_lay.addWidget(self._mklabel(f"模块要点：{modinfo.get('tip', '')}"))
        self.level_lay.addWidget(self._mklabel("本周课时", "h2"))
        lessons = wp.get("lessons") or lv.get("lessons", [])
        self._level_lesson_checks = []
        for i, les in enumerate(lessons):
            row = QHBoxLayout()
            row.setSpacing(6)
            item = self.store.course_of(les)
            if item:
                checked = self.store.course_done(item)
            else:
                checked = bool(st["lessons"][i]) if i < len(st["lessons"]) else False
            cb = QCheckBox()
            cb.setChecked(checked)
            title = self.store.lecture_name(item) if item else \
                (les.get("name", "") + ("（B 站看）" if les.get("bilibili") else ""))
            cb.setText(title)
            cb.toggled.connect(lambda s, n=n, i=i, it=item: self._toggle_lesson(n, i, s, it))
            row.addWidget(cb, 1)
            self._level_lesson_checks.append(cb)
            if item:
                b = QPushButton("开始")
                b.setProperty("class", "mini")
                b.clicked.connect(lambda _=False, it=item: self.open_study(it))
                row.addWidget(b)
                if item.get("note_pdf"):
                    b = QPushButton("笔记")
                    b.setProperty("class", "mini")
                    b.clicked.connect(lambda _=False, it=item: self.open_course_note(it))
                    row.addWidget(b)
                b = QPushButton("自测")
                b.setProperty("class", "mini")
                b.clicked.connect(lambda _=False, it=item: self.self_quiz(it))
                row.addWidget(b)
            elif les.get("bilibili"):
                b = QPushButton("B 站")
                b.setProperty("class", "mini")
                b.clicked.connect(lambda: webbrowser.open("https://www.bilibili.com"))
                row.addWidget(b)
            self.level_lay.addLayout(row)
        self.level_lay.addWidget(self._mklabel("每日节奏", "h2"))
        for i, d in enumerate(wp.get("weekday", [])):
            self.level_lay.addWidget(self._mklabel(f"工作日 {i + 1}　{d}", "muted"))
        self.level_lay.addWidget(self._mklabel(f"周末　{wp.get('weekend', '')}", "muted"))
        self.level_lay.addWidget(self._mklabel(f"通关标准　{wp.get('check', '')}", "warn"))
        bar = QHBoxLayout()
        btn_exam = QPushButton(f"开始通关考（5 题，对 4 题过关）　最好 {st.get('best', 0)}/5")
        btn_exam.setProperty("class", "primary")
        btn_exam.setEnabled(unlocked)
        btn_exam.clicked.connect(lambda _=False, n=n: self.take_exam(n))
        bar.addWidget(btn_exam)
        b = QPushButton("专项刷这模块 10 题")
        b.setProperty("class", "ghost")
        b.clicked.connect(lambda _=False, m=mod: self.free_quiz(m))
        bar.addWidget(b)
        bar.addStretch(1)
        self.level_lay.addLayout(bar)
        if not unlocked:
            self.level_lay.addWidget(self._mklabel(f"先通过第 {n - 1} 关再来解锁这一关", "faint"))
        self.level_lay.addStretch(1)

    def _toggle_lesson(self, n, i, state, item=None):
        now = bool(state)
        if item:
            was = self.store.course_done(item)
            if now == was:
                return
            self.store.set_course_done(item, now)
            if now:
                self.store.add_xp(30)
            else:
                self.store.data["xp"] = max(0, self.store.data.get("xp", 0) - 30)
        else:
            st = self.store.level_state(n)
            arr = st["lessons"]
            while len(arr) <= i:
                arr.append(False)
            was = arr[i]
            arr[i] = now
            if now and not was:
                self.store.add_xp(15)
            elif was and not now:
                self.store.data["xp"] = max(0, self.store.data.get("xp", 0) - 15)
        self.store.save()
        self.refresh_header()
        self.refresh_card()
        self.refresh_courses()
        self.refresh_progress()
        self.check_badges()

    def take_exam(self, n):
        lv_q = self.store.quiz.get("levels") or []
        if n - 1 >= len(lv_q):
            return
        lv = lv_q[n - 1]
        qs = self.store.pick(lv["module"], 5)
        if not qs:
            QMessageBox.information(self, "题库为空", "这一关还没有题目。")
            return
        wp = self.store.plan["weeks"][n - 1]
        QuizDialog(self, self.store, qs, f"第 {n} 关通关考 · {wp['theme']}",
                   lambda c, t, w: self._on_exam_finish(n, c, t, w), source="通关考").exec()

    def _on_exam_finish(self, n, correct, total, wrongs):
        st = self.store.level_state(n)
        st["best"] = max(st.get("best", 0), correct)
        if correct >= 4:
            if not st.get("clear"):
                st["clear"] = True
                self.store.add_xp(200)
                self.store.data["week_checks"][str(n)] = True
                if correct == 5:
                    self.store.data["badges"]["perfect"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            self.store.save()
            self.refresh_levels()
            self.refresh_header()
            self.refresh_route()
            self.refresh_calendar()
            self.check_badges()
            self.refresh_progress()
            extra = "\n首次通关 +200 XP！"
            QMessageBox.information(self, "通关",
                                    f"第 {n} 关通关成功！{correct}/{total}，"
                                    f"已解锁第 {min(n + 1, 18)} 关。{extra}")
        else:
            self.store.save()
            self.refresh_levels()
            self.refresh_progress()
            lines = [f"这次 {correct}/{total}，差 {4 - correct} 题。先看这两处再补考："]
            lv_q = self.store.quiz.get("levels") or [{}]
            mod = lv_q[n - 1].get("module", "") if n - 1 < len(lv_q) else ""
            tip = self.store.quiz.get("modules", {}).get(mod, {}).get("tip", "")
            if tip:
                lines.append("· 模块要点：" + tip)
            for q in wrongs[:3]:
                lines.append("· 错题回顾：" + q.get("q", "")[:40] + "…")
            lines.append("· 把本关课时再看一遍，然后点「开始通关考」")
            QMessageBox.information(self, "没过，但路很清楚", "\n".join(lines))

    def goto_current_level(self):
        for n in range(1, len(self.store.plan.get("weeks", [])) + 1):
            st = self.store.level_state(n)
            if st.get("clear"):
                continue
            if not self.store.is_unlocked(n):
                break
            self.dock_levels.show()
            self.dock_levels.raise_()
            self.list_levels.setCurrentRow(n - 1)
            return
        self._toast("18 关已全部通关")

    # ================= 课程库 =================
    def open_course_dir(self):
        path = (self.store.course or {}).get("root") or ""
        if os.path.isdir(path):
            os.startfile(path)

    def open_subject_docs(self):
        sub = self._selected_subject()
        docs = (sub or {}).get("docs") or []
        root = (self.store.course or {}).get("root", "")
        path = os.path.dirname(os.path.join(root, docs[0])) if docs else root
        if path and os.path.isdir(path):
            os.startfile(path)
        else:
            QMessageBox.information(self, "没有讲义", "这个科目没有配套讲义文件夹。")

    def _selected_subject(self):
        subs = self.store.course.get("subjects", [])
        row = self.list_subject.currentRow()
        return subs[row] if 0 <= row < len(subs) else None

    def _selected_course(self):
        return getattr(self, "_course_view", {}).get(self.table_course.currentRow())

    def refresh_courses(self):
        course = self.store.course
        subs = course.get("subjects", [])
        if not subs:
            self.lbl_course_dir.setText("没有找到 course_index.json，课程库不可用。")
            return
        total = sum(len(s.get("items", [])) for s in subs)
        done = self.store.lessons_done()
        self.lbl_course_dir.setText(
            f"课程根目录：{course.get('root', '')}　｜　{len(subs)} 个科目 · {total} 讲 · 已学 {done} 讲")
        keep = self.list_subject.currentRow()
        self.list_subject.blockSignals(True)
        self.list_subject.clear()
        for s in subs:
            d = sum(1 for it in s.get("items", []) if self.store.course_done(it))
            QListWidgetItem(f"{s['name']}　{d}/{len(s['items'])}", self.list_subject)
        self.list_subject.blockSignals(False)
        if subs:
            self.list_subject.setCurrentRow(keep if 0 <= keep < len(subs) else 0)
        self.fill_course_items()

    def fill_course_items(self):
        self.table_course.blockSignals(True)
        self.table_course.setRowCount(0)
        self._course_view = {}
        sub = self._selected_subject()
        if sub:
            items = sub.get("items", [])
            self.table_course.setRowCount(len(items))
            for i, raw in enumerate(items):
                it = self.store.course_items.get((sub["key"], i + 1)) or \
                     dict(raw, subject=sub["key"], subject_name=sub["name"], seq=i + 1)
                self._course_view[i] = it
                rec = self.store.data["courses"].get(it["video"], {})
                part = it.get("part") or ""
                label = f"第{it['no']}讲" + (part if part in ("上", "下") else "")
                title = it.get("title", "")
                if part and part not in ("上", "下"):
                    title = f"{title}（{part}）"
                vals = [label, title, f"{it.get('mins')} 分" if it.get("mins") else "",
                        "已学 ✓" if rec.get("done") else "未学"]
                for ci, v in enumerate(vals):
                    cell = QTableWidgetItem(v)
                    if rec.get("done") and ci == 3:
                        cell.setForeground(QColor(self.store.colors["ok"]))
                    self.table_course.setItem(i, ci, cell)
        self.table_course.blockSignals(False)
        if self.table_course.rowCount():
            self.table_course.selectRow(0)
        self._refresh_course_detail()

    def _refresh_course_detail(self):
        item = self._selected_course()
        if not item:
            self.lbl_detail_title.setText("本讲详情")
            self.lbl_detail_meta.setText("左边选一讲")
            self.tb_detail.setPlainText("")
            return
        self.lbl_detail_title.setText(self.store.lecture_name(item))
        prog = self.store.data["progress"].get(item["video"], {})
        srt = self.store.srt_of(item)
        rec_t = self.store.tidx.get(item["video"], {}) or {}
        bits = [f"科目：{item.get('subject_name', '')}", f"时长：{item.get('mins', '—')} 分钟",
                f"已学：{'✓' if self.store.course_done(item) else '—'}"]
        if srt:
            bits.append(f"字幕：{'网盘自带' if rec_t.get('src') == 'imported' else '已转写'}")
        else:
            bits.append("字幕：无")
        if prog.get("ms"):
            bits.append(f"上次看到 {int(prog['ms']) // 60000} 分钟")
        if item.get("note_pdf"):
            bits.append("讲义笔记：有")
        self.lbl_detail_meta.setText("　｜　".join(bits))
        self.tb_detail.setPlainText(self._detail_text(item))

    def _detail_text(self, item):
        meta = self.store.meta.get(item.get("subject", ""), {})
        if not meta:
            return "这个科目还没有要点信息，看课时可参考右侧「本讲要点」。"
        lines = [f"■ 本科目主线：{meta.get('name', '')}（{meta.get('module', '')}）", ""]
        if meta.get("key"):
            lines += ["重点：", "  " + str(meta["key"]), ""]
        if meta.get("hard"):
            lines += ["难点：", "  " + str(meta["hard"]), ""]
        if meta.get("trap"):
            lines += ["易错：", "  " + str(meta["trap"]), ""]
        lines.append(f"建议用时：{meta.get('minutes', '—')} 分钟")
        lines.append(f"学完验收：{meta.get('check', '—')}")
        return "\n".join(lines)

    def open_selected_study(self):
        item = self._selected_course()
        if item:
            self.open_study(item)

    def toggle_course(self):
        item = self._selected_course()
        if not item:
            return
        now = not self.store.course_done(item)
        self.store.set_course_done(item, now)
        if now:
            self.store.add_xp(30)
        else:
            self.store.data["xp"] = max(0, self.store.data.get("xp", 0) - 30)
        self.store.save()
        self.refresh_courses()
        self.refresh_levels()
        self.refresh_header()
        self.refresh_card()
        self.refresh_progress()

    def open_course_note(self, item=None):
        item = item or self._selected_course()
        pdf = (item or {}).get("note_pdf")
        if not pdf:
            QMessageBox.information(self, "没有笔记", "这一讲还没有老师笔记 PDF。")
            return
        path = os.path.join((self.store.course or {}).get("root", ""), pdf)
        if os.path.exists(path):
            os.startfile(path)
        else:
            QMessageBox.information(self, "文件不在", "笔记文件路径不存在，先更新课程索引。")

    def open_selected_note(self):
        self.open_course_note()

    def transcribe_selected(self):
        item = self._selected_course()
        if not item:
            QMessageBox.information(self, "先选一讲", "先在右边表格选一讲。")
            return
        self.study_item = item
        self.transcribe_current()

    # ================= 转写 / 自测 =================
    def transcribe_current(self):
        item = self.study_item or self._selected_course() or self.today_item
        if not item:
            QMessageBox.information(self, "先选一讲", "先进入某一讲。")
            return
        if self.trans_proc is not None:
            QMessageBox.information(self, "正在转写", "已有一个转写任务在跑，等它结束。")
            return
        existed = bool(self.store.srt_of(item))
        if existed:
            r = QMessageBox.question(self, "已有字幕", "这一讲已经有字幕了，重新转写会覆盖，继续？")
            if r != QMessageBox.Yes:
                return
        key = f"{item.get('subject')}:{item.get('no')}{item.get('part') or ''}"
        args = [os.path.join(BASE, "transcribe.py"), "--lecture", key]
        if existed:
            args.append("--overwrite")
        proc = QProcess(self)
        proc.setWorkingDirectory(BASE)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.readyReadStandardOutput.connect(self._trans_ready_read)
        proc.finished.connect(lambda *_a: self._trans_finished(item))
        self.trans_proc = proc
        self.lbl_trans.setText("转写中 0%")
        proc.start(sys.executable, args)
        if proc.state() == QProcess.NotRunning and not proc.waitForStarted(3000):
            self.trans_proc = None
            self.lbl_trans.setText("转写启动失败")

    def _trans_ready_read(self):
        if not self.trans_proc:
            return
        raw = bytes(self.trans_proc.readAllStandardOutput()).decode("utf-8", "replace")
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith("[PROGRESS]"):
                parts = line.split(" ", 2)
                pct = parts[1] if len(parts) > 1 else "0"
                note = parts[2] if len(parts) > 2 else ""
                self.lbl_trans.setText(f"转写中 {pct}% {note}")
            elif line.startswith("[ERROR]"):
                self.lbl_trans.setText(line[:80])

    def _trans_finished(self, item):
        self.trans_proc = None
        self.store.tidx = load_json(TIDX_FILE, {}) or {}
        self.store.notes_cache = load_json(NOTES_CACHE, {}) or {}
        ok = bool(self.store.srt_of(item))
        self.lbl_trans.setText("转写完成 ✓" if ok else "转写失败")
        if ok:
            if self.study_item and self.study_item.get("video") == item.get("video"):
                self._load_srt(item)
            self.refresh_card()
            self._refresh_course_detail()
            self._toast("本讲字幕已生成，要点已更新")

    def self_quiz(self, item=None):
        item = item or self.study_item or self.today_item
        if not item:
            QMessageBox.information(self, "先选一讲", "先进入某一讲再自测。")
            return
        mod = SUBJ_MODULE.get(item.get("subject", ""), "mix")
        pool = self.store.module_questions(mod)
        if len(pool) < 5 and mod != "mix":
            pool = pool + self.store.module_questions("mix")
        if not pool:
            QMessageBox.information(self, "题库为空", "题库里没有可用题目。")
            return
        qs = random.sample(pool, min(5, len(pool)))
        qs = [dict(q, module=q.get("module", mod)) for q in qs]
        title = f"本讲自测 · {self.store.lecture_name(item)}"
        QuizDialog(self, self.store, qs, title,
                   lambda c, t, w: self._on_lecture_quiz(item, c, t), source="本讲自测").exec()

    def _on_lecture_quiz(self, item, correct, total):
        rec = self.store.data["lecture_quiz"].setdefault(item["video"], {"best": 0, "tries": 0})
        rec["best"] = max(rec.get("best", 0), correct)
        rec["tries"] = rec.get("tries", 0) + 1
        rec["ts"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        passed = correct >= 4
        if passed and not rec.get("passed"):
            rec["passed"] = True
            self.store.add_xp(30)
        self.store.save()
        self.refresh_header()
        self.refresh_card()
        self.refresh_quiz()
        self.refresh_progress()
        self.check_badges()
        tail = "过关 ✓ +30 XP" if passed else "没过 4 题线，回看本讲难点再来"
        self._toast(f"本讲自测 {correct}/{total}　{tail}", 3000)

    # ================= 真题笔记 =================
    def _ensure_notes(self):
        if self.note_lib is not None:
            return bool(self.note_items)
        try:
            import note_lib
            self.note_lib = note_lib
            idx = note_lib.load_index()
        except Exception as e:
            self.note_lib = None
            self.lbl_notes_src.setText(f"笔记库加载失败：{e}")
            return False
        if not idx or not idx.get("items"):
            self.lbl_notes_src.setText("尚未安装真题笔记库（资料/真题笔记/ + 索引.json）。")
            return False
        self.note_items = idx.get("items", [])
        years = sorted({str(it.get("year", "")) for it in self.note_items if it.get("year")},
                       reverse=True)
        mods = sorted({it.get("module", "") for it in self.note_items if it.get("module")})
        self.cb_note_year.blockSignals(True)
        self.cb_note_mod.blockSignals(True)
        self.cb_note_year.clear()
        self.cb_note_year.addItem("全部")
        self.cb_note_year.addItems(years)
        self.cb_note_mod.clear()
        self.cb_note_mod.addItem("全部")
        self.cb_note_mod.addItems(mods)
        self.cb_note_year.blockSignals(False)
        self.cb_note_mod.blockSignals(False)
        self.lbl_notes_src.setText(
            f"来源：ERRRC/kaogongzhentizhengliu　｜　共 {len(self.note_items)} 条笔记"
            f"（索引 {idx.get('built', '')}）　｜　可按关键词 / 模块 / 年份筛选")
        return True

    def refresh_notes(self):
        if not self._ensure_notes():
            return
        kw = self.ent_note.text().strip().lower()
        kind = self.cb_note_kind.currentText()
        mod = self.cb_note_mod.currentText()
        year = self.cb_note_year.currentText()
        view = []
        for it in self.note_items:
            if kind != "全部" and it.get("kind") != kind:
                continue
            if mod != "全部" and it.get("module") != mod:
                continue
            if year != "全部" and str(it.get("year", "")) != year:
                continue
            if kw and kw not in ("%s %s %s %s" % (it.get("title", ""), it.get("topic", ""),
                                                  it.get("paper", ""), it.get("region", ""))).lower():
                continue
            view.append(it)
        total = len(view)
        view = view[:600]
        self._note_view = view
        self.list_notes.blockSignals(True)
        self.list_notes.clear()
        for it in view:
            tag = " ".join(x for x in (str(it.get("year", "")), it.get("region", ""),
                                       it.get("module", "")) if x)
            title = it.get("title", "")
            if len(title) > 22:
                title = title[:22] + "…"
            QListWidgetItem("%s｜%s｜%s" % (it.get("kind", ""), tag, title), self.list_notes)
        self.list_notes.blockSignals(False)
        self.lbl_note_count.setText(
            f"命中 {total} 条" + (f"，显示前 {len(view)} 条" if total > len(view) else ""))
        if view:
            self.list_notes.setCurrentRow(0)
            self._render_note_item(view[0])
        else:
            self._render_note(None)

    def random_note(self):
        pool = self._note_view or self.note_items
        if not pool:
            return
        it = random.choice(pool)
        if it in self._note_view:
            self.list_notes.setCurrentRow(self._note_view.index(it))
        self._render_note_item(it)

    def _on_note_select(self, row):
        if 0 <= row < len(self._note_view):
            self._render_note_item(self._note_view[row])

    def _render_note_item(self, it):
        if not self.note_lib or not it:
            return
        try:
            d = self.note_lib.read_note(self.note_lib.LIB_DIR, it.get("path", ""))
        except Exception as e:
            self._render_note({"title": "读取失败", "body": str(e)})
            return
        self._render_note(d, it)

    def _render_note(self, d, it=None):
        c = self.store.colors
        esc = html_mod.escape
        if not d:
            self.tb_note.setHtml(
                f"<span style='color:{c['muted']}'>没有匹配的笔记，试试换个关键词。</span>")
            return
        H = []
        h2 = f"color:{c['accent']};font-weight:700;margin-top:10px;"
        H.append(f"<div style='font-size:15pt;font-weight:800;'>{esc(d.get('title', ''))}</div>")
        meta = "　".join(x for x in (
            ("【%s】" % it.get("kind", "")) if it else "",
            str(d.get("year", "")), d.get("region", ""), d.get("paper", ""),
            "考点：" + d.get("topic", "") if d.get("topic") else "") if x)
        H.append(f"<div style='color:{c['muted']}'>{esc(meta)}</div>")
        if d.get("question"):
            H.append(f"<div style='{h2}'>题干</div><div>{esc(d['question'])}</div>")
        opts = d.get("options", [])
        if opts:
            H.append(f"<div style='{h2}'>选项</div>")
            for o in opts:
                ok = o.get("ok")
                style = f"color:{c['ok']};font-weight:700;" if ok else ""
                mark = "　✅" if ok else ""
                H.append(f"<div style='{style}'>{esc(str(o.get('k', '')))}. "
                         f"{esc(str(o.get('t', '')))}{mark}</div>")
        if d.get("answer"):
            H.append(f"<div style='color:{c['ok']};font-weight:700;'>"
                     f"正确答案：{esc(str(d['answer']))}</div>")
        for key, label in (("reasoning", "推理链"), ("fast", "最快解法"),
                           ("traps", "易错点"), ("abstract", "母题抽象"),
                           ("analysis", "官方解析")):
            val = d.get(key, "")
            if val:
                H.append(f"<div style='{h2}'>{label}</div><div>{esc(val)}</div>")
        imgs = d.get("images", [])[:8]
        if imgs and self.note_lib:
            H.append(f"<div style='{h2}'>题图</div>")
            shown = 0
            for rel in imgs:
                full = os.path.join(self.note_lib.LIB_DIR, rel.replace("/", os.sep))
                if os.path.exists(full):
                    url = QUrl.fromLocalFile(full).toString()
                    H.append(f"<img src='{url}' width='680' style='margin:4px 0;'><br>")
                    shown += 1
            if not shown:
                H.append(f"<div style='color:{c['faint']}'>（题图文件未找到）</div>")
        if not any(d.get(k) for k in ("question", "reasoning", "fast", "analysis")):
            H.append(f"<div style='color:{c['muted']}'>（这篇笔记正文较短，下面是原文内容）</div>")
            H.append("<pre>" + esc(d.get("body", "")[:4000]) + "</pre>")
        self.tb_note.setHtml("".join(H))

    def _wrong_notes_search(self, qtext):
        if not self._ensure_notes():
            return []
        kw = re.sub(r"[^一-龥A-Za-z0-9]", "", qtext)
        if not kw:
            return []
        hits = []
        for it in self.note_items:
            t = re.sub(r"[^一-龥A-Za-z0-9]", "", it.get("title", ""))
            if not t:
                continue
            ok = False
            for L in (18, 12, 8):
                if len(kw) >= L and kw[:L] in t:
                    ok = True
                    break
            if not ok and len(t) >= 8 and t[:8] in kw:
                ok = True
            if ok:
                hits.append(it)
                if len(hits) >= 8:
                    break
        return hits

    def wrong_link_notes(self):
        it = self.list_wrong.currentItem()
        if not it:
            QMessageBox.information(self, "先选题", "先在错题本里点选一道错题。")
            return
        qtext = it.data(Qt.UserRole) or ""
        hits = self._wrong_notes_search(qtext)
        if not hits:
            QMessageBox.information(self, "未找到",
                                    "真题笔记库里没找到匹配的题，可去「真题笔记」面板手动搜关键词。")
            return
        self.dock_noteslib.show()
        self.dock_noteslib.raise_()
        self._note_view = hits
        self.list_notes.blockSignals(True)
        self.list_notes.clear()
        for h in hits:
            tag = " ".join(x for x in (str(h.get("year", "")), h.get("region", ""),
                                       h.get("module", "")) if x)
            QListWidgetItem("%s｜%s｜%s" % (h.get("kind", ""), tag, h.get("title", "")[:24]),
                            self.list_notes)
        self.list_notes.blockSignals(False)
        self.list_notes.setCurrentRow(0)
        self._render_note_item(hits[0])
        self._toast(f"在真题笔记库找到 {len(hits)} 条相关")

    # ================= 日历 =================
    def _cal_shift(self, delta):
        self.cal.shift(delta)
        self.refresh_calendar()

    def _cal_today(self):
        self.cal.go_today()
        self.refresh_calendar()

    def refresh_calendar(self):
        self.lbl_cal.setText(f"{self.cal.year} 年 {self.cal.month} 月")
        days_in = cal_mod.monthrange(self.cal.year, self.cal.month)[1]
        studied = 0
        total_min = 0
        for day in range(1, days_in + 1):
            mins = self.store.day_minutes(date(self.cal.year, self.cal.month, day))
            if mins:
                studied += 1
                total_min += mins
        self.lbl_cal_sum.setText(
            f"本月 {studied} 天有学习　合计 {total_min} 分钟（≈{total_min / 60:.1f} 小时）")
        self.cal.update()
        self.show_day(self.cal.selected)

    def show_day(self, d):
        rec = self.store.data["days"].get(d.isoformat(), {})
        checks = rec.get("checks", [])
        done = sum(1 for x in checks if x)
        wd = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][d.weekday()]
        state = "已完成 ✓" if checks and done == len(checks) else f"{done}/{len(checks)}"
        info = (f"专注 {rec.get('focus', 0)} 分钟　｜　在线 {rec.get('app', 0)} 分钟　｜　"
                f"做题量 {rec.get('q', '') or '—'}　｜　正确率 {rec.get('acc', '') or '—'}")
        note = rec.get("note", "") or "（当天没有写记录）"
        c = self.store.colors
        self.tb_day.setHtml(
            f"<b style='color:{c['accent']}'>{d.isoformat()}　{wd}</b>　打卡：{state}<br>"
            f"<span style='color:{c['muted']}'>{info}</span><br>进展：{html_mod.escape(note)}")

    # ================= 战绩 =================
    def refresh_progress(self):
        self._clear_layout(self.prog_lay)
        st = self.store.data["stats"]
        ans, cor = st.get("answered", 0), st.get("correct", 0)
        rate = (cor / ans * 100) if ans else 0
        done_days = sum(1 for r in self.store.data["days"].values()
                        if r.get("checks") and all(r["checks"]))
        total_min = sum(self.store.day_minutes(date.fromisoformat(k))
                        for k in self.store.data["days"] if k.count("-") == 2)
        name, idx = self.store.rank()
        stats = [("当前称号", f"Lv.{idx + 1} {name}"), ("总 XP", str(self.store.data.get("xp", 0))),
                 ("连续打卡", f"{self.store.streak()} 天"), ("累计打卡", f"{done_days} 天"),
                 ("通关数", f"{self.store.cleared_count()}/18"), ("做题正确率", f"{rate:.0f}%"),
                 ("累计学习", f"{total_min / 60:.1f} 时"),
                 ("最高连击", f"x{self.store.data.get('combo_best', 0)}"),
                 ("开启宝箱", f"{len(self.store.data.get('chests', {}))} 天"),
                 ("导入资料", f"{len(self.store.data.get('imports', []))} 份"),
                 ("成就徽章", f"{len(self.store.data.get('badges', {}))}/{len(BADGES)}")]
        grid = QGridLayout()
        grid.setHorizontalSpacing(26)
        for i, (k, v) in enumerate(stats):
            lv = QLabel(v)
            lv.setProperty("class", "h2")
            lk = QLabel(k)
            lk.setProperty("class", "muted")
            grid.addWidget(lv, (i // 6) * 2, i % 6)
            grid.addWidget(lk, (i // 6) * 2 + 1, i % 6)
        self.prog_lay.addLayout(grid)
        self.prog_lay.addWidget(self._mklabel("学情（讲次 / 自测 / 专注）", "h2"))
        subs = self.store.course.get("subjects", [])
        total_l = sum(len(s.get("items", [])) for s in subs)
        done_l = self.store.lessons_done()
        lq = list(self.store.data.get("lecture_quiz", {}).values())
        avg = sum(v.get("best", 0) for v in lq) / len(lq) if lq else 0
        week_min = sum(self.store.day_minutes(date.today() - timedelta(days=i)) for i in range(7))
        items = [("讲次完成率", f"{done_l}/{total_l}"),
                 ("写过笔记", f"{len(self.store.data.get('notes', {}))} 讲"),
                 ("讲过自测", f"{len(lq)} 讲"), ("自测均分", f"{avg:.1f}/5"),
                 ("近 7 天专注", f"{week_min / 60:.1f} 时"),
                 ("错题本", f"{len(self.store.data.get('wrong', []))} 题")]
        row2 = QHBoxLayout()
        for k, v in items:
            lv = QLabel(v)
            lk = QLabel(k)
            lk.setProperty("class", "muted")
            row2.addWidget(lv)
            row2.addWidget(lk)
            row2.addSpacing(14)
        row2.addStretch(1)
        self.prog_lay.addLayout(row2)
        self.prog_lay.addWidget(self._mklabel("成就徽章", "h2"))
        bgrid = QGridLayout()
        bgrid.setHorizontalSpacing(8)
        bgrid.setVerticalSpacing(8)
        hit = self.store.data["badges"]
        c = self.store.colors
        for i, (key, name_b, desc) in enumerate(BADGES):
            got = key in hit
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(8, 6, 8, 6)
            lt = QLabel(("★ " if got else "☆ ") + name_b)
            lt.setStyleSheet(f"color:{c['accent'] if got else c['faint']};font-weight:700;")
            ld = QLabel(desc)
            ld.setProperty("class", "faint")
            ld.setWordWrap(True)
            cl.addWidget(lt)
            cl.addWidget(ld)
            bgrid.addWidget(card, i // 5, i % 5)
        self.prog_lay.addLayout(bgrid)
        self.prog_lay.addWidget(self._mklabel("18 周进度（双击切换“已完成”）", "h2"))
        weeks = self.store.plan.get("weeks", [])
        lv_q = self.store.quiz.get("levels") or []
        tb = QTableWidget(len(weeks), 5)
        tb.setHorizontalHeaderLabels(["周", "模块", "主题", "关卡", "状态"])
        tb.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        tb.verticalHeader().setVisible(False)
        tb.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tb.setMaximumHeight(340)
        for n, wp in enumerate(weeks, 1):
            mod = lv_q[n - 1].get("module", "") if n - 1 < len(lv_q) else ""
            cleared = self.store.level_state(n).get("clear")
            week_done = self.store.data["week_checks"].get(str(n), False)
            state = "已通关" if cleared else ("进行中" if n == self.store.week_no else "未开始")
            if week_done:
                state += " ✓"
            vals = [f"第{n}周", self.store.module_name(mod), wp.get("theme", ""),
                    "★" if cleared else "", state]
            for ci, v in enumerate(vals):
                tb.setItem(n - 1, ci, QTableWidgetItem(str(v)))
        tb.itemDoubleClicked.connect(self._toggle_week)
        self.prog_lay.addWidget(tb)
        self.prog_lay.addStretch(1)

    def _toggle_week(self, it):
        n = str(it.row() + 1)
        wc = self.store.data["week_checks"]
        wc[n] = not wc.get(n, False)
        self.store.save()
        self.refresh_progress()

    # ================= 建议 =================
    def refresh_route(self):
        self.lbl_next.setText(self.store.next_step())
        c = self.store.colors
        esc = html_mod.escape
        h1 = f"color:{c['accent']};font-size:14pt;font-weight:800;"
        h2 = f"color:{c['text']};font-weight:700;margin-top:10px;"
        body = f"color:{c['text']};"
        H = [f"<div style='{h1}'>河南省考 · 零基础 18 周学习顺序</div>"]
        H.append(f"<div style='{body}'>在职时间账：工作日早 50 + 午 20 + 晚 100 ≈ 170 分钟；"
                 f"周末各 4—5 小时。<br>总原则：先拿性价比最高的模块，把涨分最快的路走完，再补慢的。</div>")
        H.append(f"<div style='{h2}'>一、模块优先级</div>")
        mods = sorted([(k, v) for k, v in (self.store.quiz.get("modules") or {}).items()
                       if k != "mix"], key=lambda x: x[1].get("priority", 99))
        for i, (_k, v) in enumerate(mods, 1):
            H.append(f"<div style='{body}'>{i}. {esc(v.get('name', ''))}"
                     f"（优先级 {v.get('priority', '')}）—— {esc(v.get('tip', ''))}</div>")
        H.append(f"<div style='{h2}'>二、三个阶段</div>")
        H.append(f"<div style='{body}'>基础期 第 1—5 周：资料分析 10 讲 + 资料速算 12 讲。<br>"
                 f"强化期 第 6—15 周：判断推理 → 言语理解，每学完一块就做通关考。<br>"
                 f"补漏期 第 16—18 周：数量保底、常识政治每天 20 题、整套真题限时。<br>"
                 f"说明：这套视频只有行测，申论请周末另排时间。</div>")
        H.append(f"<div style='{h2}'>三、怎么学</div>")
        H.append(f"<div style='{body}'>1) 先限时做一套真题，把每道错题标上题型叶子节点；<br>"
                 f"2) 每个小点做 15 题，对 9 题以上才换下一个；<br>"
                 f"3) 全部过完叫“筑基成功”，正确率应稳定过 60%；<br>"
                 f"4) 之后压缩时间做套卷，逼自己暴露时间问题。</div>")
        H.append(f"<div style='{h2}'>四、每周检验标准</div>")
        for wp in self.store.plan.get("weeks", []):
            H.append(f"<div style='{body}'>第 {wp.get('w', '?'):>2} 周｜{wp.get('phase', '')}｜"
                     f"{esc(wp.get('theme', ''))}　→　{esc(wp.get('check', ''))}</div>")
        H.append(f"<div style='{h2}'>五、外部资源</div>")
        for text, url in (
                ("李梦娇常识速记口诀 88 条", "https://github.com/crossoverJie"),
                ("决战行测 5000 题", "https://github.com/"),
                ("申论规范词表达 43 页", "https://github.com/"),
                ("考试大纲（河南省人事考试网）", "https://www.hnrsks.com"),
                ("真题整理（粉笔/华图公开题）", "https://fenbi.com")):
            H.append(f"<div style='{body}'>· <a href='{url}' "
                     f"style='color:{c['accent']};'>{esc(text)}</a></div>")
        H.append(f"<div style='{h2}'>六、少走弯路（GitHub / 社区高赞经验）</div>")
        groups = {}
        for it in self.store.advice.get("items", []):
            groups.setdefault(it.get("tag", "其他"), []).append(it)
        order = ["选岗", "行测", "申论", "时间管理", "心态", "复盘", "其他"]
        if not groups:
            H.append(f"<div style='{body}'>advice.json 还没生成。</div>")
        for g in order + [k for k in groups if k not in order]:
            if g not in groups:
                continue
            H.append(f"<div style='{h2}'>【{g}】</div>")
            for it in groups[g]:
                H.append(f"<div style='{body}'>· {esc(it.get('title', ''))}："
                         f"{esc(it.get('content', ''))}</div>")
                if it.get("source"):
                    H.append(f"<div style='{body}'>　<a style='color:{c['muted']};' "
                             f"href='{it['source']}'>来源：{esc(it['source'])}</a></div>")
        self.tb_route.setHtml("".join(H))

    def _route_link(self, url):
        QDesktopServices.openUrl(url)

    # ================= 设置 =================
    def _on_scale_move(self, val):
        self.lbl_scale_val.setText(f"{int(val)}%")
        if getattr(self, "_scale_timer", None) is None:
            self._scale_timer = QTimer(self)
            self._scale_timer.setSingleShot(True)
            self._scale_timer.timeout.connect(
                lambda: self._apply_ui_scale(self.scale_ui.value()))
        self._scale_timer.start(300)

    def _apply_ui_scale(self, pct):
        pct = int(pct)
        self.scale_ui.blockSignals(True)
        self.scale_ui.setValue(pct)
        self.scale_ui.blockSignals(False)
        self.lbl_scale_val.setText(f"{pct}%")
        scale = max(0.8, min(1.8, pct / 100.0))
        self.store.data.setdefault("settings", {})["ui_scale"] = scale
        self.store.save()
        QApplication.instance().setFont(QFont("Microsoft YaHei UI", max(8, int(10 * scale))))
        self._toast(f"界面缩放 {pct}% 已保存（个别面板重启后完全生效）")

    def _save_study_time(self):
        wd = max(30, min(600, self.sp_min_wd.value()))
        we = max(30, min(900, self.sp_min_we.value()))
        st = self.store.data.setdefault("settings", {})
        st["minutes_weekday"] = wd
        st["minutes_weekend"] = we
        self.store.replan_imports(save=True)
        self.refresh_imports()
        self._toast(f"已保存：工作日 {wd} 分钟、周末 {we} 分钟，任务已重排")

    # ---------- 备份 / 课程目录 / 运行环境 ----------
    def _refresh_env_labels(self):
        lb = latest_backup()
        if lb:
            stamp = os.path.basename(lb)[5:-5]
            try:
                stamp = datetime.strptime(stamp, "%Y%m%d_%H%M%S").strftime("%m-%d %H:%M")
            except Exception:
                pass
            n = len(glob.glob(os.path.join(BACKUP_DIR, "data_*.json")))
            self.lbl_backup.setText(f"最近备份：{stamp}　　共 {n} 份（自动保留最近 30 份）")
        else:
            self.lbl_backup.setText("还没有备份。程序每次启动会自动备份 data.json。")

        root = (self.store.course.get("root") or "").strip()
        self.lbl_course_root.setText(
            ("当前课程目录：\n" + root) if root else
            "还没有指定课程目录。点「选择课程目录」指向你自己的视频文件夹，会自动生成索引并开始解析。")

        ff = os.path.join(RUNTIME_DIR, "ffmpeg", "ffmpeg.exe")
        ff_ok = os.path.exists(ff) or bool(shutil.which("ffmpeg"))
        vlc_ok = any(os.path.exists(os.path.join(p, "libvlc.dll")) for p in VLC_PATHS)
        model_ok = os.path.isdir(os.path.join(CACHE_DIR, "whisper")) and \
            bool(glob.glob(os.path.join(CACHE_DIR, "whisper", "faster-whisper-*")))
        mark = lambda ok: "✅" if ok else "❌"
        self.lbl_runtime.setText(
            f"ffmpeg {mark(ff_ok)}　VLC {mark(vlc_ok)}　语音模型 {mark(model_ok)}\n"
            + ("缺少的项点「一键准备运行库」自动下载到 运行库/ 和 缓存/。"
               if not (ff_ok and vlc_ok and model_ok) else "运行环境完整，可离线使用。"))

    def _do_backup(self):
        p = backup_data()
        if p:
            self._refresh_env_labels()
            self._toast("已备份：" + os.path.basename(p))
        else:
            self._toast("备份失败：data.json 不存在或无法写入")

    def _do_restore(self):
        if not os.path.isdir(BACKUP_DIR):
            QMessageBox.information(self, "恢复备份", "还没有任何备份。")
            return
        p, _ = QFileDialog.getOpenFileName(
            self, "选择要恢复的备份", BACKUP_DIR, "备份文件 (data_*.json)")
        if not p:
            return
        if QMessageBox.question(self, "恢复备份",
                                f"用这份备份覆盖当前 data.json？\n\n{os.path.basename(p)}\n"
                                "当前数据会先自动备份一份，不会丢。") != QMessageBox.Yes:
            return
        try:
            backup_data()
            shutil.copy2(p, DATA_FILE)
        except Exception as e:
            QMessageBox.warning(self, "恢复失败", str(e))
            return
        QMessageBox.information(self, "已恢复", "数据已恢复，请重启程序生效。")

    def _open_backup_dir(self):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(BACKUP_DIR))

    def _open_course_root(self):
        root = (self.store.course.get("root") or "").strip()
        if root and os.path.isdir(root):
            QDesktopServices.openUrl(QUrl.fromLocalFile(root))
        else:
            self._toast("还没设置课程目录")

    def _choose_course_root(self):
        cur = self.store.course.get("root") or BASE
        root = QFileDialog.getExistingDirectory(self, "选择课程视频所在文件夹", cur)
        if not root:
            return
        self._toast("正在扫描课程目录…", 60000)
        QApplication.processEvents()
        try:
            import importlib
            mod = importlib.import_module("生成课程索引")
            index = mod.build(root)
            save_json(COURSE_FILE, index)
        except Exception as e:
            QMessageBox.warning(self, "生成课程索引失败", str(e))
            return
        self.store.reload_course()
        self.refresh_courses()
        self.refresh_tasks()
        self._refresh_env_labels()
        subs = index.get("subjects", [])
        n = sum(len(s.get("items", [])) for s in subs)
        self._toast(f"已索引 {len(subs)} 个科目 · {n} 讲", 4000)
        if not n:
            QMessageBox.information(self, "没找到视频",
                                    "这个目录里没扫到视频文件。请选择包含科目子文件夹的课程根目录。")
            return
        if QMessageBox.question(
                self, "开始解析",
                f"已识别 {n} 讲。现在开始后台解析吗？\n\n"
                "会先转写第 1 讲（几分钟后就能边看边跟读），其余讲次在后台按顺序排队。") == QMessageBox.Yes:
            spawn_transcribe(["--all"])
            self._toast("后台解析已启动：第 1 讲优先，其余排队", 4000)

    def _prep_runtime(self):
        if getattr(sys, "frozen", False):
            QMessageBox.information(
                self, "运行环境",
                "绿色版请用完整的压缩包（内含 运行库/ 与 缓存/whisper）。\n"
                "若提示缺失，把这两个目录从完整包拷回程序目录即可，无需安装 Python。")
            return
        script = os.path.join(BASE, "准备运行环境.py")
        if not os.path.exists(script):
            QMessageBox.information(self, "运行环境",
                                    "没找到 准备运行环境.py。\n"
                                    "请手动安装 VLC 64 位、ffmpeg，并把语音模型放到 缓存/whisper/。")
            return
        subprocess.Popen([sys.executable, script], cwd=BASE)
        self._toast("已打开运行库下载窗口，完成后点「重新检测」", 5000)

    # ---------- 杂项 ----------
    def _toast(self, text, ms=2600):
        lbl = QLabel(text, self)
        lbl.setObjectName("Toast")
        lbl.adjustSize()
        lbl.move((self.width() - lbl.width()) // 2, self.height() - lbl.height() - 60)
        eff = QGraphicsOpacityEffect(lbl)
        lbl.setGraphicsEffect(eff)
        lbl.show()
        lbl.raise_()
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(ms)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.InCubic)
        anim.finished.connect(lbl.deleteLater)
        anim.start()

    def closeEvent(self, e):
        self.save_note(silent=True)
        self._persist_state()
        self.store.save()
        # 退出挽留：任务没做完时先问一句（与 tk 版 _ask_exit 对齐）
        try:
            rec = self.store.day_record()
            tasks = self.store.tasks_for_today()
            checks = rec.get("checks") or []
            done = sum(1 for i in range(len(tasks)) if i < len(checks) and checks[i])
            done += sum(1 for _m, cb in self._import_checks if cb.isChecked())
            total = len(tasks) + len(self._import_checks)
        except Exception:
            done, total = 0, 0
        if total and done < total:
            box = QMessageBox(self)
            box.setWindowTitle("先别急着走")
            box.setText(f"今日任务 {done}/{total}，还没全清。")
            btn_study = box.addButton("再学 10 分钟", QMessageBox.AcceptRole)
            btn_quit = box.addButton("就到这里", QMessageBox.DestructiveRole)
            box.addButton("取消", QMessageBox.RejectRole)
            box.exec()
            clicked = box.clickedButton()
            if clicked is btn_study:
                self.dock_card.show()
                self.dock_card.raise_()
                self._toast("好，那就再学 10 分钟")
                e.ignore()
                return
            if clicked is not btn_quit:
                e.ignore()
                return
        elif total:
            r = QMessageBox.information(self, "今天圆满收工", "今日任务全清，明天见。",
                                        QMessageBox.Ok | QMessageBox.Cancel)
            if r != QMessageBox.Ok:
                e.ignore()
                return
        if self.trans_proc is not None:
            self.trans_proc.kill()
            self.trans_proc = None
        self.video.release()
        e.accept()


def spawn_transcribe(extra):
    """后台拉起转写/OCR 管线（无控制台窗口），首讲优先时用。"""
    cmd = [sys.executable]
    if not getattr(sys, "frozen", False):
        cmd.append(os.path.abspath(__file__))
    cmd += ["--transcribe"] + list(extra)
    flags = 0x08000000 if os.name == "nt" else 0
    try:
        return subprocess.Popen(cmd, cwd=BASE, creationflags=flags,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        return None


def main():
    # 免安装：子进程转发到转写管线
    if "--transcribe" in sys.argv:
        import transcribe
        i = sys.argv.index("--transcribe")
        sys.argv = [sys.argv[0]] + sys.argv[i + 1:]
        raise SystemExit(transcribe.main())
    # 启动时自动备份一次 data.json
    backup_data()
    # pythonw（无控制台）下 libvlc 的 C 层 stderr/stdout 写入会让进程崩溃，
    # 把 1/2 号文件描述符重定向到空设备。
    if sys.stdout is None or sys.stderr is None:
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            for fd in (1, 2):
                try:
                    os.dup2(devnull, fd)
                except OSError:
                    pass
            if sys.stdout is None:
                sys.stdout = open(os.devnull, "w")
            if sys.stderr is None:
                sys.stderr = open(os.devnull, "w")
        except OSError:
            pass
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("考公学习助手 · Qt")
    # 与旧版一致的界面缩放
    tmp = load_json(DATA_FILE, {}) or {}
    scale = float((tmp.get("settings", {}) or {}).get("ui_scale", 1.0) or 1.0)
    scale = max(0.8, min(1.8, scale))
    app.setFont(QFont("Microsoft YaHei UI", max(8, int(10 * scale))))
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
