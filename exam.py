# -*- coding: utf-8 -*-
"""全真模拟考 / 混版组卷 / 打印导出

- build_full_paper：某一年整套真题（全真模拟考）
- build_mixed_paper：按「模块 × 年份 × 抽取数」混抽成卷
- MockExamDialog：倒计时答题窗（自动收卷、模块耗时、交卷报告）
- export_print_html：导出可打印 HTML（试卷 + 答题卡 + 答案解析），浏览器 Ctrl+P 即可线下考
"""
import html as html_mod
import random
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QDialog, QGridLayout, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

MOD_NAMES = {"zz": "政治理论", "cs": "常识判断", "yy": "言语理解",
             "sl": "数量关系", "pd": "判断推理", "zl": "资料分析"}
MOD_ORDER = ["zz", "cs", "yy", "sl", "pd", "zl"]


def _mod_name(q):
    return MOD_NAMES.get(q.get("module", ""), q.get("module", "其它"))


def build_full_paper(questions, year):
    """整套卷：某一年全部题，按模块顺序排好。"""
    qs = [q for q in questions if str(q.get("year")) == str(year)]
    qs.sort(key=lambda q: MOD_ORDER.index(q["module"]) if q.get("module") in MOD_ORDER else 99)
    return qs


def build_mixed_paper(questions, plan):
    """混版卷：plan = [(module, year, count), ...]，逐格随机抽取后按模块排序。"""
    rng = random.Random()
    picked = []
    for mod, year, count in plan:
        pool = [q for q in questions
                if (not mod or q.get("module") == mod)
                and (not year or str(q.get("year")) == str(year))]
        rng.shuffle(pool)
        picked.extend(pool[:count])
    picked.sort(key=lambda q: (MOD_ORDER.index(q["module"]) if q.get("module") in MOD_ORDER else 99,
                               str(q.get("year"))))
    return picked


def paper_stats(questions):
    """按模块统计题数，供界面预览。"""
    out = {}
    for q in questions:
        m = _mod_name(q)
        out[m] = out.get(m, 0) + 1
    return out


# ---------------------------------------------------------------- 打印导出
def export_print_html(path, title, questions, minutes=120):
    """A4 打印卷：第一页起为试卷，分页后答题卡，再分页答案解析。"""
    esc = html_mod.escape
    css = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: "SimSun", "宋体", serif; color: #111; font-size: 11pt; line-height: 1.7; }
h1 { font-size: 17pt; text-align: center; margin: 0 0 2mm; }
.sub { text-align: center; color: #444; font-size: 10pt; margin-bottom: 6mm; }
.q { margin: 0 0 4.5mm; page-break-inside: avoid; }
.q .no { font-weight: bold; }
.opts { margin: 1mm 0 0 6mm; }
.opts div { margin: 0.5mm 0; }
.pagebreak { page-break-before: always; }
.card table { border-collapse: collapse; margin: 4mm auto; }
.card td { border: 1px solid #555; width: 17mm; height: 11mm; text-align: center;
           vertical-align: middle; font-size: 9pt; }
.card .num { font-weight: bold; display: block; }
.card .ab { letter-spacing: 3px; color: #555; }
.ans { font-size: 10pt; }
.ans .item { margin-bottom: 3.5mm; page-break-inside: avoid; }
.ans .key { font-weight: bold; }
.info { border: 1px solid #888; padding: 3mm 5mm; margin-bottom: 6mm; font-size: 10pt; }
"""
    parts = ['<!DOCTYPE html><html><head><meta charset="utf-8"><title>%s</title>'
             '<style>%s</style></head><body>' % (esc(title), css)]
    parts.append('<h1>%s</h1>' % esc(title))
    st = paper_stats(questions)
    parts.append('<div class="sub">共 %d 题　建议用时 %d 分钟　｜　%s　｜　生成于 %s</div>'
                 % (len(questions), minutes,
                    "　".join("%s %d" % (k, v) for k, v in st.items()),
                    datetime.now().strftime("%Y-%m-%d %H:%M")))
    parts.append('<div class="info">姓名：＿＿＿＿＿＿　准考证号：＿＿＿＿＿＿＿＿＿＿　'
                 '开始时间：＿＿：＿＿　结束时间：＿＿：＿＿<br>'
                 '注意：请在答题卡上填涂作答；每题只有一个正确答案。</div>')

    cur_mod = ""
    for i, q in enumerate(questions, 1):
        m = _mod_name(q)
        if m != cur_mod:
            cur_mod = m
            parts.append('<h3 style="margin:5mm 0 2mm;border-bottom:1px solid #999;'
                         'padding-bottom:1mm">%s</h3>' % esc(m))
        parts.append('<div class="q"><span class="no">%d.</span> %s' % (i, esc(q.get("q", ""))))
        parts.append('<div class="opts">')
        for j, opt in enumerate(q.get("o", [])):
            parts.append('<div>%s. %s</div>' % ("ABCD"[j], esc(str(opt))))
        parts.append('</div></div>')

    # 答题卡
    parts.append('<div class="pagebreak card"><h1>答题卡</h1><table>')
    cols = 5
    n = len(questions)
    rows = (n + cols * 5 - 1) // (cols * 5)
    for r in range(rows):
        parts.append('<tr>')
        for c in range(cols):
            for blk in range(5):
                idx = r + rows * (c * 5 + blk)
                if idx < n:
                    parts.append('<td><span class="num">%d</span>'
                                 '<span class="ab">Ⓐ Ⓑ Ⓒ Ⓓ</span></td>' % (idx + 1))
        parts.append('</tr>')
    parts.append('</table><div class="sub">用 2B 铅笔或签字笔填涂对应选项</div></div>')

    # 答案与解析
    parts.append('<div class="pagebreak ans"><h1>答案与解析</h1>')
    for i, q in enumerate(questions, 1):
        a = q.get("a", "")
        try:
            a_txt = "ABCD"[int(a)] if str(a).isdigit() else str(a)
        except Exception:
            a_txt = str(a)
        parts.append('<div class="item"><span class="key">%d. %s</span>　'
                     '<span style="color:#555">[%s · %s]</span><br>%s</div>'
                     % (i, esc(a_txt), esc(str(q.get("year", ""))), esc(_mod_name(q)),
                        esc(q.get("e", "") or "（无解析）")))
    parts.append('</div></body></html>')
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(parts))
    return path


# ---------------------------------------------------------------- 模考窗口
class MockExamDialog(QDialog):
    """全真模拟考：倒计时、可跳题、可改答案、到点自动收卷。
    on_finish(rec) 回调收卷记录（含模块正确率与耗时）。"""

    def __init__(self, parent, questions, minutes=120, title="全真模拟考", on_finish=None):
        super().__init__(parent)
        self.questions = questions
        self.minutes = minutes
        self.on_finish = on_finish
        self.idx = 0
        self.answers = {}          # idx -> 0..3
        self.submitted = False
        self.left = minutes * 60
        self.mod_sec = {}          # 模块名 -> 秒
        self._cur_mod = _mod_name(questions[0]) if questions else ""
        self._mod_start = self.left

        self.setWindowTitle("%s（%d 题 · %d 分钟）" % (title, len(questions), minutes))
        self.setMinimumSize(860, 620)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(14)

        # 左：题号导航
        nav = QScrollArea()
        nav.setFixedWidth(190)
        nav.setWidgetResizable(True)
        navw = QWidget()
        self.nav_grid = QGridLayout(navw)
        self.nav_grid.setSpacing(5)
        self.nav_btns = []
        cols = 5
        for i in range(len(questions)):
            b = QPushButton(str(i + 1))
            b.setFixedSize(30, 30)
            b.setProperty("class", "mini")
            b.clicked.connect(lambda _=False, k=i: self._goto(k))
            self.nav_grid.addWidget(b, i // cols, i % cols)
            self.nav_btns.append(b)
        nav.setWidget(navw)
        lay.addWidget(nav)

        # 右：答题区
        right = QVBoxLayout()
        top = QHBoxLayout()
        self.lbl_clock = QLabel("")
        self.lbl_clock.setProperty("class", "h2")
        top.addWidget(self.lbl_clock)
        top.addStretch(1)
        self.lbl_prog = QLabel("")
        self.lbl_prog.setProperty("class", "muted")
        top.addWidget(self.lbl_prog)
        self.lbl_mod = QLabel("")
        self.lbl_mod.setProperty("class", "chip")
        top.addWidget(self.lbl_mod)
        right.addLayout(top)

        self.lbl_q = QLabel("")
        self.lbl_q.setProperty("class", "h2")
        self.lbl_q.setWordWrap(True)
        right.addWidget(self.lbl_q)
        self.opt_btns = []
        for i in range(4):
            b = QPushButton("")
            b.setCheckable(True)
            b.setStyleSheet("text-align:left;padding:10px 14px;")
            b.clicked.connect(lambda _=False, k=i: self._pick(k))
            right.addWidget(b)
            self.opt_btns.append(b)
        right.addStretch(1)
        bot = QHBoxLayout()
        b = QPushButton("上一题")
        b.setProperty("class", "ghost")
        b.clicked.connect(lambda: self._goto(self.idx - 1))
        bot.addWidget(b)
        b = QPushButton("下一题")
        b.setProperty("class", "ghost")
        b.clicked.connect(lambda: self._goto(self.idx + 1))
        bot.addWidget(b)
        bot.addStretch(1)
        self.btn_submit = QPushButton("交卷")
        self.btn_submit.setProperty("class", "primary")
        self.btn_submit.clicked.connect(self._submit_manual)
        bot.addWidget(self.btn_submit)
        right.addLayout(bot)
        lay.addLayout(right, 1)

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        self._show_q()
        self._tick()

    # ---------- 基础交互 ----------
    def _acc_mod_time(self):
        """把上一模块停留的时长记入 mod_sec。"""
        spent = self._mod_start - self.left
        if spent > 0 and self._cur_mod:
            self.mod_sec[self._cur_mod] = self.mod_sec.get(self._cur_mod, 0) + spent
        self._mod_start = self.left

    def _tick(self):
        m, s = divmod(max(0, self.left), 60)
        self.lbl_clock.setText("⏱ %02d:%02d" % (m, s))
        self.lbl_clock.setStyleSheet("color:#ff6b6b;" if self.left <= 300 else "")
        if self.left <= 0:
            self._finish(auto=True)
            return
        self.left -= 1

    def _goto(self, k):
        if not (0 <= k < len(self.questions)):
            return
        self._acc_mod_time()
        self.idx = k
        self._show_q()

    def _pick(self, k):
        self.answers[self.idx] = k
        for i, b in enumerate(self.opt_btns):
            b.setChecked(i == k)
        self.nav_btns[self.idx].setProperty("class", "primary")
        self.nav_btns[self.idx].setStyleSheet("")
        self._refresh_nav()

    def _refresh_nav(self):
        for i, b in enumerate(self.nav_btns):
            done = i in self.answers
            b.setStyleSheet(("background:#2f81f7;color:#fff;" if i == self.idx else
                            "background:rgba(61,217,160,.35);" if done else ""))

    def _show_q(self):
        q = self.questions[self.idx]
        m = _mod_name(q)
        if m != self._cur_mod:
            self._acc_mod_time()
            self._cur_mod = m
        self.lbl_mod.setText(m)
        self.lbl_prog.setText("第 %d / %d 题　已答 %d" %
                              (self.idx + 1, len(self.questions), len(self.answers)))
        self.lbl_q.setText(q.get("q", ""))
        for i, b in enumerate(self.opt_btns):
            opts = q.get("o", [])
            b.setText("%s. %s" % ("ABCD"[i], opts[i]) if i < len(opts) else "")
            b.setVisible(i < len(opts))
            b.setChecked(self.answers.get(self.idx) == i)
        self._refresh_nav()

    # ---------- 收卷 ----------
    def _submit_manual(self):
        undone = len(self.questions) - len(self.answers)
        msg = "确定交卷？" + (f"\n还有 {undone} 题没答。" if undone else "")
        if QMessageBox.question(self, "交卷", msg) == QMessageBox.Yes:
            self._finish(auto=False)

    def _finish(self, auto):
        if self.submitted:
            return
        self.submitted = True
        self.timer.stop()
        self._acc_mod_time()
        correct = 0
        per = {}
        for i, q in enumerate(self.questions):
            m = _mod_name(q)
            d = per.setdefault(m, [0, 0])
            d[1] += 1
            try:
                ans = int(q.get("a"))
            except Exception:
                ans = -1
            if self.answers.get(i) == ans:
                correct += 1
                d[0] += 1
        total = len(self.questions)
        used = self.minutes * 60 - self.left
        rec = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "total": total, "correct": correct,
               "minutes_used": round(used / 60, 1),
               "auto": auto,
               "modules": {m: {"correct": v[0], "total": v[1],
                               "minutes": round(self.mod_sec.get(m, 0) / 60, 1)}
                           for m, v in per.items()}}
        lines = ["%s：%d/%d 对（%.0f%%）　用时 %.1f 分钟" %
                 (m, v["correct"], v["total"],
                  100.0 * v["correct"] / max(1, v["total"]), v["minutes"])
                 for m, v in rec["modules"].items()]
        head = ("⏰ 时间到，已自动收卷。\n\n" if auto else "")
        QMessageBox.information(
            self, "收卷报告",
            "%s得分 %d / %d（%.1f%%）　总用时 %.1f 分钟\n\n各模块：\n%s"
            % (head, correct, total, 100.0 * correct / max(1, total),
               used / 60.0, "\n".join(lines)))
        if self.on_finish:
            self.on_finish(rec)
        self.accept()

    def closeEvent(self, e):
        if not self.submitted:
            r = QMessageBox.question(self, "放弃考试", "还没交卷，现在退出不保留任何答案。确定退出？")
            if r != QMessageBox.Yes:
                e.ignore()
                return
            self.timer.stop()
        super().closeEvent(e)
