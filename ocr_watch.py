# -*- coding: utf-8 -*-
"""OCR 守护：ocr_pdf.py 意外退出会自动重启续跑，全部完成（退出码 0）才结束。

启动（后台独立进程）：
  python ocr_watch.py
停止：在 资料/ 下新建 stop_ocr.flag，或直接结束本进程
"""
import os
import subprocess
import sys
import time
from datetime import datetime

APP = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(APP, "资料", "ocr.log")
STOP = os.path.join(APP, "资料", "stop_ocr.flag")
PY = sys.executable


def log(msg):
    line = "%s [watch] %s" % (datetime.now().strftime("%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    fails = 0
    while True:
        if os.path.exists(STOP):
            log("发现 stop_ocr.flag，守护退出")
            return 0
        log("启动 ocr_pdf.py")
        p = subprocess.Popen([PY, os.path.join(APP, "ocr_pdf.py")], cwd=APP,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=0x00000008)  # DETACHED_PROCESS
        while p.poll() is None:
            time.sleep(30)
            if os.path.exists(STOP):
                log("发现 stop_ocr.flag，终止 OCR 并退出")
                try:
                    p.terminate()
                except Exception:
                    pass
                return 0
        if p.returncode == 0:
            log("OCR 正常结束")
            return 0
        fails += 1
        log("OCR 异常退出 code=%s（第 %d 次），10 秒后重启续跑" % (p.returncode, fails))
        time.sleep(10)


if __name__ == "__main__":
    sys.exit(main())
