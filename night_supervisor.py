# -*- coding: utf-8 -*-
"""通宵转写守护：3 路并行，挂了自动重启，全部完成或出现 stop.flag 才退出。

启动（后台独立进程）：
  python night_supervisor.py --shards 3 --threads 8 --model small
"""
import argparse
import os
import subprocess
import sys
import time
from datetime import datetime

APP = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(APP, "转写", "_logs")
STOP = os.path.join(LOG_DIR, "stop.flag")
PY = sys.executable


def log(msg):
    line = "%s %s" % (datetime.now().strftime("%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(os.path.join(LOG_DIR, "supervisor.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shards", type=int, default=3)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--model", default="small")
    args = ap.parse_args()

    os.makedirs(LOG_DIR, exist_ok=True)
    if os.path.exists(STOP):
        os.remove(STOP)
    procs = {}

    def start(k):
        logf = open(os.path.join(LOG_DIR, "shard%d.log" % k), "a", encoding="utf-8")
        p = subprocess.Popen(
            [PY, os.path.join(APP, "transcribe.py"), "--all",
             "--shard", "%d/%d" % (k, args.shards),
             "--threads", str(args.threads), "--model", args.model],
            cwd=APP, stdout=logf, stderr=subprocess.STDOUT,
            creationflags=0x00000008)  # DETACHED_PROCESS
        procs[k] = p
        log("启动 shard%d pid=%d" % (k, p.pid))

    for k in range(1, args.shards + 1):
        start(k)

    fails = {}
    while True:
        time.sleep(30)
        if os.path.exists(STOP):
            log("发现 stop.flag，结束守护并终止子进程")
            for p in procs.values():
                if p.poll() is None:
                    p.terminate()
            return 0
        alive = 0
        for k, p in list(procs.items()):
            if p.poll() is None:
                alive += 1
                continue
            if p.returncode == 0:
                log("shard%d 正常结束" % k)
                procs[k] = None
                continue
            fails[k] = fails.get(k, 0) + 1
            log("shard%d 异常退出 code=%s（第 %d 次），10 秒后重启续跑"
                % (k, p.returncode, fails[k]))
            time.sleep(10)
            start(k)
            alive += 1
        if alive == 0:
            log("全部 shard 结束")
            return 0


if __name__ == "__main__":
    sys.exit(main())
