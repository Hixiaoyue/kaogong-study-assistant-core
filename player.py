# -*- coding: utf-8 -*-
"""内嵌视频播放器（VLC）。

VLC 未安装或 python-vlc 缺失时不会崩溃：available=False，
界面自行显示“用系统播放器打开”的兜底按钮。
"""
import os
import tkinter as tk

VLC_PATHS = [
    r"C:\Program Files\VideoLAN\VLC",
    r"C:\Program Files (x86)\VideoLAN\VLC",
]


def _ensure_vlc_path():
    """把 VLC 安装目录塞进 PATH，让 python-vlc 能找到 libvlc.dll。"""
    for p in VLC_PATHS:
        dll = os.path.join(p, "libvlc.dll")
        if os.path.exists(dll):
            if p not in os.environ.get("PATH", ""):
                os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")
            return p
    return ""


def has_vlc():
    try:
        _ensure_vlc_path()
        import vlc  # noqa: F401
        return True
    except Exception:
        return False


class VideoPane(tk.Frame):
    """16:9 视频区 + 播放控制。on_time(ms, dur_ms) 每 400ms 回调一次。"""

    def __init__(self, master, on_time=None, on_state=None):
        super().__init__(master, bg="#0b0f14")
        self.on_time = on_time
        self.on_state = on_state
        self.available = False
        self.err = ""
        self.player = None
        self.instance = None
        self._rate = 1.0
        self._last_state = None

        self.video = tk.Frame(self, bg="#000000")
        self.video.pack(fill="both", expand=True)
        self.video.bind("<Configure>", self._fit)
        self.lbl_tip = tk.Label(self, text="", bg="#0b0f14", fg="#9aa4b2",
                                font=("Microsoft YaHei UI", 10), justify="center")
        self.lbl_tip.place(relx=0.5, rely=0.5, anchor="center")

        try:
            _ensure_vlc_path()
            import vlc
            self._vlc = vlc
            self.instance = vlc.Instance(["--no-video-title-show", "--quiet", "--no-osd"])
            self.player = self.instance.media_player_new()
            self.available = True
        except Exception as e:
            self.err = str(e)
            self.lbl_tip.config(
                text="未检测到 VLC 播放器\n\n请安装 64 位 VLC 后重启程序\n"
                     "（设置→应用→安装 VideoLAN.VLC），\n"
                     "或点下面「用系统播放器打开」先看视频。")
        self._poll()

    # ---------- 基础 ----------
    def _fit(self, _e=None):
        if self.available and self.player and self.video.winfo_id():
            try:
                self.player.set_hwnd(self.video.winfo_id())
            except Exception:
                pass

    def load(self, path, start_ms=0):
        if not self.available:
            return False
        is_url = str(path).startswith(("http://", "https://", "rtsp://", "rtmp://"))
        if not is_url and not os.path.exists(path):
            self.lbl_tip.config(text="文件不存在：\n" + path)
            self.lbl_tip.place(relx=0.5, rely=0.5, anchor="center")
            return False
        try:
            media = self.instance.media_new(path)
            self.player.set_media(media)
            self._fit()
            self.player.play()
            if start_ms and start_ms > 2000:
                # 等 VLC 起身再跳，否则跳不过去
                self.after(1200, lambda: self.seek_ms(start_ms))
            self.lbl_tip.place_forget()
            return True
        except Exception as e:
            self.err = str(e)
            self.lbl_tip.config(text="播放失败：" + str(e))
            self.lbl_tip.place(relx=0.5, rely=0.5, anchor="center")
            return False

    def toggle(self):
        if not self.available:
            return
        if self.player.is_playing():
            self.player.pause()
        else:
            self.player.play()

    def play(self):
        if self.available:
            self.player.play()

    def pause(self):
        if self.available:
            self.player.pause()

    def stop(self):
        if self.available:
            try:
                self.player.stop()
            except Exception:
                pass

    def seek_ms(self, ms):
        if self.available:
            try:
                self.player.set_time(int(max(0, ms)))
            except Exception:
                pass

    def seek_ratio(self, r):
        if self.available:
            try:
                self.player.set_position(max(0.0, min(1.0, float(r))))
            except Exception:
                pass

    def position_ms(self):
        if self.available:
            try:
                return max(0, int(self.player.get_time()))
            except Exception:
                return 0
        return 0

    def duration(self):
        if self.available:
            try:
                d = int(self.player.get_length())
                return d if d > 0 else 0
            except Exception:
                return 0
        return 0

    def set_rate(self, x):
        if self.available:
            try:
                self.player.set_rate(float(x))
                self._rate = float(x)
            except Exception:
                pass

    def get_rate(self):
        return self._rate

    def is_playing(self):
        if not self.available:
            return False
        try:
            return bool(self.player.is_playing())
        except Exception:
            return False

    def release(self):
        if self.available:
            try:
                self.player.stop()
                self.player.release()
                self.instance.release()
            except Exception:
                pass
            self.available = False

    # ---------- 轮询 ----------
    def _poll(self):
        if self.available and self.on_time:
            try:
                ms = self.position_ms()
                dur = self.duration()
                st = self.player.get_state()
                if st != self._last_state:
                    self._last_state = st
                    if self.on_state:
                        self.on_state(st)
                self.on_time(ms, dur)
            except Exception:
                pass
        try:
            self.after(400, self._poll)
        except Exception:
            pass
