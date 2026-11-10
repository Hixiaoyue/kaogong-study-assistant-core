# -*- coding: utf-8 -*-
"""考公学习助手 v3 · 河南省考 18 关 + 真题 + 课程库 + 学习日历
单文件本地程序。数据全部保存在同目录，不上传任何云端。
依赖：仅 Python 标准库（tkinter）。
"""
import bisect
import calendar
import json
import os
import random
import re
import shutil
import subprocess
import threading
import time
import webbrowser
from datetime import date, datetime, timedelta

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, messagebox, simpledialog, filedialog

BASE = os.path.dirname(os.path.abspath(__file__))
PLAN_FILE = os.path.join(BASE, "plan.json")
QUIZ_FILE = os.path.join(BASE, "quiz.json")
HN_FILE = os.path.join(BASE, "quiz_hn.json")
COURSE_FILE = os.path.join(BASE, "course_index.json")
DATA_FILE = os.path.join(BASE, "data.json")
COURSE_DIR = os.path.join(BASE, "课程")
META_FILE = os.path.join(BASE, "lecture_meta.json")
KNOW_FILE = os.path.join(BASE, "knowledge.json")
ADVICE_FILE = os.path.join(BASE, "advice.json")
TRANSCRIPT_DIR = os.path.join(BASE, "转写")
CACHE_DIR = os.path.join(BASE, "缓存")
NOTES_CACHE = os.path.join(CACHE_DIR, "lecture_notes.json")
PY_EXE = os.environ.get("KAOGONG_PY", r"C:\Users\Administrator\AppData\Local\Programs\Python\Python313\python.exe")
if not os.path.exists(PY_EXE):
    import sys
    PY_EXE = sys.executable

FONT = ("Microsoft YaHei UI", 10)
FONT_S = ("Microsoft YaHei UI", 9)
FONT_B = ("Microsoft YaHei UI", 11, "bold")
FONT_T = ("Microsoft YaHei UI", 14, "bold")
FONT_XL = ("Microsoft YaHei UI", 20, "bold")

COLOR_BG = "#F5F5F7"
COLOR_CARD = "#FFFFFF"
COLOR_MAIN = "#0071E3"
COLOR_MUTED = "#6E6E73"
COLOR_LINE = "#E5E5EA"
COLOR_OK = "#248A3D"
COLOR_BAD = "#D70015"
COLOR_XP = "#B45309"
COLOR_TEXT = "#1D1D1F"
COLOR_TEXT2 = "#3A3A3C"
COLOR_SOFT = "#F2F7FF"

RANKS = [
    (0, "备考新兵"), (300, "行测学徒"), (700, "刷题工兵"), (1200, "错题猎人"),
    (1800, "考场老兵"), (2500, "冲刺尖兵"), (3400, "上岸预备役"), (4500, "准上岸"),
]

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

QUOTES = [
    "今天不必学很多，但要真的开始。",
    "上岸不是某一天爆发，而是每天都来。",
    "先把最小的一步走完，动力会跟上。",
    "你与上岸之间，只差今天这一讲。",
    "做完 25 分钟，你会感谢现在的自己。",
    "错题不是打击，是命题人给你的提示。",
    "慢一点没关系，别停在这里。",
    "把不会的题，变成明天的会。",
    "情绪会波动，计划不会背叛你。",
    "今天多懂一个知识点，考场就少慌一秒。",
    "先完成，再完美。",
    "稳定输出，比偶尔拼命更接近上岸。",
    "你不需要状态好，只需要开始。",
    "每一次打勾，都是给未来的自己投票。",
    "再坚持一讲，排名就往前走一点。",
]

VIDEO_EXT = (".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".ts", ".rmvb", ".m4v")
PDF_EXT = (".pdf",)
IMG_EXT = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
DOC_EXT = (".docx",)
SHEET_EXT = (".xlsx", ".xlsm", ".csv")
IMPORT_DIR = os.path.join(BASE, "资料", "导入")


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


def rank_of(xp):
    name, idx = RANKS[0][1], 0
    for i, (need, n) in enumerate(RANKS):
        if xp >= need:
            name, idx = n, i
    return name, idx


def load_srt(path):
    """优先复用 transcribe.parse_srt；解析失败返回空列表。"""
    try:
        from transcribe import parse_srt
        return parse_srt(path)
    except Exception:
        return []


def fmt_ms(ms):
    sec = max(0, int(ms // 1000))
    return "%02d:%02d" % (sec // 60, sec % 60)


class TimeLine(tk.Canvas):
    """可点击 / 拖动的视频时间线，比默认 Scale 更直观。"""

    def __init__(self, master, on_seek, on_preview=None, **kw):
        kw.setdefault("height", 42)
        super().__init__(master, bg=COLOR_CARD, highlightthickness=0, bd=0,
                         cursor="hand2", **kw)
        self.on_seek = on_seek
        self.on_preview = on_preview
        self.ratio = 0.0
        self.preview = None
        self.dragging = False
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Button-1>", self._drag_start)
        self.bind("<B1-Motion>", self._drag_move)
        self.bind("<ButtonRelease-1>", self._drag_end)

    def set_ratio(self, r):
        if self.dragging:
            return
        self.ratio = max(0.0, min(1.0, float(r)))
        self.redraw()

    def _x_to_ratio(self, x):
        pad = 12
        w = max(1, self.winfo_width() - pad * 2)
        return max(0.0, min(1.0, (x - pad) / w))

    def _drag_start(self, e):
        self.dragging = True
        self.preview = self._x_to_ratio(e.x)
        self._emit_preview()
        self.redraw()

    def _drag_move(self, e):
        if not self.dragging:
            return
        self.preview = self._x_to_ratio(e.x)
        self._emit_preview()
        self.redraw()

    def _drag_end(self, e):
        self.preview = self._x_to_ratio(e.x)
        self._emit_preview()
        ratio = self.preview
        self.ratio = ratio
        self.dragging = False
        self.preview = None
        self.redraw()
        if self.on_seek:
            self.on_seek(ratio)

    def _emit_preview(self):
        if self.on_preview and self.preview is not None:
            self.on_preview(self.preview)

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 2:
            return
        pad = 12
        y = h // 2
        ratio = self.preview if self.preview is not None else self.ratio
        self.create_line(pad, y, w - pad, y, width=9, capstyle="round", fill="#E5E5EA")
        for tick in (0.25, 0.5, 0.75):
            tx = pad + (w - pad * 2) * tick
            self.create_line(tx, y - 6, tx, y + 6, fill="#C7C7CC")
        x = pad + (w - pad * 2) * ratio
        if x > pad + 1:
            self.create_line(pad, y, x, y, width=9, capstyle="round", fill=COLOR_MAIN)
        self.create_oval(x - 8, y - 8, x + 8, y + 8, fill=COLOR_MAIN,
                         outline=COLOR_CARD, width=2, tags="knob")


class QuizWindow(tk.Toplevel):
    """刷题窗口：支持长材料（真题）、单选、即时解析"""

    def __init__(self, master, app, questions, title, on_finish, source=""):
        super().__init__(master)
        self.app = app
        self.qs = questions
        self.on_finish = on_finish
        self.source = source
        self.idx = 0
        self.correct = 0
        self.wrongs = []
        self.answered = False
        self.explain_open = False
        self.pick = tk.IntVar(value=-1)

        self.title(title)
        self.geometry("900x700")
        self.configure(bg=COLOR_BG)
        self.transient(master)
        self.grab_set()

        top = tk.Frame(self, bg="#FBFBFD")
        top.pack(fill="x")
        self.lbl_title = tk.Label(top, text=title, bg="#FBFBFD", fg=COLOR_TEXT, font=FONT_B)
        self.lbl_title.pack(anchor="w", padx=20, pady=(14, 2))
        self.lbl_sub = tk.Label(top, text="", bg="#FBFBFD", fg=COLOR_MUTED, font=FONT_S)
        self.lbl_sub.pack(anchor="w", padx=20, pady=(0, 12))
        tk.Frame(self, bg=COLOR_LINE, height=1).pack(fill="x")

        body = tk.Frame(self, bg=COLOR_BG)
        body.pack(fill="both", expand=True, padx=12, pady=10)

        qcard = tk.Frame(body, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_LINE)
        qcard.pack(fill="both", expand=True)
        self.txt_q = tk.Text(qcard, height=10, font=FONT, wrap="word", relief="flat",
                             bg=COLOR_CARD, fg="#1D1D1F", padx=14, pady=12, spacing3=4)
        qsb = ttk.Scrollbar(qcard, command=self.txt_q.yview)
        self.txt_q.configure(yscrollcommand=qsb.set)
        qsb.pack(side="right", fill="y")
        self.txt_q.pack(side="left", fill="both", expand=True)
        self.txt_q.tag_configure("mat", foreground="#3A3A3C", font=self.app._fnt(9),
                                 lmargin1=8, lmargin2=8, spacing3=3)
        self.txt_q.tag_configure("stem", font=self.app._fnt(11, True),
                                 foreground="#1D1D1F", spacing1=6)
        self.txt_q.configure(state="disabled")

        self.opt_frame = tk.Frame(body, bg=COLOR_BG)
        self.opt_frame.pack(fill="x", pady=(8, 0))

        fcard = tk.Frame(body, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_LINE)
        fcard.pack(fill="both", expand=True, pady=(8, 0))
        self.txt_fb = tk.Text(fcard, height=9, font=FONT, wrap="word", relief="flat",
                              bg=COLOR_CARD, fg=COLOR_MUTED, padx=12, pady=8)
        fsb = ttk.Scrollbar(fcard, command=self.txt_fb.yview)
        self.txt_fb.configure(yscrollcommand=fsb.set)
        fsb.pack(side="right", fill="y")
        self.txt_fb.pack(side="left", fill="both", expand=True)

        bar = tk.Frame(body, bg=COLOR_BG)
        bar.pack(fill="x", pady=(8, 0))
        self.btn_do = tk.Button(bar, text="提交答案", command=self.submit, bg=COLOR_MAIN,
                                fg="white", font=FONT_B, relief="flat", padx=20, pady=7,
                                cursor="hand2")
        self.btn_do.pack(side="left")
        self.btn_exp = tk.Button(bar, text="查看解析", command=self.toggle_explain,
                                 bg="#EEF4FF", fg=COLOR_MAIN, font=FONT_S, relief="flat",
                                 padx=14, pady=7, cursor="hand2", bd=0)
        self.btn_exp.pack(side="left", padx=8)
        tk.Button(bar, text="退出", command=self.destroy, bg="#E5E5EA", fg="#3A3A3C",
                  font=FONT_S, relief="flat", padx=14, pady=7,
                  cursor="hand2").pack(side="left", padx=8)

        self.show_q()

    def _set_text(self, widget, chunks):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        for text, tag in chunks:
            widget.insert("end", text, tag if tag else ())
        widget.configure(state="disabled")

    def show_q(self):
        if self.idx >= len(self.qs):
            return self.finish()
        self.answered = False
        self.explain_open = False
        self.pick.set(-1)
        q = self.qs[self.idx]
        self.lbl_sub.config(text=f"第 {self.idx + 1} / {len(self.qs)} 题　｜　已答对 {self.correct} 题"
                                 + (f"　｜　{self.source}" if self.source else ""))
        chunks = []
        if q.get("material"):
            chunks.append(("【材料】\n" + q["material"] + "\n\n", "mat"))
        chunks.append((q["q"], "stem"))
        self._set_text(self.txt_q, chunks)
        self._set_text(self.txt_fb, [("选好答案后点「提交答案」。\n"
                                      "答案与解析默认隐藏，点「查看解析」才会展开。", "hint")])
        self.txt_fb.tag_configure("hint", foreground=COLOR_MUTED, font=self.app._fnt(9))
        for w in self.opt_frame.winfo_children():
            w.destroy()
        for i, opt in enumerate(q["o"]):
            tk.Radiobutton(self.opt_frame, text=f"{'ABCD'[i]}. {opt}", variable=self.pick,
                           value=i, bg=COLOR_BG, fg="#1D1D1F", font=FONT, anchor="w",
                           justify="left", activebackground=COLOR_BG,
                           selectcolor=COLOR_CARD, wraplength=800,
                           cursor="hand2").pack(fill="x", anchor="w", pady=2)
        self.btn_do.config(text="提交答案", command=self.submit, state="normal")
        self.btn_exp.config(text="查看解析")

    def submit(self):
        if self.answered:
            return
        if self.pick.get() < 0:
            messagebox.showwarning("还没选", "先选一个选项再提交。", parent=self)
            return
        q = self.qs[self.idx]
        self.answered = True
        ok = self.pick.get() == q["a"]
        if ok:
            self.correct += 1
            self.app.add_xp(10, silent=True)
        else:
            self.wrongs.append(q)
            self.app.add_xp(2, silent=True)

        st = self.app.data.setdefault("stats", {"answered": 0, "correct": 0})
        st["answered"] = st.get("answered", 0) + 1
        if ok:
            st["correct"] = st.get("correct", 0) + 1
        if q.get("paper"):
            st["real"] = st.get("real", 0) + 1
        self.app.record_answer(q, ok)
        save_json(DATA_FILE, self.app.data)

        self.txt_fb.configure(state="normal")
        self.txt_fb.delete("1.0", "end")
        head = "✓ 答对了" if ok else "✗ 答错了"
        self.txt_fb.insert("end", head + "\n\n", ("ok" if ok else "bad"))
        self.txt_fb.insert("end", "答案与解析已隐藏，点上方「查看解析」展开。", "hint")
        self.txt_fb.tag_configure("ok", foreground=COLOR_OK, font=self.app._fnt(11, True))
        self.txt_fb.tag_configure("bad", foreground=COLOR_BAD, font=self.app._fnt(11, True))
        self.txt_fb.tag_configure("hint", foreground=COLOR_MUTED, font=self.app._fnt(9))
        self.txt_fb.configure(state="disabled")
        for w in self.opt_frame.winfo_children():
            w.config(state="disabled")
        self.btn_do.config(text="下一题" if self.idx + 1 < len(self.qs) else "看结果",
                           command=self.next)

    def toggle_explain(self):
        if not self.answered:
            messagebox.showinfo("先作答", "先选答案并提交，再看解析。", parent=self)
            return
        q = self.qs[self.idx]
        self.explain_open = not self.explain_open
        self.txt_fb.configure(state="normal")
        self.txt_fb.delete("1.0", "end")
        ok = self.pick.get() == q["a"]
        head = "✓ 答对了" if ok else f"✗ 答错了，正确答案是 {'ABCD'[q['a']]}"
        self.txt_fb.insert("end", head + "\n\n", ("ok" if ok else "bad"))
        if self.explain_open:
            self.txt_fb.insert("end", "解析：" + (q.get("e") or "见原卷。"))
            if q.get("paper"):
                self.txt_fb.insert("end", f"\n\n—— {q['paper']} 第 {q.get('no', '')} 题")
            self.btn_exp.config(text="收起解析")
        else:
            self.txt_fb.insert("end", "答案与解析已隐藏，点上方「查看解析」展开。", "hint")
            self.btn_exp.config(text="查看解析")
        self.txt_fb.tag_configure("ok", foreground=COLOR_OK, font=self.app._fnt(11, True))
        self.txt_fb.tag_configure("bad", foreground=COLOR_BAD, font=self.app._fnt(11, True))
        self.txt_fb.tag_configure("hint", foreground=COLOR_MUTED, font=self.app._fnt(9))
        self.txt_fb.configure(state="disabled")

    def next(self):
        self.idx += 1
        if self.idx >= len(self.qs):
            self.finish()
        else:
            self.show_q()

    def finish(self):
        total = len(self.qs)
        rate = (self.correct / total * 100) if total else 0
        self._set_text(self.txt_q, [("本轮结束", "stem")])
        for w in self.opt_frame.winfo_children():
            w.destroy()
        self.txt_fb.configure(state="normal")
        self.txt_fb.delete("1.0", "end")
        self.txt_fb.insert("end", f"正确 {self.correct} / {total}　正确率 {rate:.0f}%\n\n"
                                  "答错的题已进错题本，可以去“刷题”页重做。\n"
                                  "分数不是重点，错题在哪一类才是重点。")
        self.txt_fb.configure(state="disabled")
        self.lbl_sub.config(text="结算")
        self.btn_do.config(text="关闭", command=self.destroy)
        self.on_finish(self.correct, total, self.wrongs)


class App:
    def __init__(self, root):
        self.root = root
        self.plan = load_json(PLAN_FILE, None)
        self.quiz = load_json(QUIZ_FILE, None)
        self.hn = load_json(HN_FILE, None)
        self.course = load_json(COURSE_FILE, None)
        self.course_items = {}
        self.video_index = {}
        if self.course:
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
        if not self.plan or not self.quiz:
            messagebox.showerror("缺少文件", "plan.json 或 quiz.json 缺失，请确认与 app.py 在同一目录。")
            root.destroy()
            return

        self.data = load_json(DATA_FILE, {})
        self.data.setdefault("days", {})
        self.data.setdefault("week_checks", {})
        self.data.setdefault("levels", {})
        self.data.setdefault("wrong", [])
        self.data.setdefault("badges", {})
        self.data.setdefault("stats", {"answered": 0, "correct": 0})
        self.data.setdefault("xp", 0)
        self.data.setdefault("courses", {})
        self.data.setdefault("sessions", [])
        self.data.setdefault("notes", {})
        self.data.setdefault("lecture_quiz", {})
        self.data.setdefault("settings", {})
        self.data.setdefault("progress", {})
        self.data.setdefault("combo", 0)
        self.data.setdefault("combo_best", 0)
        self.data.setdefault("chests", {})
        self.data.setdefault("imports", [])
        # 艾宾浩斯复习队列：{q_key: {stage, due, last}} stage 0..4 -> 间隔 1/3/7/15 天
        self.data.setdefault("review", {})
        # 每日按模块统计：{date_iso: {module: {ans, cor}}}
        self.data["stats"].setdefault("daily", {})

        self.meta = load_json(META_FILE, {})
        self.knowledge = load_json(KNOW_FILE, {})
        self.advice = load_json(ADVICE_FILE, {"items": []})
        # OCR 题库：扫描题本解析出的选择题，并入对应模块
        self.ocr_questions = load_json(os.path.join(BASE, "资料", "题库", "ocr_questions.json"), {})
        if self.ocr_questions and isinstance(self.ocr_questions, dict):
            for mod, qs in self.ocr_questions.items():
                if mod in self.quiz["questions"]:
                    self.quiz["questions"][mod].extend(qs)
                    print(f"[OCR] 并入 {mod} 模块 {len(qs)} 题")
        self.notes_cache = load_json(NOTES_CACHE, {})
        self.ui_scale = float(self.data.get("settings", {}).get("ui_scale", 1.0) or 1.0)
        self.ui_scale = max(0.8, min(1.8, self.ui_scale))
        if not isinstance(self.data.get("wrong"), list):
            self.data["wrong"] = []

        # 学习台状态
        self.study_item = None
        self.today_item = None
        self.study_segs = []
        self.study_idx = -1
        self._seg_starts = []
        self.study_last_save = 0
        self.study_job = None
        self.trans_job = None
        self.video_pane = None
        self._study_dirty = False
        self._quick_dirty = False
        self._note_save_at = 0
        self.import_checks = []

        self.start_date = datetime.strptime(self.plan.get("start_date", "2026-11-09"), "%Y-%m-%d").date()
        self.exam_date = datetime.strptime(self.plan.get("exam_date", "2027-03-13"), "%Y-%m-%d").date()
        self.today = date.today()
        self.week_no = max(1, min(len(self.plan["weeks"]), (self.today - self.start_date).days // 7 + 1))
        self.checks = []

        self.timer_left = 0
        self.timer_total = 0
        self.timer_job = None

        # 学习日历 / 打开时长
        self.cal_year = self.today.year
        self.cal_month = self.today.month
        self.session_start = datetime.now()
        self.app_sec = 0
        self.app_written = 0
        self._last_tick = time.time()

        self._build_ui()
        self.refresh_today()
        self.refresh_levels()
        self.refresh_quiz_tab()
        self.refresh_real_tab()
        self.refresh_courses()
        self.refresh_calendar()
        self.refresh_progress()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._app_tick()

    # ================= 基础数据 =================
    def _week_plan(self, n=None):
        return self.plan["weeks"][(n or self.week_no) - 1]

    def _tasks_for_today(self):
        wp = self._week_plan()
        return list(wp["weekend"]) if self.today.weekday() >= 5 else list(wp["daily"])

    def _day_record(self, d=None):
        key = (d or self.today).isoformat()
        rec = self.data["days"].setdefault(key, {"checks": [], "q": "", "acc": "", "note": ""})
        rec.setdefault("checks", [])
        rec.setdefault("focus", 0)
        rec.setdefault("app", 0)
        return rec

    def _is_complete(self, d):
        rec = self.data["days"].get(d.isoformat())
        if not rec or not rec.get("checks"):
            return False
        return all(rec["checks"])

    def _streak(self):
        cur = self.today if self._is_complete(self.today) else self.today - timedelta(days=1)
        n = 0
        while self._is_complete(cur):
            n += 1
            cur -= timedelta(days=1)
        return n

    def _level_state(self, n):
        st = self.data["levels"].setdefault(str(n), {})
        st.setdefault("clear", False)
        st.setdefault("best", 0)
        st.setdefault("lessons", [])
        st.setdefault("notes", {})
        return st

    def _is_unlocked(self, n):
        return n <= 1 or self._level_state(n - 1).get("clear", False)

    def _cleared_count(self):
        return sum(1 for n in range(1, len(self.plan["weeks"]) + 1) if self._level_state(n).get("clear"))

    def _lessons_done(self):
        return sum(1 for v in self.data.get("courses", {}).values() if v.get("done"))

    def _course_of(self, les):
        if not isinstance(les, dict):
            return None
        key = (les.get("subject", ""), les.get("no", 0), les.get("part", ""))
        return (self.course_items.get(key) or
                self.course_items.get((les.get("subject", ""), les.get("no", 0), "")))

    def _video_path(self, item):
        if not (self.course and item):
            return ""
        return os.path.join(self.course["root"], item["video"])

    def _course_done(self, item):
        return bool(item) and bool(self.data["courses"].get(item["video"], {}).get("done"))

    def _set_course_done(self, item, done):
        rec = self.data["courses"].setdefault(item["video"], {})
        rec["done"] = done
        if done:
            rec["ts"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        else:
            rec.pop("ts", None)

    def play_course(self, item):
        path = self._video_path(item)
        if not os.path.exists(path):
            messagebox.showwarning("找不到视频",
                                   f"{path}\n\n可能被移动或改名。用 course_index.json 重新生成索引即可。")
            return
        try:
            os.startfile(path)
        except Exception as e:
            messagebox.showerror("打不开", str(e))

    def open_course_note(self, item):
        if not item.get("notes"):
            messagebox.showinfo("没有笔记", "这一讲没有配套随堂笔记 PDF。")
            return
        path = os.path.join(self.course["root"], item["notes"])
        if os.path.exists(path):
            os.startfile(path)
        else:
            messagebox.showwarning("找不到文件", path)

    def _module_questions(self, mod):
        qs = self.quiz["questions"]
        if mod == "mix":
            pool = []
            for v in qs.values():
                pool.extend(v)
            return pool
        return list(qs.get(mod, []))

    def _pick(self, mod, k=5):
        pool = [dict(q, module=mod) for q in self._module_questions(mod)]
        if len(pool) <= k:
            random.shuffle(pool)
            return pool
        return random.sample(pool, k)

    # ================= XP / 成就 =================
    def _toast(self, text, ms=2400):
        """屏幕底部飘一条奖励提示，纯提示，不阻塞操作。"""
        try:
            if getattr(self, "_toast_lbl", None) is None or not self._toast_lbl.winfo_exists():
                self._toast_lbl = tk.Label(self.root, text="", bg="#1D1D1F", fg="#FFFFFF",
                                           font=FONT_B, padx=20, pady=9)
            self._toast_lbl.config(text=text)
            self._toast_lbl.place(relx=0.5, rely=0.95, anchor="center")
            self._toast_lbl.lift()
            if getattr(self, "_toast_job", None):
                try:
                    self.root.after_cancel(self._toast_job)
                except Exception:
                    pass
            self._toast_job = self.root.after(
                ms, lambda: self._toast_lbl.place_forget() if self._toast_lbl.winfo_exists() else None)
        except Exception:
            pass

    def _rank_up_popup(self, idx):
        need, name = RANKS[idx]
        nxt = RANKS[idx + 1][1] if idx + 1 < len(RANKS) else "已满级"
        try:
            messagebox.showinfo(
                "升级！",
                f"等级提升：Lv.{idx + 1}　{name}\n\n"
                f"当前经验 {self.data.get('xp', 0)} XP\n"
                f"下一目标：{nxt}\n\n"
                "称号已挂在右上角，继续保持。")
        except Exception:
            pass

    def add_xp(self, n, silent=False, reason=""):
        n = int(n)
        if n <= 0:
            return
        old_idx = self.rank()[1]
        self.data["xp"] = self.data.get("xp", 0) + n
        new_idx = self.rank()[1]
        if not silent:
            save_json(DATA_FILE, self.data)
            self.refresh_header()
            tail = f"　{reason}" if reason else ""
            self._toast(f"+{n} XP{tail}")
            if new_idx > old_idx:
                self._rank_up_popup(new_idx)
                self.check_badges()

    def rank(self):
        return rank_of(self.data.get("xp", 0))

    def combo_note(self):
        c = int(self.data.get("combo", 0) or 0)
        return f"连击 x{c}" if c >= 2 else ""

    # ---------- 每日宝箱 ----------
    def open_chest(self):
        key = date.today().isoformat()
        chests = self.data.setdefault("chests", {})
        if key in chests:
            messagebox.showinfo("今日宝箱",
                                f"今天已经开过了：+{chests[key].get('xp', 0)} XP。\n明天再来。")
            return
        rec = self._day_record()
        done = sum(1 for v in getattr(self, "checks", []) if v.get())
        done += sum(1 for _i, v in getattr(self, "import_checks", []) if v.get())
        focus = rec.get("focus", 0)
        if done < 1 and focus < 25:
            messagebox.showinfo("宝箱还没热",
                                "先完成 1 个任务，或专注满 25 分钟，再来开箱。")
            return
        xp = random.choice([40, 60, 80, 100, 120])
        crit = random.random() < 0.18
        if crit:
            xp *= 2
        chests[key] = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M"), "xp": xp}
        self.add_xp(xp, silent=True)
        save_json(DATA_FILE, self.data)
        self.refresh_header()
        self.refresh_progress()
        self.check_badges()
        self._toast(f"宝箱开启 +{xp} XP{'　暴击！' if crit else ''}", 3200)
        messagebox.showinfo(
            "今日宝箱",
            f"{'暴击！双倍奖励　' if crit else ''}+{xp} XP\n\n"
            f"今日已完成 {done} 个任务，专注 {focus} 分钟。\n"
            "坚持到晚上还有明日份的宝箱。")

    # ---------- 导入学习资料 ----------
    def _copy_into_imports(self, src):
        os.makedirs(IMPORT_DIR, exist_ok=True)
        base = os.path.basename(src)
        stem, ext = os.path.splitext(base)
        dst = os.path.join(IMPORT_DIR, base)
        i = 2
        while os.path.exists(dst):
            dst = os.path.join(IMPORT_DIR, f"{stem} ({i}){ext}")
            i += 1
        shutil.copy2(src, dst)
        return dst

    def _parse_material(self, src):
        """识别一份资料：类型、预计学习分钟数、文字预览。不碰界面。"""
        ext = os.path.splitext(src)[1].lower()
        name = os.path.splitext(os.path.basename(src))[0]
        info = {"name": name, "src": src, "ext": ext, "kind": "other",
                "minutes": 20, "preview": "", "note": "", "pages": 0}
        try:
            info["path"] = self._copy_into_imports(src)
        except Exception as e:
            info["path"] = src
            info["note"] = "复制失败：" + str(e)

        if ext in VIDEO_EXT:
            info["kind"] = "video"
            info["minutes"] = 45
            info["note"] = "视频：先用播放器过一遍，再记要点"
        elif ext in PDF_EXT:
            info["kind"] = "pdf"
            info["minutes"] = 30
            try:
                from pypdf import PdfReader
                rd = PdfReader(info["path"])
                pages = len(rd.pages)
                info["pages"] = pages
                info["minutes"] = max(10, min(180, pages * 2))
                txt = ""
                for p in rd.pages[:5]:
                    txt += (p.extract_text() or "") + "\n"
                txt = txt.strip()
                if len(txt) >= 50:
                    info["preview"] = txt[:300]
                else:
                    info["note"] = "扫描版 PDF：暂无文字层，可先用「刷题」页的 OCR 思路识别"
            except ImportError:
                info["note"] = "未安装 pypdf，只安排学习任务，不提取文字"
            except Exception as e:
                info["note"] = "PDF 解析失败：" + str(e)[:60]
        elif ext in DOC_EXT:
            info["kind"] = "word"
            try:
                from docx import Document
                doc = Document(info["path"])
                paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
                txt = "\n".join(paras)
                info["minutes"] = max(10, min(180, len(txt) // 400 + 10))
                info["preview"] = txt[:300]
                info["note"] = f"Word：{len(paras)} 段，约 {len(txt)} 字"
            except ImportError:
                info["note"] = "未安装 python-docx，只安排学习任务"
            except Exception as e:
                info["note"] = "Word 解析失败：" + str(e)[:60]
        elif ext in SHEET_EXT:
            info["kind"] = "excel"
            try:
                from openpyxl import load_workbook
                wb = load_workbook(info["path"], read_only=True, data_only=True)
                names = wb.sheetnames
                rows, txt = 0, []
                for ws in wb.worksheets:
                    for r in ws.iter_rows(min_row=1, max_row=12, values_only=True):
                        rows += 1
                        line = " ".join(str(x) for x in r if x is not None)
                        if line:
                            txt.append(line)
                wb.close()
                info["minutes"] = max(10, min(120, rows // 4 + 10))
                info["preview"] = "\n".join(txt)[:300]
                info["note"] = f"Excel：{len(names)} 个工作表"
            except ImportError:
                info["note"] = "未安装 openpyxl，只安排学习任务"
            except Exception as e:
                info["note"] = "Excel 解析失败：" + str(e)[:60]
        elif ext in IMG_EXT:
            info["kind"] = "image"
            info["minutes"] = 8
            info["note"] = "图片：按题目/笔记页精读一遍"
            try:
                info["preview"] = self._ocr_image(info["path"])[:300]
                if info["preview"]:
                    info["note"] = "图片已 OCR，可直接检索"
            except Exception:
                pass
        else:
            info["note"] = "其他格式，只安排学习任务"
        return info

    @staticmethod
    def _ocr_image(path):
        try:
            import numpy as np
            from rapidocr_onnxruntime import RapidOCR
            from PIL import Image
            img = np.asarray(Image.open(path).convert("RGB"))[:, :, ::-1].copy()
            res, _ = RapidOCR()(img)
            return "\n".join(x[1] for x in (res or []))
        except Exception:
            return ""

    def import_materials(self):
        types = [
            ("学习资料", "*.pdf *.mp4 *.mkv *.avi *.mov *.jpg *.jpeg *.png *.bmp *.webp "
                         "*.docx *.xlsx *.xlsm *.csv"),
            ("PDF", "*.pdf"), ("视频", "*.mp4 *.mkv *.avi *.mov"),
            ("图片", "*.jpg *.jpeg *.png *.bmp *.webp"),
            ("Word", "*.docx"), ("Excel", "*.xlsx *.xlsm *.csv"),
            ("所有文件", "*.*"),
        ]
        paths = filedialog.askopenfilenames(title="选择要导入的学习资料", filetypes=types)
        if not paths:
            return
        self.lbl_import.config(text=f"正在解析 {len(paths)} 个文件…")
        known = {m.get("src") for m in self.data.get("imports", [])}

        def worker():
            recs, skipped = [], 0
            for p in paths:
                if p in known:
                    skipped += 1
                    continue
                try:
                    recs.append(self._parse_material(p))
                except Exception as e:
                    recs.append({"name": os.path.basename(p), "src": p, "path": p,
                                 "kind": "other", "minutes": 15, "preview": "",
                                 "note": "解析失败：" + str(e)[:60]})
            self.root.after(0, lambda: self._finish_import(recs, skipped))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_import(self, recs, skipped=0):
        if not recs:
            self.lbl_import.config(text="没有新文件（已导入过）" if skipped else "未选择文件")
            return
        now = datetime.now()
        imports = self.data.setdefault("imports", [])
        for i, r in enumerate(recs, 1):
            r["id"] = now.strftime("imp%Y%m%d%H%M%S") + f"-{i}"
            r["added"] = now.strftime("%Y-%m-%d %H:%M")
            r["status"] = "pending"
            r["kind_name"] = {"pdf": "PDF", "video": "视频", "image": "图片",
                              "word": "Word", "excel": "Excel"}.get(r["kind"], "资料")
            r["task"] = self._import_task_text(r)
            imports.append(r)
        self._replan_imports(save=False)
        save_json(DATA_FILE, self.data)
        self.refresh_today()
        self.refresh_progress()
        self.check_badges()
        lines = [f"· {r['kind_name']}《{r['name']}》 约 {r['minutes']} 分钟 → "
                 f"{r.get('plan_date', '')} " for r in recs]
        notes = [f"  {r['note']}" for r in recs if r.get("note")]
        self._toast(f"导入 {len(recs)} 份资料，已排进学习计划", 3200)
        messagebox.showinfo(
            "导入完成",
            f"已导入 {len(recs)} 份资料" + (f"，跳过重复 {skipped} 份" if skipped else "") + "。\n\n"
            + "\n".join(lines)
            + ("\n\n说明：\n" + "\n".join(notes) if notes else "")
            + "\n\n任务已按「设置」里每天真实可学时长分配到「今日学习」，可随时重新分配或调整今天时长。")

    @staticmethod
    def _import_task_text(r):
        kind = r.get("kind")
        name = r.get("name", "资料")
        mins = r.get("minutes", 20)
        if kind == "video":
            return f"看完视频《{name}》约 {mins} 分钟，记 3 条要点"
        if kind == "pdf":
            return f"精读《{name}》约 {mins} 分钟，做完随手练"
        if kind == "image":
            return f"过一遍图片资料《{name}》约 {mins} 分钟"
        if kind == "word":
            return f"整理《{name}》要点约 {mins} 分钟"
        if kind == "excel":
            return f"过一遍表格《{name}》约 {mins} 分钟"
        return f"学习《{name}》约 {mins} 分钟"

    def _day_capacity(self, d):
        """某一天真实可用来学导入资料的分钟数：单日调整 > 工作日/周末设置。"""
        st = self.data.get("settings", {}) or {}
        ov = (st.get("time_overrides") or {}).get(d.isoformat())
        if ov:
            return max(10, int(ov))
        if d.weekday() >= 5:
            return max(10, int(st.get("minutes_weekend", 180)))
        return max(10, int(st.get("minutes_weekday", 90)))

    def _replan_imports(self, save=True):
        """把未完成的导入资料，按每一天的真实可学时长往后排。"""
        day = date.today()
        used = 0
        cap = self._day_capacity(day)
        for m in self.data.get("imports", []):
            if m.get("status") == "done":
                continue
            mins = int(m.get("minutes", 20))
            if used and used + mins > cap:
                day += timedelta(days=1)
                used = 0
                cap = self._day_capacity(day)
            m["plan_date"] = day.isoformat()
            used += mins
        if save:
            save_json(DATA_FILE, self.data)
            self.refresh_today()

    def _imports_due(self):
        today = date.today().isoformat()
        out = []
        for m in self.data.get("imports", []):
            if m.get("status") == "done":
                continue
            if (m.get("plan_date") or today) <= today:
                out.append(m)
        out.sort(key=lambda m: (m.get("plan_date", ""), m.get("added", "")))
        return out[:8]

    def _on_import_check(self, mid, var):
        for m in self.data.get("imports", []):
            if m.get("id") == mid:
                m["status"] = "done" if var.get() else "pending"
                if var.get() and not m.get("rewarded"):
                    m["rewarded"] = True
                    self.add_xp(20, silent=True)
                    self.refresh_header()
                    self._toast(f"资料任务完成 +20 XP　{m.get('name', '')}", 2600)
                break
        save_json(DATA_FILE, self.data)
        self.refresh_progress()
        self._refresh_import_summary()
        self._refresh_motiv()

    def open_imported(self, mid):
        for m in self.data.get("imports", []):
            if m.get("id") == mid:
                path = m.get("path", "")
                if os.path.exists(path):
                    try:
                        os.startfile(path)
                    except Exception as e:
                        messagebox.showerror("打不开", str(e))
                else:
                    messagebox.showwarning("文件不在了", path)
                return

    def _refresh_import_summary(self):
        if not hasattr(self, "lbl_import"):
            return
        imports = self.data.get("imports", [])
        pend = [m for m in imports if m.get("status") != "done"]
        due = self._imports_due()
        mins = sum(int(m.get("minutes", 0)) for m in due)
        cap = self._day_capacity(date.today())
        self.lbl_import.config(
            text=f"共 {len(imports)} 份 · 待学 {len(pend)} 份 · 今日 {len(due)} 份约 {mins} 分钟"
                 f"（今日可学 {cap} 分钟）")
        due_rev = self._review_due()
        self.lbl_review.config(
            text=f"今天有 {len(due_rev)} 道题到期复习（队列共 {len(self.data.get('review', {}))} 题在排）")

    def replan_imports(self):
        if not [m for m in self.data.get("imports", []) if m.get("status") != "done"]:
            messagebox.showinfo("没有待学资料", "先导入资料，或所有资料都已完成。")
            return
        self._replan_imports(save=True)
        self._refresh_import_summary()
        self._toast(f"已按每天可学 {self._day_capacity(date.today())} 分钟重新分配", 2400)

    def adjust_today_minutes(self):
        """临时调整今天真实可学时长，立即按新时长重排任务。"""
        cur = self._day_capacity(date.today())
        v = simpledialog.askinteger(
            "调整今天学习时长",
            f"今天真实可用来学习多少分钟？\n（当前 {cur} 分钟，只改今天，明天恢复按设置）",
            initialvalue=cur, minvalue=10, maxvalue=900, parent=self.root)
        if not v:
            return
        st = self.data.setdefault("settings", {})
        st.setdefault("time_overrides", {})[date.today().isoformat()] = int(v)
        self._replan_imports(save=True)
        self._refresh_import_summary()
        self._toast(f"今天按 {int(v)} 分钟重新安排", 2400)

    def show_imports(self):
        imports = self.data.get("imports", [])
        if not imports:
            messagebox.showinfo("还没有导入", "点「＋ 导入文件」，PDF / 视频 / 图片 / Word / Excel 都可以。")
            return
        win = tk.Toplevel(self.root)
        win.title("已导入的学习资料")
        win.geometry("760x520")
        win.configure(bg=COLOR_BG)
        win.transient(self.root)
        tk.Label(win, text="已导入资料 · 双击打开文件", bg="#FBFBFD", fg=COLOR_TEXT,
                 font=FONT_B, anchor="w", padx=16, pady=12).pack(fill="x")
        tk.Frame(win, bg=COLOR_LINE, height=1).pack(fill="x")
        box = tk.Frame(win, bg=COLOR_CARD)
        box.pack(fill="both", expand=True, padx=10, pady=10)
        lb = tk.Listbox(box, font=FONT_S, activestyle="none", bd=0,
                        selectbackground="#DCE6FF", selectforeground="#1D1D1F")
        sb = ttk.Scrollbar(box, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        for m in imports:
            mark = "✓" if m.get("status") == "done" else "○"
            lb.insert("end", f"{mark} {m.get('kind_name', '资料')}《{m.get('name', '')}》"
                             f"　{m.get('plan_date', '')}　{m.get('minutes', 0)} 分钟"
                             + (f"　{m.get('note', '')}" if m.get("note") else ""))

        def on_open(_e=None):
            sel = lb.curselection()
            if sel:
                self.open_imported(imports[sel[0]].get("id"))

        lb.bind("<Double-Button-1>", on_open)
        tk.Label(win, text="双击任意一行可用系统默认程序打开；完成情况在今日任务里勾选。",
                 bg=COLOR_BG, fg=COLOR_MUTED, font=FONT_S).pack(fill="x", padx=12, pady=(0, 8))

    def check_badges(self):
        new = []
        hit = self.data["badges"]
        cleared = self._cleared_count()
        stats = self.data["stats"]
        conds = {
            "clear1": cleared >= 1,
            "clear5": cleared >= 5,
            "base": all(self._level_state(n).get("clear") for n in range(1, 8)),
            "acc50": stats.get("correct", 0) >= 50,
            "acc150": stats.get("correct", 0) >= 150,
            "streak3": self._streak() >= 3,
            "streak7": self._streak() >= 7,
            "wrong0": len(self.data["wrong"]) == 0 and stats.get("answered", 0) >= 20,
            "focus": self._day_record().get("focus", 0) >= 100,
            "lesson20": self._lessons_done() >= 20,
            "real50": stats.get("real", 0) >= 50,
            "combo10": self.data.get("combo_best", 0) >= 10,
            "chest3": len(self.data.get("chests", {})) >= 3,
            "import3": len(self.data.get("imports", [])) >= 3,
        }
        for key, name, desc in BADGES:
            if not hit.get(key) and conds.get(key):
                hit[key] = datetime.now().strftime("%Y-%m-%d %H:%M")
                new.append(f"【{name}】{desc}")
                self.data["xp"] += 50
        if new:
            save_json(DATA_FILE, self.data)
            self.refresh_header()
            messagebox.showinfo("获得成就", "解锁新成就，+50 XP\n\n" + "\n".join(new))
        return new

    # ================= 界面 =================
    def _card(self, parent):
        return tk.Frame(parent, bg=COLOR_CARD, highlightthickness=1,
                        highlightbackground=COLOR_LINE)

    @staticmethod
    def _shade(hex_color, f):
        """把 #RRGGBB 按比例调亮(>1)或调暗(<1)。"""
        try:
            h = hex_color.lstrip("#")
            r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
            r = max(0, min(255, int(r * f)))
            g = max(0, min(255, int(g * f)))
            b = max(0, min(255, int(b * f)))
            return "#%02X%02X%02X" % (r, g, b)
        except Exception:
            return hex_color

    def _btn(self, parent, text, cmd, kind="plain"):
        palette = {
            "primary": (COLOR_MAIN, "white", "#005BB5"),
            "ghost": ("#EEF4FF", COLOR_MAIN, "#DCE8FD"),
            "plain": ("#F2F2F7", "#3A3A3C", "#E4E4EA"),
            "danger": ("#FFEBE9", COLOR_BAD, "#FFD6D2"),
        }
        bg, fg, hover = palette.get(kind, palette["plain"])
        b = tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, font=FONT_S,
                      relief="flat", padx=12, pady=5, cursor="hand2",
                      activebackground=hover, activeforeground=fg, bd=0)
        b.bind("<Enter>", lambda _e: b.configure(bg=hover))
        b.bind("<Leave>", lambda _e: b.configure(bg=bg))
        return b

    def _title(self, parent, text, sub=""):
        tk.Label(parent, text=text, bg=COLOR_CARD, fg="#1D1D1F", font=FONT_B,
                 anchor="w").pack(fill="x", padx=16, pady=(12, 2))
        if sub:
            tk.Label(parent, text=sub, bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S,
                     anchor="w", justify="left", wraplength=1080).pack(
                fill="x", padx=16, pady=(0, 8))

    def _muted(self, parent, text, wrap=1080):
        return tk.Label(parent, text=text, bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S,
                        anchor="w", justify="left", wraplength=wrap)

    def _fnt(self, base, bold=False):
        """按当前缩放返回字体元组。"""
        s = getattr(self, "ui_scale", 1.0)
        spec = ("Microsoft YaHei UI", max(7, int(round(base * s))))
        return spec + (("bold",) if bold else ())

    def _style(self):
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except Exception:
            pass
        s = getattr(self, "ui_scale", 1.0)
        st.configure("Treeview", rowheight=max(22, int(round(27 * s))), font=self._fnt(9),
                     background=COLOR_CARD, fieldbackground=COLOR_CARD, borderwidth=0)
        st.configure("Treeview.Heading", font=self._fnt(9), background="#F5F5F7",
                     foreground="#3A3A3C", relief="flat")
        st.map("Treeview", background=[("selected", "#DCE6FF")],
               foreground=[("selected", "#1D1D1F")])
        st.configure("TNotebook", background=COLOR_BG, borderwidth=0)
        st.configure("TNotebook.Tab", font=self._fnt(9), padding=(int(18 * s), int(8 * s)),
                     background=COLOR_BG, foreground=COLOR_MUTED, borderwidth=0)
        st.map("TNotebook.Tab",
               background=[("selected", COLOR_CARD), ("active", "#ECECF1")],
               foreground=[("selected", COLOR_TEXT)])
        st.configure("TProgressbar", background=COLOR_MAIN, troughcolor="#E9E9EE",
                     bordercolor=COLOR_CARD, lightcolor=COLOR_MAIN, darkcolor=COLOR_MAIN,
                     thickness=max(6, int(8 * s)))
        # 分隔条加宽一点，更好拖
        st.configure("Sash", sashthickness=max(5, int(6 * s)))

    def _scale_fonts(self, widget, factor):
        """把控件树里的字体按基准尺寸等比放大/缩小（每控件只记一次基准）。"""
        try:
            fdesc = widget.cget("font")
        except Exception:
            fdesc = ""
        if fdesc:
            base = getattr(widget, "_font_base", None)
            if base is None:
                try:
                    f = tkfont.Font(root=self.root, font=fdesc)
                    a = f.actual()
                    base = (a.get("family") or "Microsoft YaHei UI",
                            int(a.get("size") or 10),
                            a.get("weight") == "bold",
                            a.get("slant") == "italic")
                    widget._font_base = base
                except Exception:
                    base = None
            if base:
                family, size, bold, italic = base
                neg = size < 0
                new = max(7, int(round(abs(size) * factor)))
                if neg:
                    new = -new
                if bold and italic:
                    spec = (family, new, "bold italic")
                elif bold:
                    spec = (family, new, "bold")
                elif italic:
                    spec = (family, new, "italic")
                else:
                    spec = (family, new)
                try:
                    widget.configure(font=spec)
                except Exception:
                    pass
        for child in widget.winfo_children():
            self._scale_fonts(child, factor)

    def _apply_ui_scale(self, factor=None, save=True):
        if getattr(self, "_applying_scale", False):
            return
        self._applying_scale = True
        try:
            factor = self.ui_scale if factor is None else float(factor)
            factor = max(0.8, min(1.8, factor))
            self.ui_scale = factor
            self._style()
            self._scale_fonts(self.root, factor)
            if hasattr(self, "txt_points") and getattr(self, "study_item", None):
                try:
                    self._refresh_points(self.study_item)
                except Exception:
                    pass
            if hasattr(self, "lbl_scale_val"):
                self.lbl_scale_val.config(text=f"{int(round(factor * 100))}%")
            if hasattr(self, "scale_ui"):
                try:
                    self.scale_ui.set(int(round(factor * 100)))
                except Exception:
                    pass
            if save:
                self.data.setdefault("settings", {})["ui_scale"] = round(factor, 3)
                save_json(DATA_FILE, self.data)
        finally:
            self._applying_scale = False

    def _font_tick(self):
        """把动态创建的控件也纳入缩放。"""
        try:
            self._scale_fonts(self.root, self.ui_scale)
        except Exception:
            pass
        try:
            self.root.after(2500, self._font_tick)
        except Exception:
            pass

    def _build_ui(self):
        self.root.title("考公学习助手 · 河南省考 18 关")
        self.root.geometry("1360x900")
        self.root.minsize(1220, 760)
        self.root.configure(bg=COLOR_BG)
        self._style()

        header = tk.Frame(self.root, bg="#FBFBFD", height=96)
        header.pack(fill="x")
        header.pack_propagate(False)
        left = tk.Frame(header, bg="#FBFBFD")
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text="考公学习助手", bg="#FBFBFD", fg=COLOR_TEXT, font=FONT_T).pack(
            anchor="w", padx=22, pady=(14, 0))
        self.lbl_sub = tk.Label(left, text="", bg="#FBFBFD", fg=COLOR_MUTED, font=FONT_S)
        self.lbl_sub.pack(anchor="w", padx=22, pady=(2, 12))

        right = tk.Frame(header, bg="#FBFBFD")
        right.pack(side="right", padx=22)
        self.lbl_rank = tk.Label(right, text="", bg="#FBFBFD", fg=COLOR_MAIN, font=FONT_B)
        self.lbl_rank.pack(anchor="e")
        self.lbl_xp = tk.Label(right, text="", bg="#FBFBFD", fg=COLOR_MUTED, font=FONT_S)
        self.lbl_xp.pack(anchor="e", pady=(2, 4))
        bar_row = tk.Frame(right, bg="#FBFBFD")
        bar_row.pack(anchor="e")
        self.pb = ttk.Progressbar(bar_row, length=180, maximum=100)
        self.pb.pack(side="left")
        self.btn_resume = tk.Button(bar_row, text="继续上次学习 ▶", command=self.resume_study,
                                    bg=COLOR_MAIN, fg="white", font=FONT_S, relief="flat",
                                    padx=14, pady=4, cursor="hand2", bd=0,
                                    activebackground="#005BB5", activeforeground="white")
        self.btn_resume.pack(side="left", padx=(10, 0))

        tk.Frame(self.root, bg=COLOR_LINE, height=1).pack(fill="x")

        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=14, pady=(10, 12))

        self.tab_today = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_study = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_course = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_levels = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_quiz = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_real = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_notes = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_cal = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_prog = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_route = tk.Frame(self.nb, bg=COLOR_BG)
        self.tab_settings = tk.Frame(self.nb, bg=COLOR_BG)
        for t, name in [(self.tab_today, "  今日学习  "), (self.tab_study, "  学习台  "),
                        (self.tab_course, "  课程库  "), (self.tab_levels, "  闯关地图  "),
                        (self.tab_quiz, "  刷题·错题本  "), (self.tab_real, "  历年真题  "),
                        (self.tab_notes, "  真题笔记  "),
                        (self.tab_cal, "  学习日历  "), (self.tab_prog, "  战绩  "),
                        (self.tab_route, "  学习顺序·建议  "), (self.tab_settings, "  设置  ")]:
            self.nb.add(t, text=name)
        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_change)

        self._build_levels()
        self._build_today()
        self._build_study()
        self._build_real()
        self._build_notes()
        self._build_quiz_tab()
        self._build_courses()
        self._build_calendar()
        self._build_progress()
        self._build_route()
        self._build_settings()
        self.refresh_header()
        self.nb.select(self.tab_today)
        self._apply_ui_scale(self.ui_scale, save=False)
        self._font_tick()
        self.root.after(700, self._maybe_resume_prompt)
        self.root.after(1200, self._maybe_wrong_push)

    def refresh_header(self):
        xp = self.data.get("xp", 0)
        name, idx = self.rank()
        self.lbl_rank.config(text=f"Lv.{idx + 1} {name}")
        combo = self.combo_note()
        if idx + 1 < len(RANKS):
            nxt = RANKS[idx + 1][0]
            pct = (xp - RANKS[idx][0]) / max(1, nxt - RANKS[idx][0]) * 100
            self.lbl_xp.config(
                text=f"{xp} XP{f'　{combo}' if combo else ''}　"
                     f"距「{RANKS[idx+1][1]}」还差 {max(0, nxt - xp)} XP")
        else:
            pct = 100
            self.lbl_xp.config(text=f"{xp} XP{f'　{combo}' if combo else ''}　已满级")
        self.pb["value"] = max(0, min(100, pct))

        days_left = (self.exam_date - date.today()).days
        wp = self._week_plan()
        self.lbl_sub.config(
            text=f"{self.plan.get('exam_name','')}　距笔试 {days_left} 天　｜　"
                 f"第 {self.week_no} 周 {wp['phase']}　｜　已通关 {self._cleared_count()}/18　｜　"
                 f"连续打卡 {self._streak()} 天")

    def _today_progress(self):
        checks = getattr(self, "checks", [])
        imps = getattr(self, "import_checks", [])
        done = sum(1 for v in checks if v.get()) + sum(1 for _i, v in imps if v.get())
        return done, len(checks) + len(imps)

    def _refresh_motiv(self):
        if not hasattr(self, "lbl_motiv"):
            return
        done, total = self._today_progress()
        streak = self._streak()
        days = (self.exam_date - date.today()).days
        quote = QUOTES[date.today().toordinal() % len(QUOTES)]
        if total and done >= total:
            lead = f"今日已全清　·　{quote}"
        elif done == 0:
            lead = f"今日一句：{quote}"
        elif total - done == 1:
            lead = "只差最后 1 项就全清，别把它留到明天。"
        else:
            lead = f"已完成 {done}/{total}，再推进一项，离上岸更近一点。"
        self.lbl_motiv.config(text=lead)
        self.lbl_motiv_goal.config(
            text=f"今日 {done}/{total}　连续 {streak} 天　距笔试 {days} 天")
        self.pb_today["value"] = 100 if not total else done / total * 100

    def _ask_exit(self):
        """退出前给一句鼓励，并留一个“再学 10 分钟”的台阶。"""
        done, total = self._today_progress()
        all_done = bool(total) and done >= total
        streak = self._streak()
        win = tk.Toplevel(self.root)
        win.title("要走了吗")
        win.configure(bg=COLOR_BG)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        w, h = 460, 260
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - w) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - h) // 3)
        win.geometry(f"{w}x{h}+{x}+{y}")
        if all_done:
            head = "今天圆满收工"
            body = (f"今日任务全部完成，连续 {streak} 天。\n"
                    "现在退出是奖励，不是逃避。\n\n明天同一时间，我们继续。")
        else:
            left = max(1, total - done)
            head = "先别急着走"
            body = (f"今天还差 {left} 项就全清，连续 {streak} 天别断在这里。\n"
                    f"{QUOTES[date.today().toordinal() % len(QUOTES)]}")
        tk.Label(win, text=head, bg=COLOR_BG, fg=COLOR_TEXT, font=FONT_T).pack(
            anchor="w", padx=22, pady=(18, 4))
        tk.Label(win, text=body, bg=COLOR_BG, fg=COLOR_MUTED, font=FONT,
                 justify="left", wraplength=400).pack(anchor="w", padx=22)
        row = tk.Frame(win, bg=COLOR_BG)
        row.pack(side="bottom", fill="x", padx=22, pady=16)
        choice = {"v": "exit"}

        def pick(v):
            choice["v"] = v
            win.destroy()

        if all_done:
            self._btn(row, "安心退出", lambda: pick("exit"), "primary").pack(side="right")
            self._btn(row, "再看看", lambda: pick("stay"), "plain").pack(side="right", padx=8)
        else:
            self._btn(row, "再学 10 分钟", lambda: pick("study"), "primary").pack(side="right")
            self._btn(row, "就到这里", lambda: pick("exit"), "plain").pack(side="right", padx=8)
        win.protocol("WM_DELETE_WINDOW", lambda: pick("exit"))
        win.wait_window()
        return choice["v"]

    # ---------- 关卡地图 ----------
    def _build_levels(self):
        wrap = tk.Frame(self.tab_levels, bg=COLOR_BG)
        wrap.pack(fill="both", expand=True, padx=4, pady=4)

        left = self._card(wrap)
        left.pack(side="left", fill="y", padx=(0, 8))
        tk.Label(left, text="18 关 · 每周一关", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B).pack(anchor="w", padx=14, pady=(12, 6))
        self.lb_levels = tk.Listbox(left, width=32, font=FONT, activestyle="none",
                                    selectbackground="#DCE6FF", selectforeground="#1D1D1F",
                                    bd=0, highlightthickness=0, exportselection=False)
        self.lb_levels.pack(fill="both", expand=True, padx=10, pady=(0, 12))
        self.lb_levels.bind("<<ListboxSelect>>", self._on_level_select)

        self.panel = self._card(wrap)
        self.panel.pack(side="left", fill="both", expand=True)
        self._panel_empty()

    def _panel_empty(self):
        for w in self.panel.winfo_children():
            w.destroy()
        tk.Label(self.panel, text="左边选一关开始", bg=COLOR_CARD, fg=COLOR_MUTED,
                 font=FONT).pack(pady=40)

    def refresh_levels(self):
        sel = None
        try:
            cur = self.lb_levels.curselection()
            sel = cur[0] if cur else None
        except Exception:
            pass
        self.lb_levels.delete(0, "end")
        for n, wp in enumerate(self.plan["weeks"], 1):
            st = self._level_state(n)
            mark = "★" if st.get("clear") else ("▶" if self._is_unlocked(n) else "锁")
            mod = self.quiz["levels"][n - 1]["module"]
            modname = self.quiz["modules"].get(mod, {}).get("name", mod)
            self.lb_levels.insert("end", f" {mark}  第{n:02d}关  {modname} · {wp['theme']}")
        if sel is not None and sel < self.lb_levels.size():
            self.lb_levels.selection_set(sel)
        else:
            self.lb_levels.selection_set(self.week_no - 1)
        self._on_level_select(None)

    def _on_level_select(self, _event):
        cur = self.lb_levels.curselection()
        if not cur:
            return
        self.render_level(cur[0] + 1)

    def render_level(self, n):
        for w in self.panel.winfo_children():
            w.destroy()
        wp = self.plan["weeks"][n - 1]
        st = self._level_state(n)
        lv = self.quiz["levels"][n - 1]
        mod = lv["module"]
        modinfo = self.quiz["modules"].get(mod, {})
        unlocked = self._is_unlocked(n)

        top = tk.Frame(self.panel, bg=COLOR_CARD)
        top.pack(fill="x", padx=18, pady=(14, 4))
        tk.Label(top, text=f"第 {n} 关 · {wp['theme']}", bg=COLOR_CARD, fg=COLOR_MAIN,
                 font=("Microsoft YaHei UI", 15, "bold"), anchor="w").pack(side="left")
        state_txt = "已通关 ★" if st.get("clear") else ("可挑战" if unlocked else "未解锁")
        tk.Label(top, text=state_txt, bg=COLOR_CARD,
                 fg=COLOR_OK if st.get("clear") else COLOR_MUTED,
                 font=FONT_B).pack(side="left", padx=12)

        info = (f"主攻模块：{modinfo.get('name', mod)}　｜　阶段：{wp['phase']}　｜　"
                f"通关考最好成绩：{st.get('best', 0)}/5")
        tk.Label(self.panel, text=info, bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S,
                 anchor="w").pack(fill="x", padx=18)
        tk.Label(self.panel, text=f"模块要点：{modinfo.get('tip','')}", bg=COLOR_CARD,
                 fg="#3A3A3C", font=FONT_S, anchor="w", wraplength=900,
                 justify="left").pack(fill="x", padx=18, pady=(4, 10))

        box = tk.Frame(self.panel, bg="#F9F9FB", highlightthickness=1, highlightbackground=COLOR_LINE)
        box.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(box, text="本关课时（点“开始学习”进学习台：视频+字幕+笔记，完成记 30 XP）",
                 bg="#F9F9FB", fg="#1D1D1F", font=FONT_B).pack(anchor="w", padx=14, pady=(10, 6))
        lessons = wp.get("lessons") or lv["lessons"]
        for i, les in enumerate(lessons):
            row = tk.Frame(box, bg="#F9F9FB")
            row.pack(fill="x", padx=14, pady=3)
            item = self._course_of(les)
            if item:
                done = self._course_done(item)
            else:
                done = bool(st["lessons"][i]) if i < len(st["lessons"]) else False
            var = tk.BooleanVar(value=done)
            label = les.get("name") if isinstance(les, dict) else str(les)
            tk.Checkbutton(row, text=f"课时 {i+1}　{label}", variable=var,
                           bg="#F9F9FB", font=FONT, anchor="w", justify="left",
                           wraplength=700, activebackground="#F9F9FB",
                           command=lambda i=i, var=var, item=item, n=n:
                           self._toggle_lesson(n, i, var, item)).pack(side="left")
            if item:
                tk.Button(row, text="开始学习", command=lambda it=item: self.open_study(it),
                          bg="#EEF4FF", fg=COLOR_MAIN, font=FONT_S, relief="flat", padx=10,
                          pady=2, cursor="hand2").pack(side="left", padx=8)
                if item.get("notes"):
                    tk.Button(row, text="笔记", command=lambda it=item: self.open_course_note(it),
                              bg="#F2F2F7", fg="#3A3A3C", font=FONT_S, relief="flat", padx=8,
                              pady=2, cursor="hand2").pack(side="left")
                tk.Button(row, text="自测", command=lambda it=item: self.self_quiz(it),
                          bg="#F2F2F7", fg="#3A3A3C", font=FONT_S, relief="flat", padx=8,
                          pady=2, cursor="hand2").pack(side="left", padx=4)
            else:
                tk.Button(row, text="B站", command=lambda k=les.get("kw", ""):
                          webbrowser.open("https://search.bilibili.com/all?keyword=" + k),
                          bg="#F2F2F7", fg="#3A3A3C", font=FONT_S, relief="flat", padx=8,
                          pady=2, cursor="hand2").pack(side="left")

        tk.Label(self.panel, text="本关节奏（来自 18 周计划）", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=18, pady=(4, 2))
        for i, t in enumerate(wp["daily"], 1):
            tk.Label(self.panel, text=f"工作日 {i}. {t}", bg=COLOR_CARD, fg="#3A3A3C",
                     font=FONT_S, anchor="w", wraplength=900, justify="left").pack(fill="x", padx=24)
        for t in wp["weekend"]:
            tk.Label(self.panel, text=f"周末 · {t}", bg=COLOR_CARD, fg="#3A3A3C", font=FONT_S,
                     anchor="w", wraplength=900, justify="left").pack(fill="x", padx=24, pady=1)
        tk.Label(self.panel, text=f"通关标准：{wp['check']}", bg=COLOR_CARD, fg=COLOR_XP,
                 font=FONT_S, anchor="w", wraplength=900, justify="left").pack(
            fill="x", padx=18, pady=(6, 6))

        bar = tk.Frame(self.panel, bg=COLOR_CARD)
        bar.pack(fill="x", padx=18, pady=(0, 14))
        tk.Button(bar, text="开始通关考（5 题，对 4 题过关）", command=lambda: self.take_exam(n),
                  bg=COLOR_MAIN, fg="white", font=FONT_B, relief="flat", padx=18, pady=7,
                  cursor="hand2", state="normal" if unlocked else "disabled").pack(side="left")
        tk.Button(bar, text="专项刷这模块 10 题", command=lambda: self.free_quiz(mod),
                  bg="#EEF4FF", fg=COLOR_MAIN, font=FONT_S, relief="flat", padx=14,
                  pady=7, cursor="hand2").pack(side="left", padx=8)
        if not unlocked:
            tk.Label(bar, text=f"先通过第 {n-1} 关才能解锁", bg=COLOR_CARD, fg=COLOR_BAD,
                     font=FONT_S).pack(side="left", padx=10)

    def _toggle_lesson(self, n, i, var, item=None):
        now = bool(var.get())
        if item:
            was = self._course_done(item)
            if now == was:
                return
            self._set_course_done(item, now)
            if now:
                self.add_xp(30)
            else:
                self.data["xp"] = max(0, self.data.get("xp", 0) - 30)
        else:
            st = self._level_state(n)
            arr = st["lessons"]
            while len(arr) <= i:
                arr.append(False)
            was = arr[i]
            arr[i] = now
            if now and not was:
                self.add_xp(15)
            elif was and not now:
                self.data["xp"] = max(0, self.data.get("xp", 0) - 15)
        save_json(DATA_FILE, self.data)
        self.refresh_header()
        self.check_badges()
        self.refresh_progress()
        self.refresh_courses()

    def open_video(self, kw, name):
        webbrowser.open("https://search.bilibili.com/all?keyword=" + kw)
        messagebox.showinfo("已在浏览器打开",
                            f"正在搜索：{name}\n\n关键词：{kw}\n\n"
                            "如果你已经下载了整套课程视频，把它们放进“课程库”文件夹，"
                            "就能直接在程序里双击播放，不用再搜。")

    # ---------- 今日学习（三栏仪表盘） ----------
    def _build_today(self):
        wrap = tk.Frame(self.tab_today, bg=COLOR_BG)
        wrap.pack(fill="both", expand=True, padx=4, pady=4)
        for i, wgt in enumerate((3, 4, 3)):
            wrap.grid_columnconfigure(i, weight=wgt, uniform="today")
        wrap.grid_rowconfigure(1, weight=1)

        # 顶部激励条：每日一句 + 今日完成度 + 连续天数
        self.motiv = tk.Frame(wrap, bg=COLOR_SOFT)
        self.motiv.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        self.lbl_motiv = tk.Label(self.motiv, text="", bg=COLOR_SOFT, fg="#0B4A8F",
                                  font=FONT_B, anchor="w", justify="left")
        self.lbl_motiv.pack(side="left", padx=(14, 10), pady=8)
        self.pb_today = ttk.Progressbar(self.motiv, length=130, maximum=100)
        self.pb_today.pack(side="right", padx=(6, 14), pady=8)
        self.lbl_motiv_goal = tk.Label(self.motiv, text="", bg=COLOR_SOFT, fg=COLOR_MUTED,
                                       font=FONT_S, anchor="e")
        self.lbl_motiv_goal.pack(side="right", padx=(10, 0), pady=8)

        # 左栏：任务 / 打卡 / 一句话
        left = tk.Frame(wrap, bg=COLOR_BG)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        card_task = self._card(left)
        card_task.pack(fill="both", expand=True)
        self.lbl_theme = tk.Label(card_task, text="", bg=COLOR_CARD, fg=COLOR_MAIN,
                                  font=FONT_B, anchor="w", justify="left", wraplength=320)
        self.lbl_theme.pack(fill="x", padx=14, pady=(12, 2))
        self.lbl_theme_sub = tk.Label(card_task, text="", bg=COLOR_CARD, fg=COLOR_MUTED,
                                      font=FONT_S, anchor="w", justify="left", wraplength=320)
        self.lbl_theme_sub.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(card_task, text="今日任务（逐条打勾，全完成才算打卡）", bg=COLOR_CARD,
                 fg="#1D1D1F", font=FONT_S, anchor="w").pack(fill="x", padx=14)
        self.task_frame = tk.Frame(card_task, bg=COLOR_CARD)
        self.task_frame.pack(fill="both", expand=True, padx=14, pady=(6, 4))

        crow = tk.Frame(card_task, bg=COLOR_CARD)
        crow.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(crow, text="做题量", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        self.ent_q = tk.Entry(crow, width=6, font=FONT, relief="solid", bd=1)
        self.ent_q.pack(side="left", padx=(4, 14))
        tk.Label(crow, text="正确率%", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        self.ent_acc = tk.Entry(crow, width=6, font=FONT, relief="solid", bd=1)
        self.ent_acc.pack(side="left", padx=(4, 0))

        tk.Label(card_task, text="今天唯一的具体进展（一句话）", bg=COLOR_CARD, fg=COLOR_MUTED,
                 font=FONT_S, anchor="w").pack(fill="x", padx=14, pady=(4, 2))
        self.txt_note = tk.Text(card_task, height=2, font=FONT, relief="solid", bd=1,
                                wrap="word")
        self.txt_note.pack(fill="x", padx=14)
        btns = tk.Frame(card_task, bg=COLOR_CARD)
        btns.pack(fill="x", padx=14, pady=(8, 10))
        self._btn(btns, "保存结算", self.save_today, "primary").pack(side="left")
        self._btn(btns, "全部取消", self.clear_checks, "plain").pack(side="left", padx=6)
        self.lbl_save = tk.Label(btns, text="", bg=COLOR_CARD, fg=COLOR_MAIN, font=FONT_S)
        self.lbl_save.pack(side="left", padx=8)

        # 中栏：今日讲次 + 一键开始 + 计时
        mid = tk.Frame(wrap, bg=COLOR_BG)
        mid.grid(row=1, column=1, sticky="nsew", padx=6)

        self.card_main = self._card(mid)
        self.card_main.pack(fill="x")
        tk.Label(self.card_main, text="今天这一讲", bg=COLOR_CARD, fg=COLOR_MUTED,
                 font=FONT_S, anchor="w").pack(fill="x", padx=16, pady=(12, 0))
        self.lbl_today_lecture = tk.Label(self.card_main, text="", bg=COLOR_CARD, fg="#1D1D1F",
                                          font=("Microsoft YaHei UI", 13, "bold"), anchor="w",
                                          justify="left", wraplength=430)
        self.lbl_today_lecture.pack(fill="x", padx=16, pady=(2, 4))
        self.lbl_today_meta = tk.Label(self.card_main, text="", bg=COLOR_CARD, fg=COLOR_MUTED,
                                       font=FONT_S, anchor="w", justify="left", wraplength=430)
        self.lbl_today_meta.pack(fill="x", padx=16, pady=(0, 8))
        self.lbl_today_points = tk.Label(self.card_main, text="", bg="#F9F9FB", fg="#3A3A3C",
                                         font=FONT_S, anchor="w", justify="left",
                                         wraplength=430, padx=12, pady=10)
        self.lbl_today_points.pack(fill="x", padx=16, pady=(0, 12))
        self.btn_start = tk.Button(self.card_main, text="▶  开始今天的学习",
                                   command=self.start_today_study, bg=COLOR_MAIN, fg="white",
                                   font=("Microsoft YaHei UI", 14, "bold"), relief="flat",
                                   pady=14, cursor="hand2", bd=0,
                                   activebackground="#005BB5", activeforeground="white")
        self.btn_start.pack(fill="x", padx=16)
        brow = tk.Frame(self.card_main, bg=COLOR_CARD)
        brow.pack(fill="x", padx=16, pady=10)
        self._btn(brow, "打开课程库", lambda: self.nb.select(self.tab_course), "ghost").pack(side="left")
        self._btn(brow, "本周关卡", self.goto_current_level, "plain").pack(side="left", padx=6)

        self.card_timer = self._card(mid)
        self.card_timer.pack(fill="x", pady=(8, 0))
        tk.Label(self.card_timer, text="专注计时（开始学习时自动开 50 分钟）", bg=COLOR_CARD,
                 fg="#1D1D1F", font=FONT_S, anchor="w").pack(fill="x", padx=16, pady=(10, 2))
        tr = tk.Frame(self.card_timer, bg=COLOR_CARD)
        tr.pack(fill="x", padx=16, pady=(0, 10))
        self.lbl_timer = tk.Label(tr, text="00:00", bg=COLOR_CARD, fg=COLOR_MAIN, font=FONT_XL)
        self.lbl_timer.pack(side="left", padx=(0, 10))
        for mins in (25, 50):
            self._btn(tr, f"{mins} 分", lambda m=mins: self.timer_set(m), "plain").pack(
                side="left", padx=2)
        self.btn_timer = tk.Button(tr, text="开始", command=self.timer_toggle, bg=COLOR_MAIN,
                                   fg="white", font=FONT_S, relief="flat", padx=12, pady=4,
                                   cursor="hand2", bd=0)
        self.btn_timer.pack(side="left", padx=6)
        self._btn(tr, "重置", self.timer_reset, "plain").pack(side="left")
        self.lbl_focus = tk.Label(tr, text="", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S)
        self.lbl_focus.pack(side="left", padx=10)

        srow = tk.Frame(mid, bg=COLOR_BG)
        srow.pack(fill="x", pady=(8, 0))
        self._btn(srow, "本讲自测 5 题（对 4 过）", lambda: self.self_quiz(), "primary").pack(side="left")
        self._btn(srow, "开今日宝箱", self.open_chest, "ghost").pack(side="left", padx=(8, 0))
        self.lbl_today_quiz = tk.Label(srow, text="", bg=COLOR_BG, fg=COLOR_MUTED, font=FONT_S)
        self.lbl_today_quiz.pack(side="left", padx=10)

        # 导入学习资料
        card_imp = self._card(mid)
        card_imp.pack(fill="x", pady=(8, 0))
        ih = tk.Frame(card_imp, bg=COLOR_CARD)
        ih.pack(fill="x", padx=14, pady=(10, 2))
        tk.Label(ih, text="导入学习资料 · 自动排学习计划", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(side="left")
        self._btn(ih, "＋ 导入文件", self.import_materials, "primary").pack(side="right")
        tk.Label(card_imp, text="支持 PDF / 视频 / 图片 / Word / Excel，导入后按「设置」里每天"
                                "真实可学时长自动分配到今日任务，勾选即得 XP。",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w",
                 justify="left", wraplength=430).pack(fill="x", padx=14)
        self.lbl_import = tk.Label(card_imp, text="尚未导入资料", bg=COLOR_CARD,
                                   fg=COLOR_MAIN, font=FONT_S, anchor="w")
        self.lbl_import.pack(fill="x", padx=14, pady=(2, 2))
        irow = tk.Frame(card_imp, bg=COLOR_CARD)
        irow.pack(fill="x", padx=14, pady=(0, 10))
        self._btn(irow, "查看已导入", self.show_imports, "plain").pack(side="left")
        self._btn(irow, "重新分配计划", self.replan_imports, "plain").pack(side="left", padx=6)
        self._btn(irow, "调整今天时长", self.adjust_today_minutes, "plain").pack(side="left", padx=6)

        # 艾宾浩斯复习队列卡
        card_rev = self._card(mid)
        card_rev.pack(fill="x", pady=(8, 0))
        tk.Label(card_rev, text="🧠 今日复习（艾宾浩斯）", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=14, pady=(10, 2))
        self.lbl_review = tk.Label(card_rev, text="计算中…", bg=COLOR_CARD, fg=COLOR_MAIN,
                                   font=FONT_S, anchor="w")
        self.lbl_review.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(card_rev, text="错题/笔记按 1、3、7、15 天间隔自动回访，答对推进、答错重来，"
                                "4 次全对即毕业。", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S,
                 anchor="w", justify="left", wraplength=560).pack(fill="x", padx=14)
        self._btn(card_rev, "开始今日复习", self.start_review_quiz, "primary").pack(padx=14, pady=(6, 12), anchor="w")

        # 右栏：速记
        right = tk.Frame(wrap, bg=COLOR_BG)
        right.grid(row=1, column=2, sticky="nsew", padx=(6, 0))
        card_quick = self._card(right)
        card_quick.pack(fill="both", expand=True)
        self.lbl_quick_title = tk.Label(card_quick, text="速记 · 边看边记", bg=COLOR_CARD,
                                        fg="#1D1D1F", font=FONT_B, anchor="w")
        self.lbl_quick_title.pack(fill="x", padx=14, pady=(12, 2))
        self.lbl_quick_sub = tk.Label(card_quick, text="自动存到这一讲，30 秒自动保存一次",
                                      bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w")
        self.lbl_quick_sub.pack(fill="x", padx=14, pady=(0, 6))
        self.txt_quick = tk.Text(card_quick, font=FONT, wrap="word", relief="flat",
                                 bg="#FCFCFD", fg="#1D1D1F", padx=10, pady=8,
                                 highlightthickness=1, highlightbackground=COLOR_LINE)
        self.txt_quick.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        self.txt_quick.bind("<KeyRelease>", lambda e: setattr(self, "_quick_dirty", True))
        qrow = tk.Frame(card_quick, bg=COLOR_CARD)
        qrow.pack(fill="x", padx=14, pady=(0, 12))
        self._btn(qrow, "保存速记", self.save_quick_note, "ghost").pack(side="left")
        self._btn(qrow, "去学习台", lambda: self.open_study(self.today_item), "plain").pack(
            side="left", padx=6)
        self.lbl_quick_state = tk.Label(qrow, text="", bg=COLOR_CARD, fg=COLOR_MUTED,
                                        font=FONT_S)
        self.lbl_quick_state.pack(side="left", padx=6)

    def goto_current_level(self):
        self.nb.select(self.tab_levels)
        self.lb_levels.selection_clear(0, "end")
        self.lb_levels.selection_set(self.week_no - 1)
        self.lb_levels.see(self.week_no - 1)
        self.render_level(self.week_no)

    def timer_set(self, m):
        self.timer_reset()
        self.timer_total = m * 60
        self.timer_left = self.timer_total
        self._paint_timer()

    def _paint_timer(self):
        self.lbl_timer.config(text=f"{self.timer_left // 60:02d}:{self.timer_left % 60:02d}")
        rec = self._day_record()
        self.lbl_focus.config(text=f"今日专注 {rec.get('focus', 0)} 分钟　｜　"
                                   f"程序内在线 {rec.get('app', 0)} 分钟")

    def timer_toggle(self):
        if self.timer_left <= 0:
            messagebox.showinfo("先选时长", "先点 25 / 50 / 100 分钟设定一段专注。")
            return
        if self.timer_job:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
            self.btn_timer.config(text="继续")
            return
        self.btn_timer.config(text="暂停")
        self._tick()

    def _tick(self):
        if self.timer_left <= 0:
            self.timer_job = None
            self.btn_timer.config(text="开始")
            mins = max(1, self.timer_total // 60)
            rec = self._day_record()
            rec["focus"] = rec.get("focus", 0) + mins
            save_json(DATA_FILE, self.data)
            self.add_xp(20)
            self._paint_timer()
            self.refresh_progress()
            self.refresh_calendar()
            self.check_badges()
            messagebox.showinfo("专注完成", f"这一段 {mins} 分钟记完了，+20 XP。\n"
                                        f"今日专注累计 {rec['focus']} 分钟。\n\n站起来走两步，再开下一段。")
            return
        self.timer_left -= 1
        self._paint_timer()
        self.timer_job = self.root.after(1000, self._tick)

    def timer_reset(self):
        if self.timer_job:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        self.timer_left = 0
        self.timer_total = 0
        self.btn_timer.config(text="开始")
        self._paint_timer()

    def refresh_today(self):
        wp = self._week_plan()
        self.lbl_theme.config(text=f"第 {wp['w']} 周 · {wp['theme']}")
        self.lbl_theme_sub.config(text=f"本周检验：{wp['check']}")
        self.refresh_header()

        for w in self.task_frame.winfo_children():
            w.destroy()
        self.checks = []
        rec = self._day_record()
        for i, task in enumerate(self._tasks_for_today()):
            var = tk.BooleanVar(value=bool(rec["checks"][i]) if i < len(rec["checks"]) else False)
            self.checks.append(var)
            tk.Checkbutton(self.task_frame, text=f"{i + 1}. {task}", variable=var,
                           bg=COLOR_CARD, font=FONT_S, anchor="w", justify="left",
                           wraplength=300, activebackground=COLOR_CARD,
                           selectcolor=COLOR_CARD, highlightthickness=0, bd=0,
                           activeforeground=COLOR_MAIN, cursor="hand2",
                           command=self._on_task_check).pack(fill="x", pady=3)

        # 导入资料任务（独立保存，不影响原有打卡）
        self.import_checks = []
        due = self._imports_due()
        if due:
            tk.Label(self.task_frame, text="—— 导入资料（勾选 +20 XP） ——", bg=COLOR_CARD,
                     fg=COLOR_MUTED, font=FONT_S, anchor="w").pack(fill="x", pady=(10, 2))
            ic = rec.setdefault("import_checks", {})
            for m in due:
                mid = m.get("id")
                var = tk.BooleanVar(value=bool(ic.get(mid)))
                self.import_checks.append((mid, var))
                row = tk.Frame(self.task_frame, bg=COLOR_CARD)
                row.pack(fill="x", pady=2)
                tk.Checkbutton(row, text=m.get("task", ""), variable=var, bg=COLOR_CARD,
                               font=FONT_S, anchor="w", justify="left", wraplength=270,
                               activebackground=COLOR_CARD, selectcolor=COLOR_CARD,
                               highlightthickness=0, bd=0, activeforeground=COLOR_MAIN,
                               cursor="hand2",
                               command=lambda i=mid, v=var: self._on_import_check(i, v)
                               ).pack(side="left", fill="x", expand=True)
                tk.Button(row, text="打开", command=lambda i=mid: self.open_imported(i),
                          bg="#F2F2F7", fg="#3A3A3C", font=FONT_S, relief="flat",
                          padx=8, pady=1, cursor="hand2", bd=0).pack(side="right")

        self.ent_q.delete(0, "end")
        self.ent_q.insert(0, rec.get("q", ""))
        self.ent_acc.delete(0, "end")
        self.ent_acc.insert(0, rec.get("acc", ""))
        self.txt_note.delete("1.0", "end")
        self.txt_note.insert("1.0", rec.get("note", ""))
        self.lbl_save.config(text="")
        self._paint_timer()
        self._refresh_today_lecture()
        self._refresh_import_summary()
        self._refresh_motiv()

    # ---------- 讲次定位 ----------
    def _all_lectures(self):
        out = []
        for n, wp in enumerate(self.plan["weeks"], 1):
            lessons = wp.get("lessons") or self.quiz["levels"][n - 1]["lessons"]
            for les in lessons:
                out.append((n, self._course_of(les), les))
        return out

    def _current_lecture(self):
        lets = self._all_lectures()
        for n, item, les in lets:
            if item and not self._course_done(item):
                return n, item, les
        for n, item, les in lets:
            if item:
                return n, item, les
        return None, None, None

    def _lecture_name(self, item, les=None):
        if not item:
            return (les or {}).get("name", "")
        part = item.get("part") or ""
        return f"{item.get('subject_name', '')} 第{item.get('no')}讲" + (part if part in ("上", "下") else "")

    def _srt_of(self, item):
        if not item:
            return ""
        try:
            import transcribe as T
            p = T.find_srt(item)
            if p:
                return p
        except Exception:
            pass
        p = os.path.join(TRANSCRIPT_DIR, item.get("subject", ""),
                         f"{item.get('no', 0)}{item.get('part') or ''}.srt")
        return p if os.path.exists(p) else ""

    def _refresh_today_lecture(self):
        n, item, les = self._current_lecture()
        if not item:
            self.lbl_today_lecture.config(text="课程库里还没有讲次")
            self.lbl_today_meta.config(text="")
            self.lbl_today_points.config(text="先在课程库确认视频已索引。")
            return
        title = item.get("title") or (les or {}).get("name", "")
        self.lbl_today_lecture.config(
            text=f"第 {n} 关 · {self._lecture_name(item, les)}\n{title}")
        prog = self.data["progress"].get(item["video"], {})
        bits = [f"{item.get('subject_name', '')}",
                f"{item.get('mins', '?')} 分钟",
                "字幕 ✓" if self._srt_of(item) else "字幕未转写"]
        if prog.get("ms"):
            bits.append("上次看到 " + fmt_ms(prog["ms"]))
        self.lbl_today_meta.config(text="　｜　".join(bits))

        m = self.meta.get(item.get("subject", ""), {})
        lines = []
        if m.get("key"):
            lines.append("重点：" + m["key"])
        if m.get("hard"):
            lines.append("难点：" + m["hard"])
        if m.get("trap"):
            lines.append("易错：" + m["trap"])
        self.lbl_today_points.config(
            text="\n".join(lines) or "本讲暂无摘要，学完可在学习台点「生成要点」。")

        self.today_item = item
        self.lbl_quick_title.config(text="速记 · " + self._lecture_name(item, les))
        self.txt_quick.delete("1.0", "end")
        self.txt_quick.insert("1.0", self.data["notes"].get(item["video"], {}).get("text", ""))
        self._quick_dirty = False
        self.lbl_quick_state.config(text="")
        lq = self.data["lecture_quiz"].get(item["video"])
        self.lbl_today_quiz.config(
            text=f"上次自测最好 {lq.get('best', 0)}/5　已做 {lq.get('tries', 0)} 次" if lq else "还没自测")

    def save_quick_note(self):
        item = self.today_item
        if not item:
            return
        rec = self.data["notes"].setdefault(item["video"], {})
        rec["text"] = self.txt_quick.get("1.0", "end").rstrip()
        rec["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        save_json(DATA_FILE, self.data)
        self._quick_dirty = False
        self.lbl_quick_state.config(text="已保存 " + rec["updated"][-5:])

    def mark_dirty(self):
        self.lbl_save.config(text="有未保存的改动")

    def _on_task_check(self):
        self.mark_dirty()
        self._refresh_motiv()

    def save_today(self):
        rec = self._day_record()
        rec["checks"] = [bool(v.get()) for v in self.checks]
        rec["import_checks"] = {i: bool(v.get()) for i, v in getattr(self, "import_checks", [])}
        rec["q"] = self.ent_q.get().strip()
        rec["acc"] = self.ent_acc.get().strip()
        rec["note"] = self.txt_note.get("1.0", "end").strip()
        rec["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        full = rec["checks"] and all(rec["checks"])
        bonus = 0
        if full and not rec.get("bonus"):
            rec["bonus"] = True
            bonus = 50 + min(self._streak(), 7) * 10
            self.add_xp(bonus, silent=True)
        save_json(DATA_FILE, self.data)
        self.refresh_progress()
        self.refresh_header()
        self.refresh_calendar()
        self.check_badges()
        if full:
            self.lbl_save.config(text=f"已结算 ✓ {len(rec['checks'])}/{len(rec['checks'])}，连续 {self._streak()} 天")
            self._toast(f"今日任务全清 +{bonus} XP　连续 {self._streak()} 天", 3200)
            messagebox.showinfo("结算完成",
                                f"今日任务全部完成，+{bonus} XP。\n"
                                f"连续打卡 {self._streak()} 天。\n\n"
                                "别忘了点「开今日宝箱」领额外奖励。")
        else:
            done = sum(1 for x in rec["checks"] if x)
            self.lbl_save.config(text=f"已保存：{done}/{len(rec['checks'])}，未全部完成不算打卡")

    def clear_checks(self):
        for v in self.checks:
            v.set(False)
        self.mark_dirty()

    # ---------- 学习台（视频 + 字幕 + 笔记） ----------
    def _build_study(self):
        wrap = tk.Frame(self.tab_study, bg=COLOR_BG)
        wrap.pack(fill="both", expand=True, padx=4, pady=4)

        head = self._card(wrap)
        head.pack(fill="x", pady=(0, 6))
        bar = tk.Frame(head, bg=COLOR_CARD)
        bar.pack(fill="x", padx=14, pady=8)
        self.lbl_study_title = tk.Label(
            bar, text="学习台 · 在「今日学习」点“开始今天的学习”进入",
            bg=COLOR_CARD, fg=COLOR_MAIN, font=FONT_B, anchor="w")
        self.lbl_study_title.pack(side="left")
        self.lbl_study_state = tk.Label(bar, text="", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S)
        self.lbl_study_state.pack(side="left", padx=10)
        self._btn(bar, "完成本讲 +30XP", self.finish_lecture, "primary").pack(side="right")
        self._btn(bar, "知识点自检", lambda: self.knowledge_quiz(), "ghost").pack(side="right", padx=6)
        self._btn(bar, "本讲自测", lambda: self.self_quiz(), "ghost").pack(side="right", padx=6)
        self._btn(bar, "生成要点", self.build_study_notes, "plain").pack(side="right", padx=6)
        self._btn(bar, "系统播放器", self.open_study_external, "plain").pack(side="right", padx=6)

        body = ttk.Panedwindow(wrap, orient="horizontal")
        body.pack(fill="both", expand=True)

        lc = tk.Frame(body, bg=COLOR_BG)
        rc = tk.Frame(body, bg=COLOR_BG)
        body.add(lc, weight=6)
        body.add(rc, weight=4)

        lpan = ttk.Panedwindow(lc, orient="vertical")
        lpan.pack(fill="both", expand=True)

        videocard = self._card(lpan)
        lpan.add(videocard, weight=3)
        holder = tk.Frame(videocard, bg="#0b0f14", height=300)
        holder.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        try:
            import player as player_mod
            self.video_pane = player_mod.VideoPane(holder, on_time=self._study_on_time)
            self.video_pane.pack(fill="both", expand=True)
        except Exception as e:
            self.video_pane = None
            tk.Label(holder, text="播放器模块加载失败：" + str(e), bg="#0b0f14",
                     fg="#8E8E93", font=FONT_S).pack(expand=True)

        ctr = tk.Frame(videocard, bg=COLOR_CARD)
        ctr.pack(fill="x", padx=10, pady=(6, 0))
        self._btn(ctr, "播放 / 暂停", self.study_toggle, "primary").pack(side="left")
        self._btn(ctr, "-10s", lambda: self.study_jump(-10000), "plain").pack(side="left", padx=4)
        self._btn(ctr, "+10s", lambda: self.study_jump(10000), "plain").pack(side="left")
        self._btn(ctr, "⛶ 全屏", self.study_fullscreen, "plain").pack(side="left", padx=4)
        for rate in (1.5, 1.25, 1.0, 0.75):
            self._btn(ctr, f"{rate}x", lambda r=rate: self.study_rate(r), "plain").pack(
                side="right", padx=2)

        tl_head = tk.Frame(videocard, bg=COLOR_CARD)
        tl_head.pack(fill="x", padx=10, pady=(8, 0))
        tk.Label(tl_head, text="时间线 · 点击或拖动跳转", bg=COLOR_CARD, fg=COLOR_MUTED,
                 font=FONT_S, anchor="w").pack(side="left")
        self.lbl_vtime = tk.Label(tl_head, text="00:00 / 00:00", bg=COLOR_CARD,
                                  fg=COLOR_MUTED, font=FONT_S)
        self.lbl_vtime.pack(side="right")
        self.timeline = TimeLine(videocard, self._study_seek_ratio,
                                 self._study_preview_ratio)
        self.timeline.pack(fill="x", padx=6, pady=(0, 4))

        self._dock = {}
        self._fs_win = None

        self._dock_add(lpan, "transcript", "同步文稿（双击句子跳到该处）", 1, 4,
                       self._build_transcript_body,
                       self._cap_transcript, self._res_transcript)

        rpan = ttk.Panedwindow(rc, orient="vertical")
        rpan.pack(fill="both", expand=True)

        self._dock_add(rpan, "notes", "我的笔记（自动保存，30 秒一次）", 0, 3,
                       self._build_notes_body,
                       self._cap_notes, self._res_notes)
        self._dock_add(rpan, "points", "本讲要点 / 知识点（带下划线时间可点击跳转）", 1, 2,
                       self._build_points_body,
                       self._cap_points, self._res_points)

    # ---------- 学习台面板：可弹出为浮动小窗（像 PS 面板一样） ----------
    @staticmethod
    def _pane_insert(pane, pos, child, weight):
        try:
            if pos >= len(pane.panes()):
                pane.add(child, weight=weight)
            else:
                pane.insert(pos, child, weight=weight)
        except Exception:
            pane.add(child, weight=weight)

    def _dock_add(self, pane, key, title, pos, weight, body, capture, restore):
        card = self._card(pane)
        pane.add(card, weight=weight)
        self._dock[key] = {"pane": pane, "title": title, "pos": pos, "weight": weight,
                           "card": card, "ph": None, "win": None,
                           "body": body, "capture": capture, "restore": restore}
        self._study_panel_header(card, key, title)
        body(card)

    def _study_panel_header(self, parent, key, title):
        st = self._dock[key]
        bar = tk.Frame(parent, bg=COLOR_CARD)
        bar.pack(fill="x", padx=12, pady=(8, 2))
        tk.Label(bar, text=title, bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_S, anchor="w").pack(side="left")
        if st["win"] is None:
            self._btn(bar, "⇱ 弹出", lambda k=key: self._panel_pop(k),
                      "plain").pack(side="right")
        else:
            self._btn(bar, "⇓ 吸附回去", lambda k=key: self._panel_dock(k),
                      "ghost").pack(side="right")

    def _panel_pop(self, key):
        st = self._dock.get(key)
        if not st or st["win"] is not None:
            return
        content = st["capture"]()
        win = tk.Toplevel(self.root)
        st["win"] = win
        win.title("学习台 · " + st["title"].split("（")[0])
        win.geometry("600x560+100+100")
        win.minsize(380, 300)
        win.configure(bg=COLOR_CARD)
        win.transient(self.root)
        self._study_panel_header(win, key, st["title"])
        st["body"](win)
        st["restore"](content)
        win.protocol("WM_DELETE_WINDOW", lambda k=key: self._panel_dock(k))
        pane = st["pane"]
        try:
            pane.forget(st["card"])
            st["card"].destroy()
        except Exception:
            pass
        ph = tk.Frame(pane, bg="#FAFAFC", highlightthickness=1,
                      highlightbackground=COLOR_LINE)
        tk.Label(ph, text="「%s」已弹出为独立小窗" % st["title"].split("（")[0],
                 bg="#FAFAFC", fg=COLOR_MUTED, font=FONT_S).pack(padx=12, pady=(16, 6))
        tk.Label(ph, text="小窗可以随意拖动、缩放，放到屏幕任何位置；"
                          "关掉小窗或点下面按钮就吸附回来。",
                 bg="#FAFAFC", fg=COLOR_MUTED, font=FONT_S, wraplength=280,
                 justify="center").pack(padx=12)
        self._btn(ph, "吸附回来", lambda k=key: self._panel_dock(k), "ghost").pack(pady=(6, 14))
        st["ph"] = ph
        self._pane_insert(pane, st["pos"], ph, st["weight"])
        st["card"] = None
        win.lift()
        win.focus_set()

    def _panel_dock(self, key):
        st = self._dock.get(key)
        if not st or st["win"] is None:
            return
        content = st["capture"]()
        win = st["win"]
        st["win"] = None
        try:
            win.destroy()
        except Exception:
            pass
        pane = st["pane"]
        if st["ph"] is not None:
            try:
                pane.forget(st["ph"])
                st["ph"].destroy()
            except Exception:
                pass
            st["ph"] = None
        card = self._card(pane)
        st["card"] = card
        self._pane_insert(pane, st["pos"], card, st["weight"])
        self._study_panel_header(card, key, st["title"])
        st["body"](card)
        st["restore"](content)

    def _build_transcript_body(self, parent):
        self.lbl_study_now = tk.Label(
            parent, text="播放时这里显示当前这句，方便边看边记", bg="#F2F7FF",
            fg="#1D1D1F", font=FONT_B, anchor="w", justify="left", padx=10, pady=6,
            wraplength=520)
        self.lbl_study_now.pack(fill="x", padx=12, pady=(0, 4))
        self.lbl_study_now.bind(
            "<Configure>",
            lambda e: self.lbl_study_now.config(wraplength=max(200, e.width - 24)))
        tbox = tk.Frame(parent, bg=COLOR_CARD)
        tbox.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        self.lb_study = tk.Listbox(tbox, font=FONT_S, activestyle="none", bd=0,
                                   highlightthickness=0, exportselection=False,
                                   selectbackground="#DCE6FF", selectforeground="#1D1D1F",
                                   bg="#FCFCFD")
        tsb = ttk.Scrollbar(tbox, command=self.lb_study.yview)
        self.lb_study.configure(yscrollcommand=tsb.set)
        tsb.pack(side="right", fill="y")
        self.lb_study.pack(side="left", fill="both", expand=True)
        self.lb_study.bind("<Double-1>", self._study_jump_seg)

    def _build_notes_body(self, parent):
        self.txt_study_note = tk.Text(parent, font=FONT, wrap="word", relief="flat",
                                      bg="#FCFCFD", fg="#1D1D1F", padx=8, pady=6,
                                      highlightthickness=1, highlightbackground=COLOR_LINE)
        self.txt_study_note.pack(fill="both", expand=True, padx=12)
        self.txt_study_note.bind("<KeyRelease>", lambda e: setattr(self, "_study_dirty", True))
        nrow = tk.Frame(parent, bg=COLOR_CARD)
        nrow.pack(fill="x", padx=12, pady=8)
        self._btn(nrow, "保存笔记", lambda: self.save_study_note(False), "ghost").pack(side="left")
        self._btn(nrow, "记下当前句", self.note_current_seg, "plain").pack(side="left", padx=6)
        self._btn(nrow, "转写本讲", self.transcribe_lecture, "plain").pack(side="left", padx=6)
        self.lbl_trans = tk.Label(nrow, text="", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S)
        self.lbl_trans.pack(side="left", padx=6)

    def _build_points_body(self, parent):
        kbox = tk.Frame(parent, bg=COLOR_CARD)
        kbox.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        self.txt_points = tk.Text(kbox, height=9, font=FONT_S, wrap="word", relief="flat",
                                  bg="#F9F9FB", fg="#3A3A3C", padx=8, pady=6,
                                  cursor="arrow")
        ksb = ttk.Scrollbar(kbox, command=self.txt_points.yview)
        self.txt_points.configure(yscrollcommand=ksb.set)
        ksb.pack(side="right", fill="y")
        self.txt_points.pack(side="left", fill="both", expand=True)
        self.txt_points.configure(state="disabled")
        self.txt_points.bind("<Button-1>", self._points_click)
        self.txt_points.bind("<Motion>", self._points_hover)

    # ---------- 面板内容快照 / 恢复（弹出与吸附时保住内容） ----------
    def _cap_transcript(self):
        if not hasattr(self, "lb_study"):
            return None
        return {"items": list(self.lb_study.get(0, "end")),
                "sel": list(self.lb_study.curselection()),
                "now": self.lbl_study_now.cget("text")}

    def _res_transcript(self, c):
        if not c:
            return
        self.lb_study.delete(0, "end")
        for it in c["items"]:
            self.lb_study.insert("end", it)
        for i in c["sel"]:
            self.lb_study.selection_set(i)
        if c["sel"]:
            self.lb_study.see(c["sel"][0])
        self.lbl_study_now.config(text=c["now"])

    def _cap_notes(self):
        return {"text": self.txt_study_note.get("1.0", "end-1c"),
                "trans": self.lbl_trans.cget("text")}

    def _res_notes(self, c):
        if not c:
            return
        self.txt_study_note.delete("1.0", "end")
        self.txt_study_note.insert("1.0", c["text"])
        self.lbl_trans.config(text=c["trans"])

    def _cap_points(self):
        src = self.txt_points
        snap = {"content": src.get("1.0", "end-1c"), "tags": []}
        for tag in src.tag_names():
            cfg = {}
            for opt, val in src.tag_configure(tag).items():
                cfg[opt] = val[4] if isinstance(val, (tuple, list)) and len(val) == 5 else val
            snap["tags"].append((tag, cfg, [str(i) for i in src.tag_ranges(tag)]))
        return snap

    def _res_points(self, snap):
        if not snap:
            return
        dst = self.txt_points
        dst.configure(state="normal")
        dst.delete("1.0", "end")
        dst.insert("1.0", snap["content"])
        for tag, cfg, ranges in snap["tags"]:
            try:
                dst.tag_configure(tag, **cfg)
                if ranges:
                    dst.tag_add(tag, *ranges)
            except Exception:
                pass
        dst.configure(state="disabled")

    # ---------- 视频全屏 ----------
    def study_fullscreen(self):
        if not (self.video_pane and self.video_pane.available):
            messagebox.showinfo("播放器不可用", "内嵌播放器没准备好时用不了全屏，"
                                            "可以点「系统播放器」看。")
            return
        if getattr(self, "_fs_win", None):
            return
        win = tk.Toplevel(self.root)
        self._fs_win = win
        win.configure(bg="#000000")
        win.attributes("-fullscreen", True)
        frame = tk.Frame(win, bg="#000000")
        frame.pack(fill="both", expand=True)
        hint = tk.Label(win, text="双击画面或按 Esc 退出全屏", bg="#000000",
                        fg="#8E8E93", font=FONT_S)
        hint.place(relx=0.5, rely=0.05, anchor="center")

        def hide_hint():
            try:
                hint.destroy()
            except Exception:
                pass
        win.after(2600, hide_hint)
        frame.update_idletasks()
        try:
            self.video_pane.player.set_hwnd(frame.winfo_id())
        except Exception:
            pass

        def exit_fs(_e=None):
            if getattr(self, "_fs_win", None) is None:
                return
            self._fs_win = None
            try:
                win.destroy()
            except Exception:
                pass
            if self.video_pane and self.video_pane.available:
                self.video_pane._fit()

        frame.bind("<Double-1>", exit_fs)
        win.bind("<Escape>", exit_fs)
        win.protocol("WM_DELETE_WINDOW", exit_fs)
        win.focus_set()

    def start_today_study(self):
        n, item, les = self._current_lecture()
        if not item:
            messagebox.showinfo("没有讲次", "课程库里还没有可学习的讲次。")
            return
        self.open_study(item)
        if self.timer_left <= 0 and not self.timer_job:
            self.timer_set(50)
        if not self.timer_job and self.timer_left > 0:
            self.timer_toggle()

    def resume_study(self):
        prog = self.data.get("progress", {})
        if prog:
            vid = max(prog.items(), key=lambda kv: kv[1].get("updated", ""))[0]
            item = self.video_index.get(vid)
            if item:
                self.open_study(item)
                return
        self.start_today_study()

    def _resume_info(self):
        """上次/今天学到一半的内容；没有可续的返回 None。"""
        r = (self.data.get("settings", {}) or {}).get("resume") or {}
        vid = r.get("video")
        if not vid:
            return None
        item = self.video_index.get(vid)
        if not item:
            return None
        ms = int(r.get("ms", 0) or 0)
        if ms < 60000:
            return None
        done, total = self._today_progress()
        if r.get("date") == self.today.isoformat():
            head = "今天的学习还没结束"
            line = f"今天学到 {fmt_ms(ms)}，任务已完成 {done}/{total}。"
        else:
            head = "接着上次的进度，不跳过"
            line = f"上次（{r.get('date', '')} {r.get('time', '')}）学到 {fmt_ms(ms)}，中途离开了。"
        return {"item": item, "ms": ms, "head": head, "line": line}

    def _maybe_resume_prompt(self):
        info = self._resume_info()
        if not info:
            return
        win = tk.Toplevel(self.root)
        win.title("继续学习")
        win.configure(bg=COLOR_CARD)
        win.transient(self.root)
        win.resizable(False, False)
        tk.Label(win, text=info["head"], bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w", justify="left").pack(fill="x", padx=22, pady=(18, 4))
        tk.Label(win, text=f"《{info['item'].get('title', '')}》\n{info['line']}",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w",
                 justify="left").pack(fill="x", padx=22)
        row = tk.Frame(win, bg=COLOR_CARD)
        row.pack(fill="x", padx=22, pady=(14, 18))

        def go():
            win.destroy()
            self.open_study(info["item"])

        def later():
            win.destroy()

        self._btn(row, "▶ 从这里继续学", go, "primary").pack(side="left")
        self._btn(row, "先看看别的", later, "plain").pack(side="left", padx=8)
        win.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{max(0, x)}+{max(0, y)}")

    def open_study(self, item, autoplay=True):
        if not item:
            item = self.study_item
        if not item:
            messagebox.showinfo("先选一讲", "在「今日学习」或「课程库」里选一讲。")
            return
        self.save_study_note(True)
        self.study_item = item
        self.nb.select(self.tab_study)
        self.lbl_study_title.config(
            text=f"{self._lecture_name(item)} · {item.get('title', '')}")
        path = self._video_path(item)
        prog = self.data["progress"].get(item["video"], {})
        start = int(prog.get("ms", 0)) if prog else 0
        if self.video_pane and self.video_pane.available:
            self.video_pane.load(path, start)
            self.lbl_study_state.config(text="已续播 " + fmt_ms(start) if start else "从头播放")
        else:
            self.lbl_study_state.config(text="VLC 不可用，点「系统播放器」先看")
        srt = self._load_study_srt(item)
        self.txt_study_note.delete("1.0", "end")
        self.txt_study_note.insert("1.0", self.data["notes"].get(item["video"], {}).get("text", ""))
        self._study_dirty = False
        self._refresh_points(item)
        if srt:
            self.lbl_study_state.config(text=f"字幕 {len(self.study_segs)} 句　｜　" +
                                             self.lbl_study_state.cget("text"))

    def _load_study_srt(self, item):
        self.study_segs = []
        self.study_idx = -1
        self._seg_starts = []
        self.lb_study.delete(0, "end")
        p = self._srt_of(item)
        if not p:
            self.lbl_study_now.config(text="这一讲还没有字幕，点右下「转写本讲」生成")
            return ""
        self.study_segs = load_srt(p)
        self._seg_starts = [int(s["start"] * 1000) for s in self.study_segs]
        for s in self.study_segs:
            self.lb_study.insert("end", f"[{fmt_ms(s['start'] * 1000)}] {s['text']}")
        self.lbl_study_now.config(text="播放时这里显示当前这句，方便边看边记")
        return p

    def _study_on_time(self, ms, dur):
        self.lbl_vtime.config(text=f"{fmt_ms(ms)} / {fmt_ms(dur)}")
        if dur > 0:
            self.timeline.set_ratio(ms / dur)
        if self.study_segs:
            idx = bisect.bisect_right(self._seg_starts, ms + 400) - 1
            if idx != self.study_idx and idx >= 0:
                self.study_idx = idx
                self.lb_study.selection_clear(0, "end")
                self.lb_study.selection_set(idx)
                self.lb_study.see(idx)
                self.lb_study.activate(idx)
                self.lbl_study_now.config(text=self.study_segs[idx]["text"])
        now = time.time()
        if self.study_item and now - self.study_last_save >= 15:
            self.study_last_save = now
            rec = self.data["progress"].setdefault(self.study_item["video"], {})
            rec["ms"] = int(ms)
            rec["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            self._save_resume_point(int(ms))
            save_json(DATA_FILE, self.data)

    def _save_resume_point(self, ms=None):
        """记下「今天学到哪」，中途退出下次打开接着学，不跳过。"""
        if not self.study_item:
            return
        if ms is None:
            ms = self.video_pane.position_ms() if self.video_pane else 0
        self.data.setdefault("settings", {})["resume"] = {
            "video": self.study_item["video"],
            "ms": int(ms or 0),
            "date": self.today.isoformat(),
            "time": datetime.now().strftime("%H:%M"),
        }

    def _study_preview_ratio(self, ratio):
        if self.video_pane:
            dur = self.video_pane.duration()
            if dur > 0:
                self.lbl_vtime.config(text=f"{fmt_ms(dur * ratio)} / {fmt_ms(dur)}")

    def _study_seek_ratio(self, ratio):
        if self.video_pane:
            dur = self.video_pane.duration()
            if dur > 0:
                self.video_pane.seek_ms(int(dur * ratio))
                self.lbl_vtime.config(text=f"{fmt_ms(dur * ratio)} / {fmt_ms(dur)}")
        self._jump_to_ms(int(self.video_pane.duration() * ratio) if self.video_pane else 0,
                         mark=False)

    def _jump_to_ms(self, ms, mark=True):
        """跳到指定毫秒，并同步字幕高亮（要点/知识点时间戳共用）。"""
        if self.video_pane and self.video_pane.available and mark:
            self.video_pane.seek_ms(int(ms))
        dur = self.video_pane.duration() if self.video_pane else 0
        if dur > 0:
            self.timeline.set_ratio(ms / dur)
        if self.study_segs:
            idx = bisect.bisect_right(self._seg_starts, ms + 400) - 1
            if idx >= 0:
                self.study_idx = idx
                self.lb_study.selection_clear(0, "end")
                self.lb_study.selection_set(idx)
                self.lb_study.see(idx)
                self.lb_study.activate(idx)
                self.lbl_study_now.config(text=self.study_segs[idx]["text"])
        self.lbl_study_state.config(text="已跳到 " + fmt_ms(ms))

    def _study_jump_seg(self, _e=None):
        sel = self.lb_study.curselection()
        if not sel:
            return
        seg = self.study_segs[sel[0]]
        self._jump_to_ms(int(seg["start"] * 1000))

    def study_toggle(self):
        if self.video_pane:
            self.video_pane.toggle()

    def study_jump(self, delta):
        if self.video_pane:
            self.video_pane.seek_ms(self.video_pane.position_ms() + delta)

    def study_rate(self, rate):
        if self.video_pane:
            self.video_pane.set_rate(rate)
            self.lbl_study_state.config(text=f"倍速 {rate}x")

    def note_current_seg(self):
        """把当前字幕这句按时间戳追加到笔记，边看边记。"""
        if not self.study_segs or not (0 <= self.study_idx < len(self.study_segs)):
            messagebox.showinfo("没有当前句", "先播放一下，等字幕走到某一句再点。")
            return
        seg = self.study_segs[self.study_idx]
        line = f"[{fmt_ms(seg['start'] * 1000)}] {seg['text']}"
        cur = self.txt_study_note.get("1.0", "end").rstrip()
        self.txt_study_note.delete("1.0", "end")
        self.txt_study_note.insert("1.0", (cur + "\n" if cur else "") + line)
        self.txt_study_note.see("end")
        self._study_dirty = True
        self.save_study_note(True)
        self.lbl_study_state.config(text="已把当前句记到笔记")

    def save_study_note(self, silent=False):
        item = self.study_item
        if not item or not hasattr(self, "txt_study_note"):
            return
        text = self.txt_study_note.get("1.0", "end").rstrip()
        rec = self.data["notes"].setdefault(item["video"], {})
        if rec.get("text") != text:
            rec["text"] = text
            rec["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            save_json(DATA_FILE, self.data)
        self._study_dirty = False
        if not silent:
            messagebox.showinfo("已保存", "笔记已保存到这一讲。")
        if not getattr(self, "_quick_dirty", False):
            self.txt_quick.delete("1.0", "end")
            self.txt_quick.insert("1.0", text)

    @staticmethod
    def _ts_to_ms(t):
        parts = str(t or "").strip().split(":")
        try:
            nums = [int(x) for x in parts]
        except Exception:
            return None
        if len(nums) == 2:
            return (nums[0] * 60 + nums[1]) * 1000
        if len(nums) == 3:
            return (nums[0] * 3600 + nums[1] * 60 + nums[2]) * 1000
        return None

    def _title_tokens(self, text):
        parts = re.findall(r"[\u4e00-\u9fa5]{2,}", text or "")
        stop = {"基础", "专项", "训练", "综合", "概述", "讲解", "第一讲", "第二讲"}
        return [p for p in parts if p not in stop][:8]

    def _match_points(self, item):
        if not item or not self.knowledge:
            return []
        mod = self.SUBJ_MODULE.get(item.get("subject", ""), "mix")
        pool = list(self.knowledge.get(mod) or []) + list(self.knowledge.get("mix") or [])
        title = (item.get("title") or "") + " " + (item.get("subject_name") or "")
        blob = ""
        if self.study_segs and self.study_item and \
                self.study_item.get("video") == item.get("video"):
            if getattr(self, "_point_blob_video", None) != item.get("video"):
                self._point_blob = " ".join(s.get("text", "") for s in self.study_segs)
                self._point_blob_video = item.get("video")
            blob = self._point_blob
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

    def _find_ts_for_point(self, point):
        for seg in self.study_segs:
            text = seg.get("text", "")
            if any(tag in text for tag in point.get("tags", [])):
                return int(seg.get("start", 0) * 1000)
        return None

    def _real_questions_for(self, item, points, limit=80):
        if not self.hn:
            return []
        mod = self.SUBJ_MODULE.get(item.get("subject", ""), "mix")
        all_qs = self.hn.get("questions", [])
        qs = [q for q in all_qs if q.get("module") == mod]
        if mod == "mix" or not qs:
            qs = list(all_qs)
        title = item.get("title") or ""
        tags = set()
        for p in points:
            tags.update(p.get("tags", []))
        toks = self._title_tokens(title)

        def score(q):
            blob = (q.get("q", "") + " " + q.get("type", "") + " " + q.get("paper", ""))
            s = sum(3 for tag in tags if tag in blob)
            s += sum(1 for tk in toks if tk in blob)
            return s

        ranked = sorted(qs, key=score, reverse=True)
        hit = [q for q in ranked if score(q) > 0]
        return (hit or ranked)[:limit]

    def knowledge_quiz(self, item=None):
        item = item or self.study_item
        if not item:
            messagebox.showinfo("先选一讲", "先进入某一讲再自检。")
            return
        points = self._match_points(item)
        pool = self._real_questions_for(item, points)
        mod = self.SUBJ_MODULE.get(item.get("subject", ""), "mix")
        if len(pool) < 5:
            seen = {q.get("q") for q in pool}
            for q in self._module_questions(mod):
                if q.get("q") not in seen:
                    pool.append(q)
        if not pool:
            messagebox.showinfo("题库为空", "题库里没有可用的题目。")
            return
        qs = [dict(q) for q in random.sample(pool, min(5, len(pool)))]
        title = f"知识点自检 · {self._lecture_name(item)}"
        QuizWindow(self.root, self, qs, title,
                   lambda c, t, w: self._on_lecture_quiz(item, c, t), source="知识点自检")

    def _points_index_at(self, e):
        try:
            return self.txt_points.index("@%d,%d" % (e.x, e.y))
        except Exception:
            return None

    def _points_click(self, e):
        idx = self._points_index_at(e)
        if not idx:
            return
        for tag in self.txt_points.tag_names(idx):
            if tag.startswith("jump"):
                ms = getattr(self, "_ts_ms", {}).get(tag)
                if ms is not None:
                    self._jump_to_ms(ms)
                return

    def _points_hover(self, e):
        idx = self._points_index_at(e)
        hit = bool(idx) and any(t.startswith("jump")
                               for t in self.txt_points.tag_names(idx))
        self.txt_points.config(cursor="hand2" if hit else "arrow")

    def _refresh_points(self, item):
        txt = self.txt_points
        txt.configure(state="normal")
        txt.delete("1.0", "end")
        txt.tag_configure("h", foreground=COLOR_MAIN, font=self._fnt(9, True),
                          spacing1=8, spacing3=2)
        txt.tag_configure("ts", foreground="#0071E3", underline=True)
        txt.tag_configure("hint", foreground=COLOR_MUTED)
        counter = [0]
        self._ts_ms = {}

        def add(s, tag=None):
            txt.insert("end", s, tag or ())

        def add_time(label, ms):
            tag = "jump%d" % counter[0]
            counter[0] += 1
            self._ts_ms[tag] = ms
            txt.insert("end", label, ("ts", tag))

        def add_item(x):
            add("· ")
            ms = self._ts_to_ms(x.get("t"))
            if ms is None:
                add(str(x.get("t", "")))
            else:
                add_time(str(x.get("t")), ms)
            add("  " + x.get("text", "") + "\n")

        data = self.notes_cache.get(item["video"])
        if data:
            add("【提纲】\n", "h")
            for x in data.get("outline", []):
                add_item(x)
            add("\n【重点】\n", "h")
            for x in data.get("keypoints", []):
                add_item(x)
            add("\n【难点 / 易错】\n", "h")
            for x in data.get("difficulties", []):
                add_item(x)
            if data.get("formulas"):
                add("\n【公式 / 口诀】\n", "h")
                for x in data["formulas"]:
                    add_item(x)
        else:
            m = self.meta.get(item.get("subject", ""), {})
            if m:
                add("【本讲重点】\n", "h")
                add((m.get("key", "") or "") + "\n")
                add("【本讲难点】\n", "h")
                add((m.get("hard", "") or "") + "\n")
                add("【常见坑】\n", "h")
                add((m.get("trap", "") or "") + "\n")
                add(f"【建议用时】{m.get('minutes', '')} 分钟　【验收】{m.get('check', '')}\n")
                add("\n（这是科目级摘要；转写本讲后可生成逐句要点）\n", "hint")
            else:
                add("暂无要点。先点「转写本讲」，再点「生成要点」。")

        points = self._match_points(item)
        if points:
            add("\n【本讲知识点 · 真题匹配】\n", "h")
            for p in points:
                add("· " + p.get("name", ""))
                ms = self._find_ts_for_point(p)
                if ms is not None:
                    add("  ")
                    add_time(fmt_ms(ms), ms)
                add("：" + (p.get("brief", "") or "") + "\n")
                if p.get("trap"):
                    add("    易错：" + p["trap"] + "\n", "hint")
            add("点顶部「知识点自检」用匹配到的真题 / 专项题考一考。\n", "hint")

        txt.configure(state="disabled")

    def build_study_notes(self):
        item = self.study_item
        if not item:
            messagebox.showinfo("先选一讲", "先进入某一讲。")
            return
        if not self._srt_of(item):
            messagebox.showinfo("还没有字幕", "先点「转写本讲」生成字幕，再生成要点。")
            return
        try:
            import notes_build
            idx = load_json(os.path.join(TRANSCRIPT_DIR, "index.json"), {})
            res = notes_build.build_for_item(item, self.meta, idx)
        except Exception as e:
            messagebox.showerror("生成失败", str(e))
            return
        if not res:
            messagebox.showinfo("没有内容", "字幕解析为空，检查转写结果。")
            return
        self.notes_cache[item["video"]] = res
        save_json(NOTES_CACHE, self.notes_cache)
        self._refresh_points(item)
        self.lbl_study_state.config(text="要点已生成（" + res.get("by", "rule") + "）")

    def open_study_external(self):
        if self.study_item:
            self.play_course(self.study_item)

    def finish_lecture(self):
        item = self.study_item
        if not item:
            messagebox.showinfo("先选一讲", "先进入某一讲。")
            return
        self.save_study_note(True)
        # 本讲学完，清掉断点续学指针，不再提示续学
        r = self.data.get("settings", {}).get("resume")
        if r and r.get("video") == item.get("video"):
            self.data["settings"].pop("resume", None)
        if not self._course_done(item):
            self._set_course_done(item, True)
            self.add_xp(30)
            save_json(DATA_FILE, self.data)
            self.refresh_header()
            self.refresh_levels()
            self.refresh_courses()
            self.refresh_progress()
            self.check_badges()
        self.lbl_study_state.config(text="本讲已完成 ✓　+30 XP")
        if messagebox.askyesno("完成本讲", "已记 30 XP。\n\n现在做本讲自测 5 题吗？（对 4 题算过关）"):
            self.self_quiz(item)

    # ---------- 本讲自测 ----------
    SUBJ_MODULE = {"zl": "zl", "zl_ss": "zl", "pd_lj": "pd", "pd_tt": "pd",
                   "pd_dy": "pd", "pd_lb": "pd", "yy_pd": "yy", "yy_ljtk": "yy",
                   "sl": "sl", "sztl": "sl", "mind": "mix"}

    def self_quiz(self, item=None):
        item = item or self.study_item
        if not item:
            messagebox.showinfo("先选一讲", "先进入某一讲再自测。")
            return
        mod = self.SUBJ_MODULE.get(item.get("subject", ""), "mix")
        pool = self._module_questions(mod)
        if len(pool) < 5 and mod != "mix":
            pool = pool + self._module_questions("mix")
        if not pool:
            messagebox.showinfo("题库为空", "题库里没有可用题目。")
            return
        qs = random.sample(pool, min(5, len(pool)))
        qs = [dict(q, module=q.get("module", mod)) for q in qs]
        title = f"本讲自测 · {self._lecture_name(item)}"
        QuizWindow(self.root, self, qs, title,
                   lambda c, t, w: self._on_lecture_quiz(item, c, t), source="本讲自测")

    def _on_lecture_quiz(self, item, correct, total):
        rec = self.data["lecture_quiz"].setdefault(item["video"], {"best": 0, "tries": 0})
        rec["best"] = max(rec.get("best", 0), correct)
        rec["tries"] = rec.get("tries", 0) + 1
        rec["ts"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        passed = correct >= 4
        if passed and not rec.get("passed"):
            rec["passed"] = True
            self.add_xp(30, silent=True, reason="本讲自测过关")
        save_json(DATA_FILE, self.data)
        self.refresh_header()
        self.refresh_progress()
        self.refresh_quiz_tab()
        self.check_badges()
        self._refresh_today_lecture()
        tail = "过关 ✓ +30 XP" if passed else "没过 4 题线，回看本讲难点再来"
        self._toast(f"本讲自测 {correct}/{total}　{tail}", 3000)
        messagebox.showinfo("本讲自测", f"{correct}/{total}　{tail}\n"
                                    f"当前连击 x{self.data.get('combo', 0)}")

    # ---------- 转写本讲 ----------
    def transcribe_lecture(self):
        item = self.study_item
        if not item:
            messagebox.showinfo("先选一讲", "先进入某一讲。")
            return
        if self.trans_job:
            messagebox.showinfo("正在转写", "已有一个转写任务在跑，等它结束。")
            return
        existed = bool(self._srt_of(item))
        if existed:
            if not messagebox.askyesno("已有字幕", "这一讲已经有字幕了，重新转写会覆盖，继续？"):
                return
        key = f"{item.get('subject')}:{item.get('no')}{item.get('part') or ''}"
        py = PY_EXE
        cmd = [py, os.path.join(BASE, "transcribe.py"), "--lecture", key]
        if existed:
            cmd.append("--overwrite")
        try:
            proc = subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True,
                                    encoding="utf-8", errors="replace",
                                    creationflags=0x08000000)
        except Exception as e:
            messagebox.showerror("启动失败", str(e))
            return
        self.trans_proc = proc
        self.trans_job = True
        self.lbl_trans.config(text="转写中 0%")

        def worker():
            for line in proc.stdout:
                line = line.strip()
                if line.startswith("[PROGRESS]"):
                    parts = line.split(" ", 2)
                    pct = parts[1] if len(parts) > 1 else "0"
                    note = parts[2] if len(parts) > 2 else ""
                    self.root.after(0, lambda p=pct, n=note: self.lbl_trans.config(
                        text=f"转写中 {p}% {n}"))
                elif line.startswith("[ERROR]"):
                    self.root.after(0, lambda m=line: self.lbl_trans.config(text=m[:80]))
            proc.wait()

            def done():
                self.trans_job = False
                ok = self._srt_of(item)
                self.lbl_trans.config(text="转写完成 ✓" if ok else "转写失败，看控制台提示")
                if ok:
                    self._load_study_srt(item)
                    self.build_study_notes()
                    self._refresh_today_lecture()
            self.root.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    # ---------- 历年真题 ----------
    def _build_real(self):
        top = self._card(self.tab_real)
        top.pack(fill="x", padx=6, pady=(4, 8))
        tk.Label(top, text="河南省考 · 历年行测真题", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(12, 4))
        self.lbl_real_src = tk.Label(top, text="", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S,
                                     anchor="w", justify="left", wraplength=1120)
        self.lbl_real_src.pack(fill="x", padx=16)

        row = tk.Frame(top, bg=COLOR_CARD)
        row.pack(fill="x", padx=16, pady=(10, 4))
        tk.Label(row, text="年份", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        self.cb_year = ttk.Combobox(row, width=10, state="readonly",
                                    values=["全部"] + [str(y) for y in range(2026, 2020, -1)])
        self.cb_year.set("全部")
        self.cb_year.pack(side="left", padx=(6, 20))
        self.cb_year.bind("<<ComboboxSelected>>", lambda e: self.refresh_real_tab())

        tk.Label(row, text="题量", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        self.cb_count = ttk.Combobox(row, width=8, state="readonly",
                                     values=["10 题", "20 题", "30 题"])
        self.cb_count.set("10 题")
        self.cb_count.pack(side="left", padx=(6, 0))

        mods = tk.Frame(top, bg=COLOR_CARD)
        mods.pack(fill="x", padx=16, pady=(6, 12))
        for key in ("cs", "yy", "sl", "pd", "zl", "zz"):
            info = self.quiz["modules"].get(key, {})
            tk.Button(mods, text=info.get("name", key), command=lambda k=key: self.start_real(k),
                      bg="#EEF4FF", fg=COLOR_MAIN, font=FONT_S, relief="flat", padx=12,
                      pady=5, cursor="hand2").pack(side="left", padx=3)
        tk.Button(mods, text="整卷随机（30 题）", command=lambda: self.start_real("mix"),
                  bg=COLOR_MAIN, fg="white", font=FONT_S, relief="flat", padx=14,
                  pady=5, cursor="hand2").pack(side="left", padx=12)

        card = self._card(self.tab_real)
        card.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        tk.Label(card, text="题库分布（图片题已剔除，只保留纯文字可作答的题）", bg=COLOR_CARD,
                 fg="#1D1D1F", font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(12, 6))
        cols = ("年份", "政治理论", "常识判断", "言语理解", "数量关系", "判断推理", "资料分析", "小计")
        self.tree_real = ttk.Treeview(card, columns=cols, show="headings", height=8)
        widths = (70, 90, 90, 90, 90, 90, 90, 70)
        for c, w in zip(cols, widths):
            self.tree_real.heading(c, text=c)
            self.tree_real.column(c, width=w, anchor="center")
        self.tree_real.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        note = tk.Label(card, text="提示：资料分析题原始材料多含图表图片，纯文本程序无法呈现，"
                                   "所以只保留了文字材料题；图表材料请用 ERRRC/xingcezhenti 原仓库看。",
                        bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w",
                        wraplength=1100, justify="left")
        note.pack(fill="x", padx=16, pady=(0, 12))

    def refresh_real_tab(self):
        if not self.hn:
            self.lbl_real_src.config(text="未找到 quiz_hn.json，真题模块暂不可用。")
            return
        qs = self.hn["questions"]
        self.lbl_real_src.config(
            text=f"来源：{self.hn.get('source','')}　｜　已导入 {len(qs)} 道可作答真题　｜　"
                 f"当前筛选：{self.cb_year.get()} 年")
        for r in self.tree_real.get_children():
            self.tree_real.delete(r)
        keys = ["zz", "cs", "yy", "sl", "pd", "zl"]
        years = sorted({q["year"] for q in qs}, reverse=True)
        for y in years:
            row = [y]
            sub = 0
            for k in keys:
                c = sum(1 for q in qs if q["year"] == y and q["module"] == k)
                row.append(c)
                sub += c
            row.append(sub)
            self.tree_real.insert("", "end", values=row)
        row = ["合计"]
        for k in keys:
            row.append(sum(1 for q in qs if q["module"] == k))
        row.append(len(qs))
        self.tree_real.insert("", "end", values=row)

    def start_real(self, mod):
        if not self.hn:
            messagebox.showinfo("没有真题", "缺少 quiz_hn.json。")
            return
        qs = self.hn["questions"]
        year = self.cb_year.get()
        if year != "全部":
            qs = [q for q in qs if q["year"] == year]
        if mod != "mix":
            qs = [q for q in qs if q["module"] == mod]
        if not qs:
            messagebox.showinfo("没有题目", "当前筛选条件下没有可作答的题，换个年份或模块。")
            return
        n = int(self.cb_count.get().split()[0])
        n = min(n, len(qs))
        picked = random.sample(qs, n)
        modname = "整卷随机" if mod == "mix" else self.quiz["modules"].get(mod, {}).get("name", mod)
        title = f"{modname} · 真题 {n} 题（{year}）"
        QuizWindow(self.root, self, picked, title, self._on_free_finish, source="历年真题")

    # ---------- 真题笔记（ERRRC/kaogongzhentizhengliu） ----------
    def _build_notes(self):
        top = self._card(self.tab_notes)
        top.pack(fill="x", padx=6, pady=(4, 8))
        tk.Label(top, text="真题笔记库 · 逐题精析", bg=COLOR_CARD, fg=COLOR_TEXT,
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(12, 2))
        tk.Label(top, text="每题都带推理链、最快解法、易错点和母题抽象，"
                           "适合做完题后复盘，也适合考前扫一遍思路。",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w").pack(
            fill="x", padx=16)
        self.lbl_notes_src = tk.Label(top, text="正在加载笔记索引…", bg=COLOR_CARD,
                                      fg=COLOR_MUTED, font=FONT_S, anchor="w",
                                      justify="left", wraplength=1120)
        self.lbl_notes_src.pack(fill="x", padx=16)

        row = tk.Frame(top, bg=COLOR_CARD)
        row.pack(fill="x", padx=16, pady=(8, 12))
        self.ent_note = tk.Entry(row, font=FONT_S, width=26, relief="flat",
                                 bg="#F2F2F7", fg=COLOR_TEXT, insertbackground=COLOR_TEXT)
        self.ent_note.pack(side="left", ipady=4, padx=(0, 10))
        self.ent_note.bind("<Return>", lambda e: self.refresh_notes())

        tk.Label(row, text="类型", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        self.cb_note_kind = ttk.Combobox(row, width=6, state="readonly",
                                         values=["全部", "真题", "考点", "材料"])
        self.cb_note_kind.set("全部")
        self.cb_note_kind.pack(side="left", padx=(4, 10))
        self.cb_note_kind.bind("<<ComboboxSelected>>", lambda e: self.refresh_notes())

        tk.Label(row, text="模块", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        self.cb_note_mod = ttk.Combobox(row, width=10, state="readonly", values=["全部"])
        self.cb_note_mod.set("全部")
        self.cb_note_mod.pack(side="left", padx=(4, 10))
        self.cb_note_mod.bind("<<ComboboxSelected>>", lambda e: self.refresh_notes())

        tk.Label(row, text="年份", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        self.cb_note_year = ttk.Combobox(row, width=8, state="readonly", values=["全部"])
        self.cb_note_year.set("全部")
        self.cb_note_year.pack(side="left", padx=(4, 10))
        self.cb_note_year.bind("<<ComboboxSelected>>", lambda e: self.refresh_notes())

        self._btn(row, "搜索", self.refresh_notes, "primary").pack(side="left")
        self._btn(row, "随机一题", self.random_note, "ghost").pack(side="left", padx=6)

        body = tk.Frame(self.tab_notes, bg=COLOR_BG)
        body.pack(fill="both", expand=True, padx=6, pady=(0, 8))

        left = self._card(body)
        left.pack(side="left", fill="y")
        self.lbl_note_count = tk.Label(left, text="", bg=COLOR_CARD, fg=COLOR_MUTED,
                                       font=FONT_S, anchor="w")
        self.lbl_note_count.pack(fill="x", padx=12, pady=(10, 4))
        lw = tk.Frame(left, bg=COLOR_CARD)
        lw.pack(fill="both", expand=True, padx=(10, 4), pady=(0, 10))
        sb = ttk.Scrollbar(lw)
        sb.pack(side="right", fill="y")
        self.lb_notes = tk.Listbox(lw, width=40, font=FONT_S, bg=COLOR_CARD,
                                   fg=COLOR_TEXT2, relief="flat", bd=0,
                                   highlightthickness=0, activestyle="none",
                                   selectbackground="#DCE6FF", selectforeground=COLOR_TEXT,
                                   yscrollcommand=sb.set)
        self.lb_notes.pack(side="left", fill="both", expand=True)
        sb.config(command=self.lb_notes.yview)
        self.lb_notes.bind("<<ListboxSelect>>", self._on_note_select)

        right = self._card(body)
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        rw = tk.Frame(right, bg=COLOR_CARD)
        rw.pack(fill="both", expand=True, padx=(6, 0), pady=6)
        tsb = ttk.Scrollbar(rw)
        tsb.pack(side="right", fill="y")
        self.txt_note_doc = tk.Text(rw, wrap="word", font=FONT, bg=COLOR_CARD, fg=COLOR_TEXT,
                                relief="flat", bd=0, highlightthickness=0, padx=16, pady=10,
                                spacing1=2, spacing3=5, state="disabled",
                                yscrollcommand=tsb.set)
        self.txt_note_doc.pack(side="left", fill="both", expand=True)
        tsb.config(command=self.txt_note_doc.yview)
        self.txt_note_doc.tag_configure("h1", font=self._fnt(15, True), foreground=COLOR_TEXT,
                                    spacing1=6, spacing3=8)
        self.txt_note_doc.tag_configure("h2", font=self._fnt(11, True), foreground=COLOR_MAIN,
                                    spacing1=10, spacing3=4)
        self.txt_note_doc.tag_configure("meta", font=FONT_S, foreground=COLOR_MUTED)
        self.txt_note_doc.tag_configure("body", lmargin1=2, lmargin2=2)
        self.txt_note_doc.tag_configure("ok", foreground=COLOR_OK, font=self._fnt(10, True))
        self.txt_note_doc.tag_configure("warn", foreground=COLOR_BAD)
        self.txt_note_doc.tag_configure("soft", background=COLOR_SOFT, lmargin1=10, lmargin2=10)
        self._note_imgs = []
        self._note_view = []
        self.note_items = []
        self.note_lib = None
        self._notes_loaded = False

    def _load_notes(self):
        if getattr(self, "_notes_loaded", False):
            return
        self._notes_loaded = True
        try:
            import note_lib
            self.note_lib = note_lib
            idx = note_lib.load_index()
        except Exception as e:
            self.note_lib = None
            idx = None
            self.lbl_notes_src.config(text="笔记库加载失败：%s" % e)
            return
        if not idx or not idx.get("items"):
            self.lbl_notes_src.config(
                text="尚未安装真题笔记库。把 ERRRC/kaogongzhentizhengliu 解压到 "
                     "资料/真题笔记/，再运行 python note_lib.py 生成 索引.json 即可。")
            self.lbl_note_count.config(text="0 条")
            return
        self.note_items = idx.get("items", [])
        years = sorted({str(it.get("year", "")) for it in self.note_items
                        if it.get("year")}, reverse=True)
        mods = sorted({it.get("module", "") for it in self.note_items if it.get("module")})
        self.cb_note_year.config(values=["全部"] + years)
        self.cb_note_mod.config(values=["全部"] + mods)
        self.lbl_notes_src.config(
            text="来源：ERRRC/kaogongzhentizhengliu　｜　共 %d 条笔记（索引生成于 %s）"
                 "　｜　可按关键词 / 模块 / 年份筛选" %
                 (len(self.note_items), idx.get("built", "")))
        self.refresh_notes()

    def refresh_notes(self):
        if not self.note_items:
            return
        kw = self.ent_note.get().strip().lower()
        kind = self.cb_note_kind.get()
        mod = self.cb_note_mod.get()
        year = self.cb_note_year.get()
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
        self.lb_notes.delete(0, "end")
        for it in view:
            head = it.get("kind", "")
            tag = " ".join(x for x in (str(it.get("year", "")), it.get("region", ""),
                                       it.get("module", "")) if x)
            title = it.get("title", "")
            if len(title) > 22:
                title = title[:22] + "…"
            self.lb_notes.insert("end", "%s｜%s｜%s" % (head, tag, title))
        if total > len(view):
            self.lbl_note_count.config(text="命中 %d 条，显示前 %d 条" % (total, len(view)))
        else:
            self.lbl_note_count.config(text="命中 %d 条" % total)
        if view:
            self.lb_notes.selection_set(0)
            self._on_note_select()
        else:
            self._render_note(None)

    def random_note(self):
        pool = self._note_view or self.note_items
        if not pool:
            return
        it = random.choice(pool)
        if it in self._note_view:
            i = self._note_view.index(it)
            self.lb_notes.selection_clear(0, "end")
            self.lb_notes.selection_set(i)
            self.lb_notes.see(i)
        self._render_note_item(it)

    def _on_note_select(self, _e=None):
        sel = self.lb_notes.curselection()
        if not sel:
            return
        i = sel[0]
        if i >= len(self._note_view):
            return
        self._render_note_item(self._note_view[i])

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
        t = self.txt_note_doc
        t.config(state="normal")
        t.delete("1.0", "end")
        self._note_imgs = []
        if not d:
            t.insert("end", "\n\n没有匹配的笔记，试试换个关键词。", "meta")
            t.config(state="disabled")
            return

        def put(text, tag="body"):
            if text:
                t.insert("end", text + "\n", tag)

        put(d.get("title", ""), "h1")
        meta = "　".join(x for x in (
            ("【%s】" % it.get("kind", "")) if it else "",
            str(d.get("year", "")), d.get("region", ""), d.get("paper", ""),
            "考点：" + d.get("topic", "") if d.get("topic") else "") if x)
        put(meta, "meta")

        q = d.get("question", "")
        if q:
            put("题干", "h2")
            put(q)
        opts = d.get("options", [])
        if opts:
            put("选项", "h2")
            for o in opts:
                t.insert("end", "%s. %s%s\n" % (o["k"], o["t"], "　✅" if o.get("ok") else ""),
                         "ok" if o.get("ok") else "body")
        if d.get("answer"):
            put("正确答案：" + d["answer"], "ok")

        for key, label in (("reasoning", "推理链"), ("fast", "最快解法"),
                           ("traps", "易错点"), ("abstract", "母题抽象"),
                           ("analysis", "官方解析")):
            val = d.get(key, "")
            if val:
                put(label, "h2")
                put(val)

        imgs = d.get("images", [])[:8]
        if imgs:
            put("题图", "h2")
            self._insert_note_images(imgs)

        if not any(d.get(k) for k in ("question", "reasoning", "fast", "analysis")):
            put("（这篇笔记正文较短，下面是原文内容）", "meta")
            put(d.get("body", "")[:4000])

        t.config(state="disabled")
        t.yview_moveto(0)

    def _insert_note_images(self, rels):
        try:
            from PIL import Image, ImageTk
        except Exception:
            return
        root = self.note_lib.LIB_DIR if self.note_lib else ""
        maxw = int(680 * getattr(self, "ui_scale", 1.0))
        for rel in rels:
            full = os.path.join(root, rel.replace("/", os.sep))
            if not os.path.exists(full):
                continue
            try:
                im = Image.open(full).convert("RGB")
                if im.width > maxw:
                    im = im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)
                ph = ImageTk.PhotoImage(im)
            except Exception:
                continue
            self._note_imgs.append(ph)
            self.txt_note_doc.image_create("end", image=ph, padx=2, pady=4)
            self.txt_note_doc.insert("end", "\n")

    # ---------- 刷题 / 错题本 ----------
    def _build_quiz_tab(self):
        top = self._card(self.tab_quiz)
        top.pack(fill="x", padx=6, pady=(4, 8))
        tk.Label(top, text="专项刷题（讲练用的小题库）", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(12, 6))
        row = tk.Frame(top, bg=COLOR_CARD)
        row.pack(fill="x", padx=16, pady=(0, 12))
        for key, info in self.quiz["modules"].items():
            if key == "mix":
                continue
            tk.Button(row, text=info["name"], command=lambda k=key: self.free_quiz(k),
                      bg="#F2F2F7", fg="#3A3A3C", font=FONT_S, relief="flat", padx=12,
                      pady=5, cursor="hand2").pack(side="left", padx=3)
        tk.Button(row, text="随机 10 题", command=lambda: self.free_quiz("mix"),
                  bg=COLOR_MAIN, fg="white", font=FONT_S, relief="flat", padx=14,
                  pady=5, cursor="hand2").pack(side="left", padx=12)
        ocr_n = sum(len(v) for v in (self.ocr_questions or {}).values())
        tk.Button(row, text=f"OCR 题库（{ocr_n}）", command=self.free_quiz_ocr,
                  bg="#EEF4FF", fg=COLOR_MAIN, font=FONT_S, relief="flat", padx=14,
                  pady=5, cursor="hand2").pack(side="left", padx=4)

        self.lbl_qstat = tk.Label(top, text="", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S,
                                  anchor="w")
        self.lbl_qstat.pack(fill="x", padx=16, pady=(0, 10))

        table = self._card(self.tab_quiz)
        table.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        head = tk.Frame(table, bg=COLOR_CARD)
        head.pack(fill="x", padx=16, pady=(12, 4))
        tk.Label(head, text="错题本", bg=COLOR_CARD, fg="#1D1D1F", font=FONT_B).pack(side="left")
        tk.Button(head, text="重做错题", command=self.review_wrong, bg=COLOR_MAIN, fg="white",
                  font=FONT_S, relief="flat", padx=12, pady=4,
                  cursor="hand2").pack(side="left", padx=12)
        tk.Button(head, text="艾宾浩斯复习", command=self.start_review_quiz, bg=COLOR_MAIN,
                  fg="white", font=FONT_S, relief="flat", padx=12, pady=4,
                  cursor="hand2").pack(side="left", padx=4)
        tk.Button(head, text="掌握度热力图", command=self.show_heatmap, bg="#F2F2F7",
                  fg="#3A3A3C", font=FONT_S, relief="flat", padx=12, pady=4,
                  cursor="hand2").pack(side="left", padx=4)
        tk.Button(head, text="看真题精析", command=self.wrong_link_notes, bg="#F2F2F7",
                  fg="#3A3A3C", font=FONT_S, relief="flat", padx=12, pady=4,
                  cursor="hand2").pack(side="left", padx=4)
        tk.Button(head, text="清空错题本", command=self.clear_wrong, bg="#E5E5EA", fg="#3A3A3C",
                  font=FONT_S, relief="flat", padx=12, pady=4,
                  cursor="hand2").pack(side="left")
        tk.Label(head, text="（双击错题可联动真题笔记库精析）", bg=COLOR_CARD,
                 fg=COLOR_MUTED, font=FONT_S).pack(side="left", padx=10)

        cols = ("模块", "题目", "正确答案")
        self.tree_wrong = ttk.Treeview(table, columns=cols, show="headings", height=12)
        for c, w in zip(cols, (110, 820, 80)):
            self.tree_wrong.heading(c, text=c)
            self.tree_wrong.column(c, width=w, anchor="w")
        self.tree_wrong.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        self.tree_wrong.bind("<Double-1>", self.wrong_link_notes)

    def refresh_quiz_tab(self):
        st = self.data["stats"]
        ans, cor = st.get("answered", 0), st.get("correct", 0)
        rate = (cor / ans * 100) if ans else 0
        self.lbl_qstat.config(
            text=f"累计作答 {ans} 题　答对 {cor} 题　正确率 {rate:.0f}%　｜　"
                 f"真题 {st.get('real', 0)} 题　｜　错题本 {len(self.data['wrong'])} 题　｜　"
                 f"专项题库 {sum(len(v) for v in self.quiz['questions'].values())} 题")
        for r in self.tree_wrong.get_children():
            self.tree_wrong.delete(r)
        for w in self.data["wrong"]:
            modname = self.quiz["modules"].get(w.get("module", ""), {}).get("name", "综合")
            q = w["q"]
            self.tree_wrong.insert("", "end", values=(
                modname, q[:70] + ("…" if len(q) > 70 else ""), "ABCD"[w["a"]]))

    # 艾宾浩斯复习间隔（天）：错第1次排1天，再次错/过3天，再过7天、15天
    EB_INTERVALS = (1, 3, 7, 15)

    def _eb_key(self, q):
        """复习队列用的唯一键：优先题号/来源，退化到题干。"""
        if q.get("paper") and q.get("no"):
            return f"{q['paper']}#{q['no']}"
        if q.get("q"):
            return "Q:" + q["q"][:30]
        return f"{id(q)}"

    def _schedule_review(self, q, correct=False):
        """把这道题排入艾宾浩斯复习队列。答对推进阶段，答错重置到第 1 阶段。"""
        key = self._eb_key(q)
        today = date.today()
        rv = self.data["review"]
        cur = rv.get(key)
        if correct:
            if not cur:
                return  # 没在队列里的不用排
            stage = cur.get("stage", 0) + 1
            if stage >= len(self.EB_INTERVALS):
                rv.pop(key, None)  # 4 次都答对，毕业移出队列
                return
            due = today + timedelta(days=self.EB_INTERVALS[stage])
            rv[key] = {"stage": stage, "due": due.isoformat(),
                       "last": today.isoformat(), "q": q.get("q", ""),
                       "o": q.get("o", []), "a": q.get("a", 0),
                       "e": q.get("e", ""), "module": q.get("module", "")}
        else:
            due = today + timedelta(days=self.EB_INTERVALS[0])
            rv[key] = {"stage": 0, "due": due.isoformat(),
                       "last": today.isoformat(), "q": q.get("q", ""),
                       "o": q.get("o", []), "a": q.get("a", 0),
                       "e": q.get("e", ""), "module": q.get("module", "")}

    def _review_due(self, today=None):
        """今天到期的复习题（含之前欠下的）。"""
        today = today or date.today().isoformat()
        due = []
        for key, r in self.data.get("review", {}).items():
            if r.get("due", today) <= today:
                due.append(dict(r, _key=key))
        random.shuffle(due)
        return due

    def _record_daily_module(self, q, ok):
        """每天每模块的答题统计，供掌握度热力图用。"""
        mod = q.get("module", "") or "mix"
        daily = self.data["stats"].setdefault("daily", {})
        day = daily.setdefault(date.today().isoformat(), {})
        rec = day.setdefault(mod, {"ans": 0, "cor": 0})
        rec["ans"] += 1
        if ok:
            rec["cor"] += 1

    def record_answer(self, q, ok):
        wrong = self.data["wrong"]
        key = q["q"]
        self._record_daily_module(q, ok)
        self._schedule_review(q, correct=ok)
        if ok:
            self.data["wrong"] = [w for w in wrong if w["q"] != key]
            combo = int(self.data.get("combo", 0) or 0) + 1
            self.data["combo"] = combo
            if combo > int(self.data.get("combo_best", 0) or 0):
                self.data["combo_best"] = combo
            if combo >= 2:
                self.add_xp(min(combo, 10) * 2, silent=True, reason=f"连击 x{combo}")
        else:
            self.data["combo"] = 0
            exist = [w for w in wrong if w["q"] == key]
            if exist:
                exist[0]["n"] = exist[0].get("n", 1) + 1
            else:
                wrong.append({"module": q.get("module", ""), "q": q["q"], "o": q["o"],
                              "a": q["a"], "e": q.get("e", ""), "n": 1,
                              "material": q.get("material", ""),
                              "paper": q.get("paper", ""),
                              "ts": datetime.now().strftime("%Y-%m-%d %H:%M")})

    def free_quiz_ocr(self):
        pool = []
        for qs in (self.ocr_questions or {}).values():
            pool.extend(dict(q, source=q.get("source", "OCR")) for q in qs)
        if not pool:
            messagebox.showinfo("OCR 题库为空", "还没有 OCR 解析出的题目。")
            return
        qs = random.sample(pool, min(10, len(pool)))
        QuizWindow(self.root, self, qs, "OCR 题库 · 10 题（答案来自解析篇）",
                   self._on_free_finish, source="OCR题库")

    def free_quiz(self, mod):
        if mod == "mix":
            qs, title = self._pick("mix", 10), "随机 10 题"
        else:
            qs = self._pick(mod, 10)
            title = self.quiz["modules"].get(mod, {}).get("name", mod) + " · 专项 10 题"
        if not qs:
            messagebox.showinfo("题库为空", "这个模块还没有题目。")
            return
        QuizWindow(self.root, self, qs, title, self._on_free_finish, source="专项练习")

    def _on_free_finish(self, correct, total, wrongs):
        save_json(DATA_FILE, self.data)
        self.refresh_quiz_tab()
        self.refresh_real_tab()
        self.refresh_header()
        self.refresh_calendar()
        self.check_badges()
        best = int(self.data.get("combo_best", 0) or 0)
        self._toast(f"本轮答对 {correct}/{total}　历史最高连击 x{best}", 3000)

    def review_wrong(self):
        ws = self.data["wrong"]
        if not ws:
            messagebox.showinfo("错题本是空的", "没有错题，说明你该去开新的关了。")
            return
        qs = [{"q": w["q"], "o": w["o"], "a": w["a"], "e": w.get("e", ""),
               "module": w.get("module", ""), "material": w.get("material", "")} for w in ws]
        random.shuffle(qs)
        QuizWindow(self.root, self, qs, "错题重做", self._on_free_finish, source="错题本")

    def clear_wrong(self):
        if not self.data["wrong"]:
            return
        if messagebox.askyesno("确认", "清空错题本？这会丢掉所有错题记录。"):
            self.data["wrong"] = []
            save_json(DATA_FILE, self.data)
            self.refresh_quiz_tab()
            self.check_badges()

    # ---------- 艾宾浩斯复习队列 ----------
    def start_review_quiz(self, n=10):
        due = self._review_due()
        if not due:
            messagebox.showinfo("复习队列", "今天没有到期的复习题，继续做新题吧。")
            return
        qs = [{"q": r.get("q", ""), "o": r.get("o", []), "a": r.get("a", 0),
               "e": r.get("e", ""), "module": r.get("module", "")} for r in due[:n]]
        QuizWindow(self.root, self, qs, f"艾宾浩斯复习（{len(due)} 题到期）",
                   self._on_review_finish, source="复习队列")

    def _on_review_finish(self, correct, total, wrongs):
        # 复习里答错的会被 _schedule_review 重置到第 1 阶段，答对推进阶段
        save_json(DATA_FILE, self.data)
        self.refresh_quiz_tab()
        self.refresh_header()
        remaining = len(self._review_due())
        self._toast(f"复习答对 {correct}/{total}　队列还剩 {remaining} 题到期", 3000)

    # ---------- 错题重练推送（开屏） ----------
    def _maybe_wrong_push(self):
        """昨天的错题今天还没重做，就推一条提醒。"""
        try:
            yesterday = (date.today() - timedelta(days=1)).isoformat()
            pending = [w for w in self.data.get("wrong", [])
                       if (w.get("ts", "") or "").startswith(yesterday)]
            if not pending:
                return
            n = len(pending)
            self._toast(f"昨天有 {n} 道错题还没重练，点「错题本 · 重做错题」", 4200)
        except Exception:
            pass

    # ---------- 知识点掌握度热力图 ----------
    def _module_mastery(self):
        """汇总每个模块的累计正确率（供热力图行标签颜色）。"""
        out = {}
        for d, mods in self.data["stats"].get("daily", {}).items():
            for m, r in mods.items():
                rec = out.setdefault(m, {"ans": 0, "cor": 0})
                rec["ans"] += r.get("ans", 0)
                rec["cor"] += r.get("cor", 0)
        return out

    def show_heatmap(self):
        daily = self.data["stats"].get("daily", {})
        if not daily:
            messagebox.showinfo("还没有数据", "先做几轮题，掌握度热力图就会有内容。")
            return
        days = sorted(daily.keys())[-14:]
        mastery = self._module_mastery()
        modules = sorted(mastery.keys(), key=lambda m: -mastery[m].get("ans", 0))
        if not modules:
            messagebox.showinfo("还没有数据", "暂无按模块的答题记录。")
            return

        win = tk.Toplevel(self.root)
        win.title("知识点掌握度热力图")
        win.configure(bg=COLOR_CARD)
        win.geometry("900x520")

        tk.Label(win, text="知识点掌握度热力图（最近 14 天）", bg=COLOR_CARD,
                 fg="#1D1D1F", font=FONT_B).pack(fill="x", padx=14, pady=(12, 2))
        tk.Label(win, text="颜色越绿正确率越高，灰色=那天这一模块没做题；数字=正确率%。",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(fill="x", padx=14)

        cv = tk.Canvas(win, bg=COLOR_CARD, highlightthickness=0)
        cv.pack(fill="both", expand=True, padx=14, pady=10)

        cell_w, cell_h = 46, 32
        left = 110
        top = 40
        # 标题行（日期）
        for i, d in enumerate(days):
            x = left + i * cell_w + cell_w // 2
            cv.create_text(x, top - 10, text=d[-5:], font=FONT_S, fill=COLOR_MUTED)
        # 模块名 + 单元格
        for ri, m in enumerate(modules):
            y = top + ri * cell_h
            name = self.quiz["modules"].get(m, {}).get("name", m)
            cv.create_text(left - 8, y + cell_h // 2, text=name, font=FONT_S,
                           fill="#1D1D1F", anchor="e")
            for ci, d in enumerate(days):
                x = left + ci * cell_w
                rec = daily.get(d, {}).get(m, {})
                ans, cor = rec.get("ans", 0), rec.get("cor", 0)
                if ans == 0:
                    cv.create_rectangle(x, y, x + cell_w - 4, y + cell_h - 4,
                                        fill="#F0F0F4", outline="")
                else:
                    rate = cor / ans
                    g = int(120 + 100 * rate)
                    r = int(220 - 160 * rate)
                    fill = f"#{r:02X}{g:02X}8A"
                    cv.create_rectangle(x, y, x + cell_w - 4, y + cell_h - 4,
                                        fill=fill, outline="")
                    cv.create_text(x + (cell_w - 4) // 2, y + (cell_h - 4) // 2,
                                   text=f"{rate*100:.0f}", font=("Microsoft YaHei UI", 8),
                                   fill="white" if rate > 0.5 else "#3A3A3C")
        # 总体正确率
        m = self._module_mastery()
        tot_ans = sum(v["ans"] for v in m.values())
        tot_cor = sum(v["cor"] for v in m.values())
        tot_rate = (tot_cor / tot_ans * 100) if tot_ans else 0
        tk.Label(win, text=f"累计作答 {tot_ans} 题　总正确率 {tot_rate:.0f}%",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(pady=(0, 12))

    # ---------- 错题 ↔ 真题笔记联动 ----------
    def _wrong_notes_search(self, qtext):
        """在真题笔记库里按关键词搜相关题。"""
        try:
            import note_lib
            idx = note_lib.load_index()
            if not idx:
                return []
            items = idx.get("items", [])
            # 取题干前 20 字作为关键词，去掉标点
            kw = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", qtext)[:20]
            if not kw:
                return []
            hits = []
            for it in items:
                title = it.get("title", "")
                if kw and kw in title:
                    hits.append(it)
                    if len(hits) >= 8:
                        break
            return hits
        except Exception:
            return []

    def wrong_link_notes(self, event=None):
        sel = self.tree_wrong.selection()
        if not sel:
            messagebox.showinfo("先选题", "先在错题本里点选一道错题。")
            return
        vals = self.tree_wrong.item(sel[0], "values")
        qtext = vals[1] if len(vals) > 1 else ""
        # 从 wrong 列表取完整题干
        full = ""
        for w in self.data["wrong"]:
            if w["q"][:70] + ("…" if len(w["q"]) > 70 else "") == qtext or w["q"][:60] in qtext:
                full = w["q"]
                break
        qtext = full or qtext
        hits = self._wrong_notes_search(qtext)
        if not hits:
            messagebox.showinfo("未找到", "真题笔记库里没找到匹配的题，可去「真题笔记」页手动搜关键词。")
            return
        win = tk.Toplevel(self.root)
        win.title(f"错题精析：{qtext[:40]}…")
        win.geometry("720x560")
        tk.Label(win, text=f"在真题笔记库找到 {len(hits)} 条相关", bg=COLOR_CARD,
                 fg=COLOR_MAIN, font=FONT_B, anchor="w").pack(fill="x", padx=14, pady=(12, 4))
        body = tk.Frame(win, bg=COLOR_CARD)
        body.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        sb = ttk.Scrollbar(body)
        sb.pack(side="right", fill="y")
        lb = tk.Listbox(body, font=FONT_S, activestyle="none", bd=0,
                        highlightthickness=0, exportselection=False,
                        selectbackground="#DCE6FF")
        lb.configure(yscrollcommand=sb.set)
        sb.config(command=lb.yview)
        for h in hits:
            lb.insert("end", f"[{h.get('year','')} {h.get('region','')} {h.get('module','')}] {h.get('title','')}")
        lb.pack(side="left", fill="both", expand=True)
        lb.hits = hits

        def open_note(_e=None):
            s = lb.curselection()
            if not s:
                return
            it = lb.hits[s[0]]
            path = it.get("path", "")
            try:
                import note_lib
                note = note_lib.read_note(note_lib.LIB_DIR, path)
            except Exception:
                return
            win.destroy()
            self.nb.select(self.tab_notes)
            self._render_note(note, it)  # 复用真题笔记页的详情渲染
        lb.bind("<Double-1>", open_note)
        self._btn(win, "在真题笔记页打开", open_note, "primary").pack(pady=(0, 12))

    def take_exam(self, n):
        lv = self.quiz["levels"][n - 1]
        qs = self._pick(lv["module"], 5)
        if not qs:
            messagebox.showinfo("题库为空", "这一关还没有题目。")
            return
        wp = self.plan["weeks"][n - 1]
        QuizWindow(self.root, self, qs, f"第 {n} 关通关考 · {wp['theme']}",
                   lambda c, t, w: self._on_exam_finish(n, c, t, w), source="通关考")

    def _on_exam_finish(self, n, correct, total, wrongs):
        st = self._level_state(n)
        st["best"] = max(st.get("best", 0), correct)
        need = max(1, int(total * 0.8 + 0.5))
        passed = correct >= need
        first = passed and not st.get("clear")
        if first:
            st["clear"] = True
            self.add_xp(100, silent=True, reason=f"首通第 {n} 关")
        elif not passed:
            self.add_xp(20, silent=True, reason="参与奖励")
        save_json(DATA_FILE, self.data)
        self.refresh_quiz_tab()
        self.refresh_levels()
        self.refresh_progress()
        self.refresh_header()
        self.check_badges()
        if first:
            self._toast(f"首通第 {n} 关！+100 XP", 3200)

        if passed:
            if first:
                nxt = n + 1
                tip = (f"第 {n+1} 关已解锁：{self.plan['weeks'][nxt-1]['theme']}"
                       if nxt <= len(self.plan["weeks"]) else "18 关全清，去考试吧。")
                messagebox.showinfo("通关", f"第 {n} 关通过！+100 XP\n\n{tip}")
            else:
                messagebox.showinfo("通过", f"再次通过第 {n} 关（{correct}/{total}），打得很稳。")
        else:
            messagebox.showwarning(
                "没过",
                f"第 {n} 关需要 {need}/{total} 题才对，你答对 {correct} 题。\n\n"
                "别急着再点——先回去把本关课时补完，错题看一遍解析再来。")

    # ---------- 课程库（course_index.json 驱动） ----------
    def _build_courses(self):
        top = self._card(self.tab_course)
        top.pack(fill="x", padx=6, pady=(4, 8))
        tk.Label(top, text="课程库 · 花生十三 2025 行测系统班", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(12, 4))
        self.lbl_course_dir = tk.Label(top, text="", bg=COLOR_CARD, fg=COLOR_MUTED,
                                       font=FONT_S, anchor="w", justify="left",
                                       wraplength=1120)
        self.lbl_course_dir.pack(fill="x", padx=16)
        row = tk.Frame(top, bg=COLOR_CARD)
        row.pack(fill="x", padx=16, pady=(10, 12))
        for text_, cmd, bg, fg in (
                ("打开课程文件夹", self.open_course_dir, COLOR_MAIN, "white"),
                ("刷新状态", self.refresh_courses, "#EEF4FF", COLOR_MAIN),
                ("讲义文件夹", self.open_subject_docs, "#F2F2F7", "#3A3A3C")):
            tk.Button(row, text=text_, command=cmd, bg=bg, fg=fg, font=FONT_S,
                      relief="flat", padx=14, pady=5,
                      cursor="hand2").pack(side="left", padx=(0, 8))

        body = tk.Frame(self.tab_course, bg=COLOR_BG)
        body.pack(fill="both", expand=True, padx=6, pady=(0, 8))

        left = self._card(body)
        left.pack(side="left", fill="y", padx=(0, 6))
        tk.Label(left, text="科目", bg=COLOR_CARD, fg="#1D1D1F", font=FONT_B,
                 anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        self.lst_subject = tk.Listbox(left, width=22, font=FONT_S, activestyle="none",
                                      selectmode="browse", relief="flat", bg=COLOR_CARD,
                                      fg="#3A3A3C", highlightthickness=0,
                                      exportselection=False)
        self.lst_subject.pack(fill="both", expand=True, padx=10, pady=(0, 12))
        self.lst_subject.bind("<<ListboxSelect>>", lambda e: self.fill_course_items())

        right = self._card(body)
        right.pack(side="left", fill="both", expand=True)
        bar = tk.Frame(right, bg=COLOR_CARD)
        bar.pack(fill="x", padx=14, pady=(12, 6))
        self.lbl_course_sub = tk.Label(bar, text="", bg=COLOR_CARD, fg="#1D1D1F",
                                       font=FONT_B, anchor="w")
        self.lbl_course_sub.pack(side="left")
        for text_, cmd in (("标记已学 / 取消", self.toggle_course),
                           ("打开笔记", self.open_selected_note),
                           ("视频链接", self.play_url),
                           ("进入学习台", self.open_selected_study)):
            self._btn(bar, text_, cmd, "ghost" if text_ == "进入学习台" else "plain").pack(
                side="right", padx=(6, 0))

        tk.Label(right, text="选中一讲，右侧看要点；双击直接进学习台（视频 + 字幕 + 笔记）。",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w",
                 justify="left").pack(side="bottom", fill="x", padx=14, pady=(0, 10))
        cols = ("讲次", "主题", "时长", "状态")
        widths = (80, 420, 64, 76)
        self.tree_course = ttk.Treeview(right, columns=cols, show="headings", height=18,
                                        selectmode="browse")
        for c, w in zip(cols, widths):
            self.tree_course.heading(c, text=c)
            self.tree_course.column(c, width=w, anchor="w")
        sb = ttk.Scrollbar(right, command=self.tree_course.yview)
        self.tree_course.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, 8), pady=(0, 8))
        self.tree_course.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=(0, 8))
        self.tree_course.tag_configure("done", foreground=COLOR_OK)
        self.tree_course.tag_configure("odd", background="#FBFBFD")
        self.tree_course.bind("<<TreeviewSelect>>", lambda e: self._refresh_course_detail())
        self.tree_course.bind("<Double-1>", lambda e: self.open_selected_study())
        self._course_view = {}

        # 右侧详情栏
        detail = self._card(body)
        detail.pack(side="left", fill="y", padx=(6, 0))
        detail.configure(width=330)
        detail.pack_propagate(False)
        self.lbl_detail_title = tk.Label(detail, text="本讲详情", bg=COLOR_CARD, fg=COLOR_MAIN,
                                         font=FONT_B, anchor="w", wraplength=300, justify="left")
        self.lbl_detail_title.pack(fill="x", padx=12, pady=(12, 2))
        self.lbl_detail_meta = tk.Label(detail, text="", bg=COLOR_CARD, fg=COLOR_MUTED,
                                        font=FONT_S, anchor="w", wraplength=300, justify="left")
        self.lbl_detail_meta.pack(fill="x", padx=12, pady=(0, 6))
        dbox = tk.Frame(detail, bg=COLOR_CARD)
        dbox.pack(fill="both", expand=True, padx=12)
        self.txt_detail = tk.Text(dbox, font=FONT_S, wrap="word", relief="flat",
                                  bg="#F9F9FB", fg="#3A3A3C", padx=8, pady=8)
        dsb = ttk.Scrollbar(dbox, command=self.txt_detail.yview)
        self.txt_detail.configure(yscrollcommand=dsb.set)
        dsb.pack(side="right", fill="y")
        self.txt_detail.pack(side="left", fill="both", expand=True)
        self.txt_detail.configure(state="disabled")
        drow = tk.Frame(detail, bg=COLOR_CARD)
        drow.pack(fill="x", padx=12, pady=10)
        self._btn(drow, "进入学习台", self.open_selected_study, "primary").pack(side="left")
        self._btn(drow, "转写本讲", self.transcribe_selected, "plain").pack(side="left", padx=6)

    def _subjects(self):
        return self.course.get("subjects", []) if self.course else []

    def _selected_subject(self):
        subs = self._subjects()
        sel = self.lst_subject.curselection()
        if not sel or sel[0] >= len(subs):
            return None
        return subs[sel[0]]

    def _selected_course(self):
        sel = self.tree_course.focus() or (self.tree_course.selection() or [""])[0]
        return self._course_view.get(sel)

    def refresh_courses(self):
        if not self.course or not hasattr(self, "lst_subject"):
            if hasattr(self, "lbl_course_dir"):
                self.lbl_course_dir.config(
                    text="没有找到 course_index.json，课程库不可用。")
            return
        subs = self._subjects()
        total = sum(len(s.get("items", [])) for s in subs)
        done = self._lessons_done()
        self.lbl_course_dir.config(
            text=f"课程根目录：{self.course.get('root', '')}　｜　"
                 f"{len(subs)} 个科目 · {total} 讲 · 已学 {done} 讲")
        keep = self.lst_subject.curselection()
        self.lst_subject.delete(0, "end")
        for s in subs:
            d = sum(1 for it in s.get("items", []) if self._course_done(it))
            self.lst_subject.insert("end", f"{s['name']}　{d}/{len(s['items'])}")
        if subs:
            idx = keep[0] if keep and keep[0] < len(subs) else 0
            self.lst_subject.selection_set(idx)
            self.lst_subject.see(idx)
        self.fill_course_items()

    def fill_course_items(self):
        for r in self.tree_course.get_children():
            self.tree_course.delete(r)
        self._course_view = {}
        sub = self._selected_subject()
        if not sub:
            self.lbl_course_sub.config(text="")
            return
        items = sub.get("items", [])
        done = sum(1 for it in items if self._course_done(it))
        self.lbl_course_sub.config(text=f"{sub['name']}　{done}/{len(items)} 讲已学")
        for i, raw in enumerate(items):
            iid = str(i)
            it = self.course_items.get((sub["key"], i + 1), raw)
            if not it.get("subject"):
                it = dict(raw, subject=sub["key"], subject_name=sub["name"], seq=i + 1)
            self._course_view[iid] = it
            rec = self.data["courses"].get(it["video"], {})
            part = it.get("part") or ""
            label = f"第{it['no']}讲" + (part if part in ("上", "下") else "")
            title = it.get("title", "")
            if part and part not in ("上", "下"):
                title = f"{title}（{part}）"
            mins = it.get("mins")
            tags = []
            if rec.get("done"):
                tags.append("done")
            if i % 2:
                tags.append("odd")
            self.tree_course.insert("", "end", iid=iid, values=(
                label, title,
                f"{mins} 分" if mins else "",
                "已学 ✓" if rec.get("done") else "未学"), tags=tuple(tags))
        kids = self.tree_course.get_children()
        if kids:
            self.tree_course.selection_set(kids[0])
            self.tree_course.focus(kids[0])
        self._refresh_course_detail()

    def _refresh_course_detail(self):
        item = self._selected_course()
        if not item:
            self.lbl_detail_title.config(text="本讲详情")
            self.lbl_detail_meta.config(text="")
            self._set_detail("左边选科目，中间选一讲。")
            return
        self.lbl_detail_title.config(text=self._lecture_name(item) + "　" + item.get("title", ""))
        srt = self._srt_of(item)
        prog = self.data["progress"].get(item["video"], {})
        lq = self.data["lecture_quiz"].get(item["video"])
        bits = ["已学 ✓" if self._course_done(item) else "未学"]
        bits.append("字幕 ✓" if srt else "字幕未转写")
        if prog.get("ms"):
            bits.append("看到 " + fmt_ms(prog["ms"]))
        if lq:
            bits.append(f"自测 {lq.get('best', 0)}/5")
        if item.get("notes"):
            bits.append("有讲义 PDF")
        self.lbl_detail_meta.config(text="　｜　".join(bits))
        self._set_detail(self._detail_text(item))

    def _set_detail(self, text):
        self.txt_detail.configure(state="normal")
        self.txt_detail.delete("1.0", "end")
        self.txt_detail.insert("1.0", text)
        self.txt_detail.configure(state="disabled")

    def _detail_text(self, item):
        buf = []
        data = self.notes_cache.get(item["video"])
        if data:
            buf.append("【重点】")
            buf += [f"· {x['t']} {x['text']}" for x in data.get("keypoints", [])]
            buf.append("\n【难点 / 易错】")
            buf += [f"· {x['t']} {x['text']}" for x in data.get("difficulties", [])]
            if data.get("formulas"):
                buf.append("\n【公式 / 口诀】")
                buf += [f"· {x['t']} {x['text']}" for x in data["formulas"]]
        else:
            m = self.meta.get(item.get("subject", ""), {})
            if m:
                buf.append("【本讲重点】\n" + m.get("key", ""))
                buf.append("\n【本讲难点】\n" + m.get("hard", ""))
                buf.append("\n【常见坑】\n" + m.get("trap", ""))
                buf.append("\n【验收标准】\n" + m.get("check", ""))
            else:
                buf.append("暂无要点。点下面「转写本讲」生成字幕后自动提炼。")
        note = self.data["notes"].get(item["video"], {}).get("text")
        if note:
            buf.append("\n\n【我的笔记】\n" + note)
        return "\n".join(buf)

    def play_url(self):
        url = simpledialog.askstring(
            "播放视频直链",
            "粘贴视频直链（mp4 / m3u8 / rtsp）。\n\n"
            "注意：百度网盘分享页链接不能直接播放，\n"
            "要先把视频下载到本地，或用网盘客户端在线看。",
            parent=self.root)
        if not url:
            return
        url = url.strip()
        if not url.startswith(("http://", "https://", "rtsp://", "rtmp://")):
            messagebox.showwarning("链接格式", "只支持 http(s) / rtsp / rtmp 开头的直链。")
            return
        self.save_study_note(True)
        self.study_item = None
        self.nb.select(self.tab_study)
        self.lbl_study_title.config(text="网络视频 · " + url[:70])
        self.lbl_study_state.config(text="在线播放（不记录进度、无字幕）")
        self.study_segs = []
        self._seg_starts = []
        self.study_idx = -1
        self.lbl_study_now.config(text="网络直链没有字幕")
        self.lb_study.delete(0, "end")
        self.txt_study_note.delete("1.0", "end")
        self.txt_points.configure(state="normal")
        self.txt_points.delete("1.0", "end")
        self.txt_points.insert("1.0", "网络视频没有本地字幕和要点；\n"
                                     "如果视频已下载到课程目录，可在课程库重新索引后进入学习台。")
        self.txt_points.configure(state="disabled")
        if self.video_pane and self.video_pane.available:
            self.video_pane.load(url)
        else:
            webbrowser.open(url)

    def open_selected_study(self):
        item = self._selected_course()
        if not item:
            messagebox.showinfo("先选讲次", "在中间列表里选一讲。")
            return
        self.open_study(item)

    def transcribe_selected(self):
        item = self._selected_course()
        if not item:
            messagebox.showinfo("先选讲次", "在中间列表里选一讲。")
            return
        self.study_item = item
        self.nb.select(self.tab_study)
        self.lbl_study_title.config(
            text=f"{self._lecture_name(item)} · {item.get('title', '')}")
        self._refresh_points(item)
        self.transcribe_lecture()

    def open_course_dir(self):
        path = (self.course or {}).get("root") or COURSE_DIR
        if not os.path.isdir(path):
            messagebox.showwarning("目录不存在", path)
            return
        os.startfile(path)

    def open_subject_docs(self):
        sub = self._selected_subject()
        docs = (sub or {}).get("docs") or []
        root = (self.course or {}).get("root", "")
        if docs:
            path = os.path.dirname(os.path.join(root, docs[0]))
        else:
            path = root
        if path and os.path.isdir(path):
            os.startfile(path)
        else:
            messagebox.showinfo("没有讲义", "这个科目没有配套讲义文件夹。")

    def play_selected_course(self):
        item = self._selected_course()
        if not item:
            messagebox.showinfo("先选讲次", "在右边列表里选一讲。")
            return
        self.play_course(item)

    def open_selected_note(self):
        item = self._selected_course()
        if not item:
            messagebox.showinfo("先选讲次", "在右边列表里选一讲。")
            return
        self.open_course_note(item)

    def toggle_course(self):
        item = self._selected_course()
        if not item:
            messagebox.showinfo("先选讲次", "在右边列表里选一讲。")
            return
        done = not self._course_done(item)
        self._set_course_done(item, done)
        if done:
            self.add_xp(30)
        else:
            self.data["xp"] = max(0, self.data.get("xp", 0) - 30)
        save_json(DATA_FILE, self.data)
        self.refresh_courses()
        self.refresh_header()
        self.refresh_levels()
        self.refresh_progress()
        self.refresh_next()
        self.check_badges()

    # ---------- 学习日历 ----------
    def _build_calendar(self):
        wrap = tk.Frame(self.tab_cal, bg=COLOR_BG)
        wrap.pack(fill="both", expand=True, padx=6, pady=4)

        head = self._card(wrap)
        head.pack(fill="x", pady=(0, 8))
        bar = tk.Frame(head, bg=COLOR_CARD)
        bar.pack(fill="x", padx=14, pady=12)
        tk.Button(bar, text="◀", command=lambda: self.cal_shift(-1), bg="#F2F2F7",
                  fg="#3A3A3C", font=FONT_S, relief="flat", padx=10, pady=3,
                  cursor="hand2").pack(side="left")
        self.lbl_cal = tk.Label(bar, text="", bg=COLOR_CARD, fg="#1D1D1F", font=FONT_B)
        self.lbl_cal.pack(side="left", padx=14)
        tk.Button(bar, text="▶", command=lambda: self.cal_shift(1), bg="#F2F2F7",
                  fg="#3A3A3C", font=FONT_S, relief="flat", padx=10, pady=3,
                  cursor="hand2").pack(side="left")
        tk.Button(bar, text="回到本月", command=self.cal_today, bg="#EEF4FF", fg=COLOR_MAIN,
                  font=FONT_S, relief="flat", padx=12, pady=3,
                  cursor="hand2").pack(side="left", padx=12)
        self.lbl_cal_sum = tk.Label(bar, text="", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S)
        self.lbl_cal_sum.pack(side="left", padx=16)

        grid_card = self._card(wrap)
        grid_card.pack(fill="both", expand=True, pady=(0, 8))
        self.cal_frame = tk.Frame(grid_card, bg=COLOR_CARD)
        self.cal_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.cal_detail = self._card(wrap)
        self.cal_detail.pack(fill="x")

    def cal_shift(self, delta):
        m = self.cal_month + delta
        y = self.cal_year
        if m < 1:
            m, y = 12, y - 1
        elif m > 12:
            m, y = 1, y + 1
        self.cal_year, self.cal_month = y, m
        self.refresh_calendar()

    def cal_today(self):
        self.cal_year, self.cal_month = self.today.year, self.today.month
        self.refresh_calendar()

    def _day_minutes(self, d):
        rec = self.data["days"].get(d.isoformat(), {})
        return int(rec.get("focus", 0)) + int(rec.get("app", 0))

    def refresh_calendar(self):
        for w in self.cal_frame.winfo_children():
            w.destroy()
        for w in self.cal_detail.winfo_children():
            w.destroy()

        self.lbl_cal.config(text=f"{self.cal_year} 年 {self.cal_month} 月")
        first = date(self.cal_year, self.cal_month, 1)
        days = calendar.monthrange(self.cal_year, self.cal_month)[1]
        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(self.cal_year, self.cal_month)

        heads = ["一", "二", "三", "四", "五", "六", "日"]
        for i, h in enumerate(heads):
            tk.Label(self.cal_frame, text=h, bg=COLOR_CARD, fg=COLOR_MUTED,
                     font=FONT_S).grid(row=0, column=i, pady=(0, 4), sticky="nsew")
            self.cal_frame.grid_columnconfigure(i, weight=1, uniform="d")

        total_min = 0
        studied = 0
        for r, week in enumerate(weeks, start=1):
            self.cal_frame.grid_rowconfigure(r, weight=1)
            for c, day in enumerate(week):
                if day == 0:
                    tk.Label(self.cal_frame, text="", bg=COLOR_CARD).grid(
                        row=r, column=c, padx=2, pady=2, sticky="nsew")
                    continue
                d = date(self.cal_year, self.cal_month, day)
                mins = self._day_minutes(d)
                if mins:
                    studied += 1
                    total_min += mins
                complete = self._is_complete(d)
                if mins >= 90:
                    bg = "#0071E3"
                elif mins >= 45:
                    bg = "#6FB1F5"
                elif mins > 0:
                    bg = "#DCEBFF"
                else:
                    bg = "#F9F9FB"
                txt = f"{day}" + (f"\n{mins}′" if mins else "") + ("  ✓" if complete else "")
                cell = tk.Label(self.cal_frame, text=txt, bg=bg, fg="#1D1D1F", font=FONT_S,
                                justify="center", relief="flat", bd=0)
                cell.grid(row=r, column=c, padx=2, pady=2, sticky="nsew")
                if d == self.today:
                    cell.config(highlightthickness=2, highlightbackground=COLOR_MAIN)
                cell.bind("<Button-1>", lambda e, dd=d: self.show_day(dd))

        self.lbl_cal_sum.config(
            text=f"本月 {studied} 天有学习记录　合计 {total_min} 分钟（≈{total_min/60:.1f} 小时）"
                 f"　｜　今天在线 {self._day_record().get('app', 0)} 分钟")
        self.show_day(self.today if (self.today.year == self.cal_year and
                                     self.today.month == self.cal_month) else first)

    def show_day(self, d):
        for w in self.cal_detail.winfo_children():
            w.destroy()
        rec = self.data["days"].get(d.isoformat(), {})
        checks = rec.get("checks", [])
        done = sum(1 for x in checks if x)
        head = tk.Frame(self.cal_detail, bg=COLOR_CARD)
        head.pack(fill="x", padx=16, pady=(12, 4))
        tk.Label(head, text=f"{d.isoformat()}　{['周一','周二','周三','周四','周五','周六','周日'][d.weekday()]}",
                 bg=COLOR_CARD, fg=COLOR_MAIN, font=FONT_B).pack(side="left")
        tk.Label(head, text=f"　打卡：{'已完成 ✓' if checks and done == len(checks) else f'{done}/{len(checks)}'}",
                 bg=COLOR_CARD, fg=COLOR_OK if checks and done == len(checks) else COLOR_MUTED,
                 font=FONT_S).pack(side="left")
        info = (f"专注 {rec.get('focus', 0)} 分钟　｜　程序内在线 {rec.get('app', 0)} 分钟　｜　"
                f"做题量 {rec.get('q', '') or '—'}　｜　正确率 {rec.get('acc', '') or '—'}")
        tk.Label(self.cal_detail, text=info, bg=COLOR_CARD, fg="#3A3A3C", font=FONT_S,
                 anchor="w").pack(fill="x", padx=16, pady=(0, 4))
        note = rec.get("note", "") or "（当天没有写记录）"
        tk.Label(self.cal_detail, text="进展：" + note, bg=COLOR_CARD, fg="#3A3A3C",
                 font=FONT_S, anchor="w", wraplength=1120, justify="left").pack(
            fill="x", padx=16, pady=(0, 12))

    # ---------- 战绩 ----------
    def _build_progress(self):
        top = self._card(self.tab_prog)
        top.pack(fill="x", padx=6, pady=(4, 8))
        self.stat_frame = tk.Frame(top, bg=COLOR_CARD)
        self.stat_frame.pack(fill="x", padx=16, pady=14)

        study_card = self._card(self.tab_prog)
        study_card.pack(fill="x", padx=6, pady=(0, 8))
        tk.Label(study_card, text="学情（讲次 / 自测 / 专注）", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(12, 4))
        self.study_frame = tk.Frame(study_card, bg=COLOR_CARD)
        self.study_frame.pack(fill="x", padx=16, pady=(0, 12))

        badge_card = self._card(self.tab_prog)
        badge_card.pack(fill="x", padx=6, pady=(0, 8))
        tk.Label(badge_card, text="成就徽章", bg=COLOR_CARD, fg="#1D1D1F", font=FONT_B,
                 anchor="w").pack(fill="x", padx=16, pady=(12, 4))
        self.badge_frame = tk.Frame(badge_card, bg=COLOR_CARD)
        self.badge_frame.pack(fill="x", padx=12, pady=(0, 12))

        table = self._card(self.tab_prog)
        table.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        tk.Label(table, text="18 周进度（双击切换“已完成”）", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(12, 4))
        cols = ("周", "模块", "主题", "关卡", "状态")
        self.tree = ttk.Treeview(table, columns=cols, show="headings", height=11)
        for c, w in zip(cols, (50, 110, 660, 90, 130)):
            self.tree.heading(c, text=c)
            self.tree.column(c, width=w, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        self.tree.tag_configure("done", foreground=COLOR_MAIN)
        self.tree.tag_configure("now", background="#EEF4FF")
        self.tree.bind("<Double-1>", self.toggle_week)

    def refresh_progress(self):
        for w in self.stat_frame.winfo_children():
            w.destroy()
        st = self.data["stats"]
        ans, cor = st.get("answered", 0), st.get("correct", 0)
        rate = (cor / ans * 100) if ans else 0
        done_days = sum(1 for r in self.data["days"].values()
                        if r.get("checks") and all(r["checks"]))
        total_min = sum(self._day_minutes(date.fromisoformat(k))
                        for k in self.data["days"] if k.count("-") == 2)
        stats = [
            ("当前称号", f"Lv.{self.rank()[1] + 1} {self.rank()[0]}"),
            ("总 XP", str(self.data.get("xp", 0))),
            ("连续打卡", f"{self._streak()} 天"),
            ("累计打卡", f"{done_days} 天"),
            ("通关数", f"{self._cleared_count()}/18"),
            ("做题正确率", f"{rate:.0f}%"),
            ("累计学习", f"{total_min/60:.1f} 时"),
            ("最高连击", f"x{self.data.get('combo_best', 0)}"),
            ("开启宝箱", f"{len(self.data.get('chests', {}))} 天"),
            ("导入资料", f"{len(self.data.get('imports', []))} 份"),
            ("成就徽章", f"{len(self.data.get('badges', {}))}/{len(BADGES)}"),
        ]
        for i, (k, v) in enumerate(stats):
            box = tk.Frame(self.stat_frame, bg=COLOR_CARD)
            box.grid(row=i // 6, column=i % 6, padx=(0, 26), pady=(0, 6), sticky="w")
            tk.Label(box, text=v, bg=COLOR_CARD, fg=COLOR_MAIN, font=FONT_XL,
                     anchor="w").pack(anchor="w")
            tk.Label(box, text=k, bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S,
                     anchor="w").pack(anchor="w")

        for w in self.study_frame.winfo_children():
            w.destroy()
        subs = self._subjects()
        total_l = sum(len(s["items"]) for s in subs)
        done_l = sum(1 for s in subs for it in s["items"] if self._course_done(it))
        lq = list(self.data.get("lecture_quiz", {}).values())
        avg = sum(v.get("best", 0) for v in lq) / len(lq) if lq else 0
        week_min = sum(self._day_minutes(date.today() - timedelta(days=i)) for i in range(7))
        items = [
            ("讲次完成率", f"{done_l}/{total_l}"),
            ("写过笔记", f"{len(self.data.get('notes', {}))} 讲"),
            ("讲过自测", f"{len(lq)} 讲"),
            ("自测均分", f"{avg:.1f}/5"),
            ("近 7 天专注", f"{week_min/60:.1f} 时"),
            ("错题本", f"{len(self.data.get('wrong', {}))} 题"),
        ]
        for i, (k, v) in enumerate(items):
            box = tk.Frame(self.study_frame, bg=COLOR_CARD)
            box.grid(row=0, column=i, padx=(0, 22), sticky="w")
            tk.Label(box, text=v, bg=COLOR_CARD, fg="#1D1D1F", font=FONT_B,
                     anchor="w").pack(anchor="w")
            tk.Label(box, text=k, bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S,
                     anchor="w").pack(anchor="w")

        for w in self.badge_frame.winfo_children():
            w.destroy()
        hit = self.data["badges"]
        for i, (key, name, desc) in enumerate(BADGES):
            got = key in hit
            box = tk.Frame(self.badge_frame, bg="#F9F9FB" if got else "#F2F2F7",
                           highlightthickness=1,
                           highlightbackground="#DCE6FF" if got else "#E5E5EA")
            box.grid(row=i // 6, column=i % 6, padx=4, pady=4, sticky="nsew")
            tk.Label(box, text=("★ " if got else "☆ ") + name, bg=box["bg"],
                     fg=COLOR_MAIN if got else "#8E8E93", font=FONT_S).pack(padx=8, pady=(6, 0))
            tk.Label(box, text=desc, bg=box["bg"], fg="#6E6E73",
                     font=("Microsoft YaHei UI", 8), wraplength=150,
                     justify="left").pack(padx=8, pady=(0, 6))

        for row in self.tree.get_children():
            self.tree.delete(row)
        for n, wp in enumerate(self.plan["weeks"], 1):
            mod = self.quiz["levels"][n - 1]["module"]
            modname = self.quiz["modules"].get(mod, {}).get("name", mod)
            cleared = self._level_state(n).get("clear")
            week_done = self.data["week_checks"].get(str(n), False)
            state = "已通关" if cleared else ("进行中" if n == self.week_no else "未开始")
            if week_done:
                state += " ✓"
            tag = "done" if cleared or week_done else ("now" if n == self.week_no else "")
            self.tree.insert("", "end", values=(f"第{n}周", modname, wp["theme"],
                                                "★" if cleared else "", state), tags=(tag,))

    def toggle_week(self, event):
        item = self.tree.focus()
        if not item:
            return
        n = self.tree.item(item, "values")[0].replace("第", "").replace("周", "")
        self.data["week_checks"][n] = not self.data["week_checks"].get(n, False)
        save_json(DATA_FILE, self.data)
        self.refresh_progress()

    # ---------- 学习顺序 ----------
    def _next_step(self):
        for n in range(1, len(self.plan["weeks"]) + 1):
            st = self._level_state(n)
            if st.get("clear"):
                continue
            if not self._is_unlocked(n):
                break
            wp = self.plan["weeks"][n - 1]
            lessons = wp.get("lessons") or self.quiz["levels"][n - 1]["lessons"]
            for i, les in enumerate(lessons):
                item = self._course_of(les)
                if item:
                    done = self._course_done(item)
                else:
                    done = bool(st["lessons"][i]) if i < len(st["lessons"]) else False
                name = les.get("name") or (item or {}).get("title", "")
                if not done:
                    return f"现在做：第 {n} 关《{wp['theme']}》→ 「{name}」"
            return f"现在做：第 {n} 关课时已看完 → 点“开始通关考”，对 4 题过关"
        return "18 关全部通关，现在只做两件事：整套真题限时 + 错题清零。"

    def _build_route(self):
        wrap = self.card = self._card(self.tab_route)
        wrap.pack(fill="both", expand=True, padx=6, pady=4)

        self.lbl_next = tk.Label(wrap, text="", bg="#EEF4FF", fg=COLOR_MAIN, font=FONT_B,
                                 anchor="w", padx=14, pady=10, justify="left", wraplength=1100)
        self.lbl_next.pack(fill="x", padx=12, pady=(12, 6))
        tk.Button(wrap, text="按顺序开始 →", command=self.goto_current_level, bg=COLOR_MAIN,
                  fg="white", font=FONT_S, relief="flat", padx=14, pady=4,
                  cursor="hand2").pack(anchor="w", padx=12, pady=(0, 6))

        frame = tk.Frame(wrap, bg=COLOR_CARD)
        frame.pack(fill="both", expand=True)
        txt = tk.Text(frame, font=FONT, wrap="word", relief="flat", bg=COLOR_CARD,
                      padx=18, pady=10, spacing1=2, spacing3=4)
        sb = ttk.Scrollbar(frame, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)

        txt.tag_configure("h1", font=("Microsoft YaHei UI", 15, "bold"), foreground=COLOR_MAIN,
                          spacing1=8, spacing3=6)
        txt.tag_configure("h2", font=("Microsoft YaHei UI", 11, "bold"), foreground="#1D1D1F",
                          spacing1=8, spacing3=4)
        txt.tag_configure("body", font=FONT, foreground="#3A3A3C")
        txt.tag_configure("warn", font=FONT, foreground=COLOR_BAD)

        def h1(s):
            txt.insert("end", s + "\n", "h1")

        def h2(s):
            txt.insert("end", s + "\n", "h2")

        def p(s):
            txt.insert("end", s + "\n", "body")

        h1("河南省考 · 零基础 18 周学习顺序")
        p("在职时间账：工作日早 50 + 午 20 + 晚 100 ≈ 170 分钟；周末各 4—5 小时。")
        p("总原则：先拿性价比最高的模块，把涨分最快的路走完，再补慢的。")
        txt.insert("end", "\n")

        h2("一、模块优先级（按这个顺序投时间，不要平均用力）")
        mods = sorted([(k, v) for k, v in self.quiz["modules"].items() if k != "mix"],
                      key=lambda x: x[1]["priority"])
        for i, (k, v) in enumerate(mods, 1):
            p(f"{i}. {v['name']}（优先级 {v['priority']}）—— {v['tip']}")
        txt.insert("end", "\n")

        h2("二、三个阶段（按这套课程的实际顺序）")
        p("基础期 第 1—5 周：资料分析 10 讲 + 资料速算 12 讲。资料分析是行测提分最快、"
          "最稳的模块，先把它练到 80%，再碰别的。")
        p("强化期 第 6—15 周：判断推理（逻辑 12 讲 → 图推 5 讲 → 定义 2 讲 → 类比 2 讲）→ "
          "言语理解（片段 8 讲 → 逻辑填空 7 讲）。每学完一块就做通关考。")
        p("补漏期 第 16—18 周：数量关系挑 8 讲保底、常识与政治理论每天 20 题、"
          "思维导图串一遍、整套真题限时。")
        p("说明：这套视频只有行测，申论不在里面。申论请周末另排时间（每周 2 次、每次 1.5 小时），"
          "先小题后大作文。")
        txt.insert("end", "\n")

        h2("三、怎么学（coder2gwy 的实操方法）")
        p("1) 先限时做一套真题，把每道错题标上“题型叶子节点”，你就知道自己缺哪 20 个小点。")
        p("2) 每个小点做 15 题，对 9 题以上才换下一个；不到 9 题就再做 15 题。")
        p("3) 全部小点过完一遍叫“筑基成功”，这时正确率应稳定过 60%。")
        p("4) 之后压缩 10 分钟做套卷，逼自己暴露时间问题，再针对性补。")
        p("5) 申论：先限时自己写，再看参考答案，把“你没想到的名词和句子”抄下来下次用。")
        txt.insert("end", "\n")

        h2("四、每周检验标准（不达标就别开下一关）")
        for wp in self.plan["weeks"]:
            p(f"第 {wp['w']:>2} 周｜{wp['phase']}｜{wp['theme']}　→　{wp['check']}")
        txt.insert("end", "\n")

        h2("五、每天怎么用（打开程序就能一条龙学完）")
        txt.insert("end",
                   "① 打开程序停在“今日学习”，中间那张卡就是今天该学的一讲，"
                   "点「开始今天的学习」直接进学习台；\n"
                   "② 学习台里视频内嵌播放，字幕随播放高亮，右边边看边记，"
                   "关掉再打开会自动续播到上次位置；\n"
                   "③ 每讲学完点「完成本讲 +30XP」，再点「本讲自测」，5 题对 4 题算过关；\n"
                   "④ 字幕是本机转写：点「转写本讲」用 ffmpeg + faster-whisper 生成 SRT/TXT，"
                   "完成后自动提炼本讲重点/难点/口诀；\n"
                   "⑤ 课程库右侧有本讲详情（重点、难点、字幕状态、我的笔记），双击讲次也能进学习台；\n"
                   "⑥ “资料分析 1200 题”“逻辑判断 600 题”是纯图片扫描 PDF，程序读不出文字，"
                   "但可以当刷题本用；\n"
                   "⑦ 后面补充的视频或 PDF，放进课程根目录重新生成索引即可。\n\n",
                   "warn")

        h2("六、外部资源（点击用浏览器打开）")
        links = [
            ("coder2gwy/coder2gwy　程序员考公指南（27.7k★，方法论最实用）",
             "https://github.com/coder2gwy/coder2gwy"),
            ("ERRRC/xingcezhenti　2016—2026 行测真题 58890 题（图片齐全）",
             "https://github.com/ERRRC/xingcezhenti"),
            ("KeWang0622/kaogong-skill　考公 AI 导师（讲题 + 申论批改）",
             "https://github.com/KeWang0622/kaogong-skill"),
            ("liuyuexi1987/shenlun-review-pro　申论批改",
             "https://github.com/liuyuexi1987/shenlun-review-pro"),
            ("liuyuexi1987/xingce-review-pro　行测复盘",
             "https://github.com/liuyuexi1987/xingce-review-pro"),
        ]
        for text_, url in links:
            start = txt.index("end-1c")
            txt.insert("end", "· " + text_ + "\n", "body")
            tag = "link_" + str(abs(hash(url)) % 100000)
            txt.tag_add(tag, start, "end-1c")
            txt.tag_configure(tag, foreground="#0071E3", underline=True)
            txt.tag_bind(tag, "<Button-1>", lambda e, u=url: webbrowser.open(u))

        h2("七、少走弯路（来自 GitHub / 社区高赞经验，附来源）")
        groups = {}
        for it in self.advice.get("items", []):
            groups.setdefault(it.get("tag", "其他"), []).append(it)
        order = ["选岗", "行测", "申论", "时间管理", "心态", "复盘", "其他"]
        if not groups:
            p("advice.json 还没生成，先跑一次建议抓取。")
        for g in order + [k for k in groups if k not in order]:
            if g not in groups:
                continue
            txt.insert("end", "\n【%s】\n" % g, "h2")
            for it in groups[g]:
                p("· " + it.get("title", "") + "：" + it.get("content", ""))
                if it.get("source"):
                    start = txt.index("end-1c")
                    txt.insert("end", "  来源：" + it["source"] + "\n", "body")
                    tag = "src_" + str(abs(hash(it["source"])) % 100000)
                    txt.tag_add(tag, start, "end-1c")
                    txt.tag_configure(tag, foreground="#6E6E73", underline=True)
                    txt.tag_bind(tag, "<Button-1>", lambda e, u=it["source"]: webbrowser.open(u))
        txt.insert("end", "\n")
        txt.configure(state="disabled")

        self.refresh_next()

    def refresh_next(self):
        try:
            self.lbl_next.config(text=self._next_step())
        except Exception:
            pass

    # ---------- 设置 ----------
    def _build_settings(self):
        wrap = tk.Frame(self.tab_settings, bg=COLOR_BG)
        wrap.pack(fill="both", expand=True, padx=4, pady=4)

        card = self._card(wrap)
        card.pack(fill="x", pady=(0, 8))
        tk.Label(card, text="显示设置", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(14, 2))
        tk.Label(card, text="整体缩放会同时放大/缩小界面文字与列表行高，设置会自动保存，下次打开仍生效。",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w",
                 justify="left", wraplength=1000).pack(fill="x", padx=16, pady=(0, 10))

        row = tk.Frame(card, bg=COLOR_CARD)
        row.pack(fill="x", padx=16, pady=(0, 6))
        tk.Label(row, text="界面与字体缩放", bg=COLOR_CARD, fg="#3A3A3C",
                 font=FONT_S).pack(side="left")
        self.lbl_scale_val = tk.Label(row, text=f"{int(round(self.ui_scale * 100))}%",
                                      bg=COLOR_CARD, fg=COLOR_MAIN, font=FONT_B)
        self.lbl_scale_val.pack(side="right")

        self.scale_ui = tk.Scale(
            card, from_=80, to=180, orient="horizontal", resolution=5,
            showvalue=0, bg=COLOR_CARD, highlightthickness=0, bd=0,
            sliderlength=28, width=16, troughcolor="#E5E5EA", activebackground=COLOR_MAIN,
            command=self._on_scale_move)
        self.scale_ui.set(int(round(self.ui_scale * 100)))
        self.scale_ui.pack(fill="x", padx=16, pady=(0, 8))

        brow = tk.Frame(card, bg=COLOR_CARD)
        brow.pack(fill="x", padx=16, pady=(0, 16))
        for pct in (90, 100, 115, 130, 150):
            self._btn(brow, f"{pct}%", lambda p=pct: self._apply_ui_scale(p / 100.0),
                      "plain").pack(side="left", padx=3)
        self._btn(brow, "恢复默认 100%", lambda: self._apply_ui_scale(1.0),
                  "ghost").pack(side="left", padx=(14, 3))
        self.lbl_scale_hint = tk.Label(brow, text="拖动滑块可实时预览，松手后自动保存。",
                                       bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S)
        self.lbl_scale_hint.pack(side="left", padx=10)

        tcard2 = self._card(wrap)
        tcard2.pack(fill="x", pady=(0, 8))
        tk.Label(tcard2, text="学习时间与任务分配", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(14, 2))
        tk.Label(tcard2, text="导入资料的学习任务会按照每一天的真实可学时长来分配；"
                              "今天临时有变，也可以在「今日学习 → 调整今天时长」单独改今天。",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w",
                 justify="left", wraplength=1000).pack(fill="x", padx=16, pady=(0, 8))
        st = self.data.get("settings", {}) or {}
        trow = tk.Frame(tcard2, bg=COLOR_CARD)
        trow.pack(fill="x", padx=16, pady=(0, 6))
        tk.Label(trow, text="工作日每天可学", bg=COLOR_CARD, fg="#3A3A3C",
                 font=FONT_S).pack(side="left")
        self.sp_min_wd = tk.Spinbox(trow, from_=30, to=600, increment=10, width=6,
                                    font=FONT, relief="solid", bd=1)
        self.sp_min_wd.delete(0, "end")
        self.sp_min_wd.insert(0, int(st.get("minutes_weekday", 90)))
        self.sp_min_wd.pack(side="left", padx=(6, 4))
        tk.Label(trow, text="分钟", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        tk.Label(trow, text="　　周末每天可学", bg=COLOR_CARD, fg="#3A3A3C",
                 font=FONT_S).pack(side="left")
        self.sp_min_we = tk.Spinbox(trow, from_=30, to=900, increment=10, width=6,
                                    font=FONT, relief="solid", bd=1)
        self.sp_min_we.delete(0, "end")
        self.sp_min_we.insert(0, int(st.get("minutes_weekend", 180)))
        self.sp_min_we.pack(side="left", padx=(6, 4))
        tk.Label(trow, text="分钟", bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S).pack(side="left")
        self._btn(trow, "保存并重排任务", self._save_study_time, "primary").pack(side="left", padx=16)

        tip = self._card(wrap)
        tip.pack(fill="x")
        tk.Label(tip, text="学习台小窗", bg=COLOR_CARD, fg="#1D1D1F",
                 font=FONT_B, anchor="w").pack(fill="x", padx=16, pady=(14, 2))
        tk.Label(tip, text="「同步文稿 / 我的笔记 / 本讲要点」每个面板右上角都有「⇱ 弹出」："
                           "点一下就变成独立小窗，像 PS 面板一样可以拖到屏幕任何位置单独显示，"
                           "关掉小窗或点「吸附回去」就回到原位置。\n"
                           "视频左下有「⛶ 全屏」，双击画面或按 Esc 退出全屏；"
                           "视频下方的时间线可以直接点击或拖动跳转。",
                 bg=COLOR_CARD, fg=COLOR_MUTED, font=FONT_S, anchor="w",
                 justify="left", wraplength=1000).pack(fill="x", padx=16, pady=(0, 14))

    def _save_study_time(self):
        try:
            wd = max(30, min(600, int(self.sp_min_wd.get())))
            we = max(30, min(900, int(self.sp_min_we.get())))
        except Exception:
            messagebox.showwarning("数字不对", "请填 30 以上的整数分钟。")
            return
        st = self.data.setdefault("settings", {})
        st["minutes_weekday"] = wd
        st["minutes_weekend"] = we
        self._replan_imports(save=True)
        self._refresh_import_summary()
        self._toast(f"已保存：工作日 {wd} 分钟、周末 {we} 分钟，任务已重排", 2800)

    def _on_scale_move(self, val):
        pct = int(float(val))
        if hasattr(self, "lbl_scale_val"):
            self.lbl_scale_val.config(text=f"{pct}%")
        if getattr(self, "_applying_scale", False):
            return
        if getattr(self, "_scale_job", None):
            try:
                self.root.after_cancel(self._scale_job)
            except Exception:
                pass
        self._scale_job = self.root.after(
            260, lambda: self._apply_ui_scale(pct / 100.0))

    # ---------- 打开时长 ----------
    def _on_tab_change(self, _e=None):
        if not hasattr(self, "lbl_quick_title"):
            return
        cur = self.nb.select()
        if cur == str(self.tab_today):
            if getattr(self, "_quick_dirty", False):
                self.save_quick_note()
            self._refresh_today_lecture()
        elif cur == str(self.tab_prog):
            self.refresh_progress()
        elif cur == str(self.tab_notes):
            if not getattr(self, "_notes_loaded", False):
                self._load_notes()

    def _app_tick(self):
        now = time.time()
        self.app_sec += max(0, now - self._last_tick)
        self._last_tick = now
        mins = int(self.app_sec // 60)
        if mins > self.app_written:
            rec = self._day_record()
            rec["app"] = rec.get("app", 0) + (mins - self.app_written)
            self.app_written = mins
            save_json(DATA_FILE, self.data)
            self.refresh_header()
            if self.nb.index(self.nb.select()) == self.nb.index(self.tab_cal):
                self.refresh_calendar()
        if now - self._note_save_at >= 30:
            self._note_save_at = now
            if getattr(self, "_quick_dirty", False):
                self.save_quick_note()
            if getattr(self, "_study_dirty", False):
                self.save_study_note(True)
        self.root.after(20000, self._app_tick)

    def _flush_session(self):
        end = datetime.now()
        mins = int((end - self.session_start).total_seconds() // 60)
        if mins >= 1:
            self.data["sessions"].append({
                "date": self.today.isoformat(),
                "start": self.session_start.strftime("%H:%M"),
                "end": end.strftime("%H:%M"),
                "min": mins,
            })
            self.data["sessions"] = self.data["sessions"][-400:]

    def on_close(self):
        try:
            self.save_quick_note()
            self.save_study_note(True)
            if getattr(self, "_fs_win", None):
                try:
                    self._fs_win.destroy()
                except Exception:
                    pass
                self._fs_win = None
            self._save_resume_point()
            if self.video_pane:
                self.video_pane.release()
            rec = self._day_record()
            rec["checks"] = [bool(v.get()) for v in self.checks]
            rec["import_checks"] = {i: bool(v.get()) for i, v in getattr(self, "import_checks", [])}
            rec["q"] = self.ent_q.get().strip()
            rec["acc"] = self.ent_acc.get().strip()
            rec["note"] = self.txt_note.get("1.0", "end").strip()
            now = time.time()
            self.app_sec += max(0, now - self._last_tick)
            left = int(self.app_sec // 60) - self.app_written
            if left > 0:
                rec["app"] = rec.get("app", 0) + left
            self._flush_session()
            save_json(DATA_FILE, self.data)
        except Exception:
            pass

        act = self._ask_exit()
        if act == "study":
            self.nb.select(self.tab_today)
            self.timer_set(10)
            self.timer_toggle()
            self._toast("再学 10 分钟，开始", 2600)
            return
        if act == "stay":
            self.nb.select(self.tab_today)
            return
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
