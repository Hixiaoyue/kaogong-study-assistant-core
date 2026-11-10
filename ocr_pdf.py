# -*- coding: utf-8 -*-
"""扫描版 PDF 的 OCR：只处理 pdf_index.json 里标记 ocr=true 的文件。

- 渲染：pypdfium2，2 倍缩放（约 144 DPI）
- 识别：rapidocr-onnxruntime（中文）
- 断点：每页追加一行 JSON 到 <name>.part.jsonl，重跑自动跳过已完成页
- 输出：考公学习助手/资料/PDF全文/<科目>/<name>.ocr.txt
"""
import io
import json
import os
import sys
import time
import traceback

# 必须赶在 numpy / onnxruntime 之前限制线程，否则会吃满所有核，拖慢转写
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["ORT_NUM_THREADS"] = "1"

import pypdfium2 as pdfium

APP = r"C:\Users\Administrator\Desktop\考公学习助手"
INDEX = os.path.join(APP, "资料", "pdf_index.json")
ROOT = r"D:\BaiduNetdiskDownload\【44】2025花生国考行测系统班"


def log(msg):
    line = "%s %s" % (time.strftime("%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(os.path.join(APP, "资料", "ocr.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _transcribing_active(root, minutes=10):
    """转写是否还在跑：看有没有 10 分钟内有写入的 .srt.part"""
    now = time.time()
    for dirpath, _dirs, files in os.walk(os.path.join(APP, "转写")):
        for fn in files:
            if fn.endswith(".srt.part"):
                try:
                    if now - os.path.getmtime(os.path.join(dirpath, fn)) < minutes * 60:
                        return True
                except OSError:
                    pass
    return False


def _set_affinity(mask):
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.SetProcessAffinityMask(k32.GetCurrentProcess(), ctypes.c_size_t(mask))
    except Exception:
        pass


def _affinity_guard():
    """转写在跑时只用 4 个核，转写结束后自动放开全部核。"""
    low, high = 0x0F, (1 << (os.cpu_count() or 8)) - 1
    cur = None
    while True:
        want = low if _transcribing_active(APP) else high
        if want != cur:
            _set_affinity(want)
            log("CPU 亲和性 -> %s（转写%s）"
                % ("4 核" if want == low else "全部核", "进行中" if want == low else "已结束"))
            cur = want
        time.sleep(60)


def load_done(part):
    pages = {}
    if not os.path.exists(part):
        return pages
    with io.open(part, encoding="utf-8") as f:
        for line in f:
            try:
                rec = json.loads(line)
                pages[int(rec["p"])] = rec.get("t", "")
            except Exception:
                continue
    return pages


def main():
    # 与转写争抢时保持正常优先级，否则只能拿到零碎 CPU 时间，单页要等几十分钟
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x20)
    except Exception:
        pass
    import threading
    threading.Thread(target=_affinity_guard, daemon=True).start()
    import numpy as np
    from rapidocr_onnxruntime import RapidOCR
    try:
        ocr = RapidOCR(intra_op_num_threads=1)
    except TypeError:
        ocr = RapidOCR()

    data = json.load(io.open(INDEX, encoding="utf-8"))
    todo = [(k, v) for k, v in data.items() if v.get("ocr")]
    todo.sort(key=lambda kv: kv[1].get("pages", 0))
    log("待 OCR %d 个文件，共 %d 页" % (
        len(todo), sum(v.get("pages", 0) for _k, v in todo)))

    for key, rec in todo:
        src = os.path.join(ROOT, rec["file"])
        txt_path = rec.get("txt") or ""
        subj = os.path.basename(os.path.dirname(txt_path)) if txt_path else "其他"
        out_dir = os.path.join(APP, "资料", "PDF全文", subj)
        os.makedirs(out_dir, exist_ok=True)
        stem = os.path.splitext(os.path.basename(rec["file"]))[0]
        dst = os.path.join(out_dir, stem + ".ocr.txt")
        part = dst + ".part.jsonl"
        if os.path.exists(dst):
            log("[SKIP] 已有 OCR 结果 %s" % os.path.basename(dst))
            continue
        pages = load_done(part)
        log("开始 %s（%d 页，已完成 %d 页）" % (rec["file"], rec.get("pages", 0), len(pages)))
        try:
            doc = pdfium.PdfDocument(src)
            total = len(doc)
            with io.open(part, "a", encoding="utf-8") as f:
                for i in range(total):
                    pno = i + 1
                    if pno in pages:
                        continue
                    page = doc[i]
                    w, h = page.get_size()
                    k = min(1.6, 2200.0 / max(w, h))
                    img = np.asarray(page.render(scale=k).to_pil())[:, :, ::-1].copy()
                    t0 = time.time()
                    res, _ = ocr(img)
                    cost = time.time() - t0
                    text = "\n".join(x[1] for x in (res or []))
                    pages[pno] = text
                    f.write(json.dumps({"p": pno, "t": text}, ensure_ascii=False) + "\n")
                    f.flush()
                    if pno % 10 == 0 or pno == total:
                        log("  %s %d/%d 本页 %.1fs" % (stem[:26], pno, total, cost))
            body = "\n\n".join("===== 第 %d 页 =====\n%s" % (p, pages[p])
                               for p in sorted(pages))
            io.open(dst, "w", encoding="utf-8").write(
                "# 来源：%s\n# 页数：%d　OCR：%s\n%s"
                % (rec["file"], total, time.strftime("%Y-%m-%d %H:%M"), body))
            os.remove(part)
            rec["txt"] = dst
            rec["chars"] = len(body)
            rec["ocr"] = False
            rec["ocr_done"] = True
            json.dump(data, io.open(INDEX, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            log("[DONE] %s %d 页 %d 字" % (stem, total, len(body)))
        except Exception as e:
            log("[ERR] %s %s" % (rec["file"], e))
            log(traceback.format_exc()[-600:])
    log("OCR 全部结束")
    return 0


if __name__ == "__main__":
    sys.exit(main())
