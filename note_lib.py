# -*- coding: utf-8 -*-
"""ERRRC/kaogongzhentizhengliu 笔记库：索引与解析。

用法：
    python note_lib.py                # 在程序目录下生成 资料/真题笔记/索引.json
    python note_lib.py <库根目录>      # 指定解压后的仓库目录

笔记结构：YAML frontmatter（试卷/地区/年份/考点）+ 推理链/最快解法/易错点/母题抽象
+ 题干（可能含 <img>）/选项（✅ 标正确项）/官方解析。
"""
import io
import json
import os
import re
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
LIB_DIR = os.path.join(ROOT, "资料", "真题笔记")
INDEX_PATH = os.path.join(LIB_DIR, "索引.json")
SECTIONS = ("10-真题", "20-考点", "15-材料")


def _read(path):
    return io.open(path, encoding="utf-8", errors="replace").read()


def _frontmatter(text):
    meta = {}
    m = re.match(r"---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return meta, text
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip().strip('"').strip("'")
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
        meta[k.strip()] = v
    return meta, text[m.end():]


def strip_md(s):
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"<img[^>]*>", "", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</p>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = (s.replace("**", "").replace("&nbsp;", " ").replace("&lt;", "<")
         .replace("&gt;", ">").replace("&amp;", "&"))
    s = re.sub(r"^[>\s]+", "", s, flags=re.M)
    return s.strip()


def _section(body, name):
    m = re.search(r"#{2,4}\s*" + re.escape(name) + r"\s*\n(.*?)(?=\n#{2,4}\s|\Z)", body, re.S)
    return m.group(1) if m else ""


def _images(body, rel):
    out = []
    for m in re.finditer(r'src="([^"]+)"', body):
        out.append(m.group(1))
    for m in re.finditer(r"!\[\[([^\]]+?)\]\]", body):
        out.append(m.group(1))
    for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", body):
        out.append(m.group(1))
    base = os.path.dirname(rel)
    seen, res = set(), []
    for p in out:
        p = p.replace("\\", "/").strip()
        full = os.path.normpath(os.path.join(base, p)) if not p.startswith("90-") else p
        full = full.replace("\\", "/").lstrip("./")
        if full not in seen:
            seen.add(full)
            res.append(full)
    return res


def parse_note(text, rel):
    meta, body = _frontmatter(text)
    m = re.search(r"^#\s+(.+)$", body, re.M)
    title = strip_md(m.group(1)) if m else os.path.splitext(os.path.basename(rel))[0]
    if not title:
        title = meta.get("考点", "") or os.path.splitext(os.path.basename(rel))[0]
    opts = []
    for line in strip_md(_section(body, "选项")).splitlines():
        line = line.strip()
        mm = re.match(r"([A-D])[.、]\s*(.*)", line)
        if mm:
            ok = "✅" in line
            opts.append({"k": mm.group(1), "t": mm.group(2).replace("✅", "").strip(), "ok": ok})
    ans = next((o["k"] for o in opts if o["ok"]), "")
    if not ans:
        mm = re.search(r"故选\s*([A-D])", body)
        ans = mm.group(1) if mm else ""
    parts = {
        "qid": meta.get("qid", ""),
        "paper": meta.get("试卷", ""),
        "region": meta.get("地区", ""),
        "year": meta.get("年份", ""),
        "topic": meta.get("考点", "") or title,
        "tags": meta.get("tags", []),
        "title": title,
        "question": strip_md(_section(body, "题干")),
        "options": opts,
        "answer": ans,
        "reasoning": strip_md(_section(body, "推理链")),
        "fast": strip_md(_section(body, "最快解法")),
        "traps": strip_md(_section(body, "易错点")),
        "abstract": strip_md(_section(body, "母题抽象")),
        "analysis": strip_md(_section(body, "官方解析")) or strip_md(_section(body, "解析")),
        "images": _images(body, rel),
        "body": strip_md(body),
    }
    return parts


def build_index(root=None, out_path=None):
    root = root or LIB_DIR
    out_path = out_path or os.path.join(root, "索引.json")
    items = []
    t0 = time.time()
    for base in SECTIONS:
        base_dir = os.path.join(root, base)
        if not os.path.isdir(base_dir):
            continue
        for dirpath, _dirnames, filenames in os.walk(base_dir):
            for fn in filenames:
                if not fn.lower().endswith(".md"):
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, root).replace("\\", "/")
                try:
                    text = _read(full)
                except Exception:
                    continue
                meta, body = _frontmatter(text)
                m = re.search(r"^#\s+(.+)$", body, re.M)
                title = strip_md(m.group(1)) if m else os.path.splitext(fn)[0]
                parts = rel.split("/")
                module = parts[1] if len(parts) > 2 else ""
                kind = {"10-真题": "真题", "20-考点": "考点", "15-材料": "材料"}.get(base, "笔记")
                ans = ""
                if kind == "真题":
                    mm = re.search(r"✅", _section(body, "选项")) or re.search(r"故选\s*([A-D])", body)
                    ans = next((ln.strip()[0] for ln in strip_md(_section(body, "选项")).splitlines()
                                if "✅" in ln and ln.strip()), "")
                items.append({
                    "id": meta.get("qid", "") or os.path.splitext(fn)[0],
                    "kind": kind,
                    "module": module,
                    "title": title or os.path.splitext(fn)[0],
                    "topic": meta.get("考点", "") or title,
                    "year": str(meta.get("年份", "")),
                    "region": str(meta.get("地区", "")),
                    "paper": str(meta.get("试卷", "")),
                    "answer": ans,
                    "path": rel,
                    "img": bool(re.search(r"<img|!\[", body)),
                })
    data = {"built": time.strftime("%Y-%m-%d %H:%M"), "root": root,
            "count": len(items), "items": items}
    io.open(out_path, "w", encoding="utf-8").write(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print("INDEX_OK", out_path, "items=", len(items), "seconds=", round(time.time() - t0, 1))
    return data


def load_index(path=None, root=None):
    path = path or os.path.join(root or LIB_DIR, "索引.json")
    if not os.path.exists(path):
        return None
    try:
        return json.load(io.open(path, encoding="utf-8"))
    except Exception:
        return None


def read_note(root, rel):
    full = os.path.join(root, rel.replace("/", os.sep))
    return parse_note(_read(full), rel)


if __name__ == "__main__":
    import sys
    build_index(sys.argv[1] if len(sys.argv) > 1 else None)
