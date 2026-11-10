# -*- coding: utf-8 -*-
"""重新生成课程索引 course_index.json

用法：
  1) 直接双击「更新课程索引.bat」；或
  2) python 生成课程索引.py "D:\\你的课程根目录"

规则：
  - 不传参数时，优先用现有 course_index.json 里的 root，否则用下面的 DEFAULT_ROOT。
  - 视频按“科目文件夹 + 第 N 讲”识别；新增的科目文件夹会自动识别成新科目。
  - 随堂笔记按“同一科目文件夹 + 第 N 讲 + 文件名含‘笔记’”自动配对。
  - 已学记录存在 data.json 里，按视频相对路径记账，重新生成索引不会丢进度。
"""
import io
import json
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "course_index.json")
DEFAULT_ROOT = r"D:\BaiduNetdiskDownload\【44】2025花生国考行测系统班"

CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
      "十": 10, "十一": 11, "十二": 12, "十三": 13, "十四": 14, "十五": 15, "十六": 16,
      "十七": 17, "十八": 18, "十九": 19, "二十": 20, "二十一": 21, "二十二": 22}

TITLES = {
    "资料分析": {
        1: "实用速算技巧：尾数法·高位叠加·小分互换·拆分法",
        2: "速算训练 + 资料分析读题顺序",
        3: "ABRX 类之 A（基期）",
        4: "ABRX 类之 R（增长率）",
        5: "比重类：现期比重与基期比重",
        6: "两期比重变化：趋势判断与比重差",
        7: "比较类：双线法与比值比较",
        8: "盐水类：混合思维与十字交叉",
        9: "平均倍数类：平均数·倍数·年均增长",
        10: "特殊考点：拉动增长·贡献率·容斥 + 综合分析坑",
    },
    "资料分析速算": {
        1: "截位直除与拆分法",
        2: "百化分与特殊分数",
        3: "小分互换（上）",
        4: "小分互换（下）",
        5: "乘法速算与估算",
        6: "增长率速算",
        7: "比重与平均数速算",
        8: "综合速算训练（一）",
        9: "综合速算训练（二）",
        10: "综合速算训练（三）",
        11: "综合速算训练（四）",
        12: "限时速算总测验",
    },
    "判断推理-逻辑": {
        1: "逻辑基础：命题四种形式·传递规则·真假判断",
        2: "归因论证：对比实验与另有他因",
        3: "论证模型：盐水·容斥·人数人次·乘积",
        4: "严谨逻辑关系：A 且非 B 质疑 A→B",
        5: "论证结构：论点论据与加强削弱",
        6: "削弱加强专项训练（一）",
        7: "增加/反向论据与力度比较",
        8: "削弱加强专项训练（二）",
        9: "翻译推理：等价推出与必要条件",
        10: "翻译推理：逆推·两难·范畴推理",
        11: "分析推理：真假话（矛盾·假设·代入）",
        12: "分析推理：赋值·极限·特殊模型",
    },
    "判断推理-图形": {
        1: "图形推理：位置与样式规律",
        2: "图形推理：属性与数量规律",
        3: "图形推理：数量规律强化",
        4: "图形推理：立体与截面",
        5: "图形推理：综合训练",
    },
    "判断推理-定义": {1: "定义判断：解题原则与提问方式", 2: "定义判断：关键词与选项辨析"},
    "判断推理-类比": {1: "类比推理：常见关系", 2: "类比推理：语义语法与综合"},
    "言语理解-片段": {
        1: "片段阅读概述：结构分析与高频词",
        2: "中心理解：主题词与行文脉络",
        3: "中心理解：总分与分总结构",
        4: "选项分析：两出处六有误",
        5: "细节判断",
        6: "标题选择与意图判断",
        7: "语句排序与语句衔接",
        8: "片段阅读综合训练",
    },
    "言语理解-逻辑填空": {
        1: "语境分析：对应关系",
        2: "词语辨析：实词",
        3: "词语辨析：成语（一）",
        4: "词语辨析：成语（二）",
        5: "关联词与固定搭配",
        6: "逻辑填空综合训练（一）",
        7: "逻辑填空综合训练（二）",
    },
    "数量关系": {
        1: "和差倍比与方程法", 2: "工程问题", 3: "余数、平方数与等差数列",
        4: "整除问题和合作完工", 5: "容斥问题", 6: "溶液问题与十字交叉法",
        7: "经济利润问题", 8: "经济利润之函数最值、增长相关", 9: "最值问题与构造",
        10: "周期循环与日期星期", 11: "平均数与年龄问题", 12: "立体几何与特殊几何",
        13: "基础排列组合", 14: "基础概率", 15: "相邻/不相邻与环形排列",
        16: "定序、相同元素分配、错位与重复排列", 17: "平均分堆与特殊概率",
        18: "行程问题（一）", 19: "行程问题（二）", 20: "趣味杂题",
        21: "高频题型串讲", 22: "数量关系总复习",
    },
    "数字推理": {1: "数字推理：基础数列与多级数列", 2: "数字推理：分数、递推与数阵"},
}

# key, 显示名, 课程文件夹, 一句话说明
SUBJECTS = [
    ("zl", "资料分析", "资料分析", "提分最快，先学完这 10 讲 + 速算专项"),
    ("zl_ss", "资料分析速算", "资料分析速算", "配合资料分析，每次做题前 10 分钟速算"),
    ("pd_lj", "判断推理·逻辑", "判断推理", "逻辑 12 讲，题量最大的一块"),
    ("pd_tt", "判断推理·图推", "判断推理", "图形推理 5 讲，练成条件反射"),
    ("pd_dy", "判断推理·定义", "判断推理", "定义判断 2 讲"),
    ("pd_lb", "判断推理·类比", "判断推理", "类比推理 2 讲"),
    ("yy_pd", "言语·片段阅读", "言语理解", "片段阅读 8 讲"),
    ("yy_ljtk", "言语·逻辑填空", "言语理解", "逻辑填空 7 讲"),
    ("sl", "数量关系", "数量关系", "22 讲，只挑高频 8—10 讲学"),
    ("sztl", "数字推理", "数字推理", "河南不考，可跳过"),
    ("mind", "思维导图复盘", "思维导图", "复习用，15 分钟一个，倍速看"),
]

PART_FILTER = {
    "pd_lj": ("逻辑部分", "判断推理-逻辑"),
    "pd_tt": ("图推部分", "判断推理-图形"),
    "pd_dy": ("定义部分", "判断推理-定义"),
    "pd_lb": ("类比部分", "判断推理-类比"),
    "yy_pd": ("片段阅读", "言语理解-片段"),
    "yy_ljtk": ("逻辑填空", "言语理解-逻辑填空"),
}


def cn2int(s):
    return int(s) if s.isdigit() else CN.get(s, 0)


def parse_lecture(fn):
    m = re.search(r"第([一二三四五六七八九十\d]+)讲", fn)
    return cn2int(m.group(1)) if m else 0


def scan(root):
    videos, pdfs = {}, []
    for cur, _dirs, files in os.walk(root):
        rel = os.path.relpath(cur, root)
        rel = "" if rel == "." else rel
        for fn in sorted(files):
            ext = os.path.splitext(fn)[1].lower()
            if ext in (".mp4", ".mkv", ".avi", ".flv", ".mov", ".wmv"):
                videos.setdefault(rel.split(os.sep)[0], []).append((fn, os.path.relpath(
                    os.path.join(cur, fn), root)))
            elif ext == ".pdf":
                pdfs.append((rel, fn, os.path.relpath(os.path.join(cur, fn), root)))
    return videos, pdfs


def build(root):
    videos, pdfs = scan(root)
    index = {"root": root, "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
             "subjects": []}
    used_video, used_pdf = set(), set()

    for key, name, folder, desc in SUBJECTS:
        vids = list(videos.get(folder, []))
        if folder in ("判断推理", "言语理解"):
            part, title_key = PART_FILTER[key]
            vids = [(fn, rp) for fn, rp in vids if part in fn]
        else:
            title_key = folder
        items = []
        if folder == "思维导图":
            for d, lst in videos.items():
                if d.startswith("思维导图") and d != folder:
                    vids.extend(lst)
            for fn, rp in vids:
                t = re.sub(r"^20\d{6}", "", os.path.splitext(fn)[0])
                items.append({"no": 0, "part": "", "title": t, "video": rp,
                              "notes": "", "mins": 40})
                used_video.add(rp)
        else:
            for fn, rp in vids:
                if "复盘" in fn:
                    continue
                no = parse_lecture(fn)
                if folder == "资料分析速算" and ("第3讲上" in fn or "第3讲下" in fn):
                    part = "上" if "第3讲上" in fn else "下"
                    items.append({"no": 3, "part": part,
                                  "title": TITLES["资料分析速算"][3 if part == "上" else 4],
                                  "video": rp, "notes": "", "mins": 60})
                else:
                    items.append({"no": no, "part": "",
                                  "title": TITLES.get(title_key, {}).get(no, f"第 {no} 讲"),
                                  "video": rp, "notes": "", "mins": 120})
                used_video.add(rp)
            items.sort(key=lambda x: (x["no"], x["part"]))
            for it in items:
                if it["no"] <= 0:
                    continue
                for rel, fn, rp in pdfs:
                    if rel.startswith(folder) and "笔记" in fn and parse_lecture(fn) == it["no"]:
                        it["notes"] = rp
                        used_pdf.add(rp)
                        break

        docs = [{"name": fn, "path": rp} for rel, fn, rp in pdfs
                if rel.startswith(folder) and rp not in used_pdf]
        if items or docs:
            index["subjects"].append({"key": key, "name": name, "desc": desc,
                                      "items": items, "docs": docs})

    # 兜底：新增的文件夹自动成科，避免漏掉后面补充的课程
    covered = {s[2] for s in SUBJECTS}
    extra_v = {}
    for folder, lst in videos.items():
        if folder and folder not in covered:
            extra_v.setdefault(folder, []).extend(lst)
    extra_p = {}
    for rel, fn, rp in pdfs:
        top = rel.split(os.sep)[0] if rel else ""
        if top and top not in covered:
            extra_p.setdefault(top, []).append((fn, rp))
    extra_keys = sorted(set(extra_v) | set(extra_p))
    for i, folder in enumerate(extra_keys, 1):
        items = []
        for fn, rp in sorted(extra_v.get(folder, [])):
            no = parse_lecture(fn)
            items.append({"no": no, "part": "",
                          "title": os.path.splitext(fn)[0],
                          "video": rp, "notes": "", "mins": 120})
        items.sort(key=lambda x: (x["no"], x["title"]))
        docs = [{"name": fn, "path": rp} for fn, rp in extra_p.get(folder, [])]
        index["subjects"].append({"key": "extra%d" % i, "name": folder,
                                  "desc": "自动识别的新增科目", "items": items, "docs": docs})

    return index


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else None
    if not root and os.path.exists(OUT):
        try:
            with io.open(OUT, encoding="utf-8") as f:
                root = json.load(f).get("root")
        except Exception:
            root = None
    root = root or DEFAULT_ROOT
    if not os.path.isdir(root):
        print("找不到课程目录：", root)
        sys.exit(1)

    index = build(root)
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)

    total = sum(len(s["items"]) for s in index["subjects"])
    print("科目", len(index["subjects"]), "讲次", total)
    for s in index["subjects"]:
        print("  %-16s 讲次%3d  其他文档%2d" % (s["name"], len(s["items"]), len(s["docs"])))
    print("已写入", OUT)


if __name__ == "__main__":
    main()
