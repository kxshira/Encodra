"""FFmpeg subprocess worker thread."""

import re
import subprocess
import sys

from PyQt6.QtCore import QThread, pyqtSignal

from .media import parse_ffmpeg_time


class FFmpegWorker(QThread):
    progress = pyqtSignal(float, str, float, float)
    output = pyqtSignal(str)
    finished_signal = pyqtSignal(int, str)
    duration_found = pyqtSignal(float)

    def __init__(self, cmd: list, duration: float = 0):
        super().__init__()
        self.cmd = cmd
        self.duration = duration
        self._process = None
        self._running = True

    def run(self):
        try:
            self._process = subprocess.Popen(
                self.cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                universal_newlines=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            time_re = re.compile(r'time=(\d+:\d+:\d+\.\d+)')
            speed_re = re.compile(r'speed=\s*([\d.]+)x')
            bitrate_re = re.compile(r'bitrate=\s*([\d.]+)([kM]?bits/s)')
            dur_re = re.compile(r'Duration:\s*(\d+:\d+:\d+\.\d+)')

            for line in self._process.stdout:
                if not self._running:
                    self._process.terminate()
                    break
                line = line.strip()
                self.output.emit(line)
                if self.duration == 0:
                    m = dur_re.search(line)
                    if m:
                        self.duration = self._parse_time(m.group(1))
                        self.duration_found.emit(self.duration)
                m_t = time_re.search(line)
                m_s = speed_re.search(line)
                m_b = bitrate_re.search(line)
                if m_t:
                    cur = self._parse_time(m_t.group(1))
                    if self.duration > 0:
                        pct = min((cur / self.duration) * 100, 100)
                        spd = float(m_s.group(1)) if m_s else 0
                        eta = ((self.duration - cur) / spd) if spd > 0 else 0
                        br = float(m_b.group(1)) if m_b else 0
                        self.progress.emit(pct, f"{spd:.2f}x", eta, br)
            self._process.wait()
            code = self._process.returncode
            if not self._running:
                msg = "Stopped."
            elif code == 0:
                msg = "Encoding complete."
            else:
                msg = f"FFmpeg exited with code {code}."
            self.finished_signal.emit(code, msg)
        except FileNotFoundError:
            self.finished_signal.emit(-1, "FFmpeg not found!")
        except Exception as e:
            self.finished_signal.emit(-1, str(e))

    def stop(self):
        self._running = False
        if self._process:
            try:
                self._process.terminate()
            except Exception:
                pass

    _parse_time = staticmethod(parse_ffmpeg_time)
