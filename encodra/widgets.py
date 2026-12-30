"""Custom widgets: drop zone and trim timeline."""

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF
from PyQt6.QtGui import (
    QBrush, QColor, QDragEnterEvent, QDropEvent, QFont,
    QLinearGradient, QPainter, QPen, QPolygonF,
)
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

class DropZone(QFrame):
    fileDropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(78)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label = QLabel("📁")
        self.icon_label.setFont(QFont("Segoe UI Emoji", 28))
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.icon_label)
        self.title_label = QLabel("Drop media files here")
        self.title_label.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet("color: #ececf1;")
        layout.addWidget(self.title_label)
        self.file_label = QLabel("")
        self.file_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.file_label.setWordWrap(True)
        self.file_label.setStyleSheet("color: #a78bfa; font-size: 12px; margin-top: 4px;")
        layout.addWidget(self.file_label)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            self.setStyleSheet(
                "QFrame#dropZone { background-color: #7c66e822;"
                " border: 2px dashed #8b7cf6; border-radius: 12px; }")
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.setStyleSheet("")

    def dropEvent(self, event: QDropEvent):
        self.setStyleSheet("")
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            self.set_file(path)
            self.fileDropped.emit(path)

    def set_file(self, path: str):
        self.file_label.setText(f"✓ {Path(path).name}")
        self.title_label.setText("File loaded")
        self.icon_label.setText("🎬")

    def clear(self):
        self.file_label.setText("")
        self.title_label.setText("Drop media files here")
        self.icon_label.setText("📁")


# ─── Timeline Widget ──────────────────────────────────────────────────────────

class TimelineWidget(QWidget):
    position_changed = pyqtSignal(float)
    in_changed = pyqtSignal(float)
    out_changed = pyqtSignal(float)

    BAR_MARGIN = 18
    BAR_HEIGHT = 30
    HANDLE_W = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self.duration = 0.0
        self.position = 0.0
        self.in_point = 0.0
        self.out_point = 0.0
        self._dragging = None
        self.setFixedHeight(52)
        self.setMinimumWidth(200)
        self.setMouseTracking(True)

    def set_duration(self, d: float):
        self.duration = d
        self.out_point = d
        self.update()

    def set_position(self, p: float):
        self.position = max(0, min(p, self.duration))
        self.update()

    def set_in(self, t: float):
        self.in_point = max(0, min(t, self.out_point))
        self.update()

    def set_out(self, t: float):
        self.out_point = max(self.in_point, min(t, self.duration))
        self.update()

    def reset_cut(self):
        self.in_point = 0.0
        self.out_point = self.duration
        self.update()

    def _time_to_x(self, t: float) -> float:
        if self.duration <= 0:
            return self.HANDLE_W
        pad = self.HANDLE_W
        return pad + (t / self.duration) * (self.width() - 2 * pad)

    def _x_to_time(self, x: float) -> float:
        if self.duration <= 0:
            return 0
        pad = self.HANDLE_W
        ratio = (x - pad) / (self.width() - 2 * pad)
        return max(0, min(ratio * self.duration, self.duration))

    def _hit_test(self, pos) -> str:
        bar_y = self.BAR_MARGIN
        bar_h = self.BAR_HEIGHT
        in_x = self._time_to_x(self.in_point)
        out_x = self._time_to_x(self.out_point)

        in_rect = QRectF(in_x - 7, bar_y - 4, 14, bar_h + 8)
        out_rect = QRectF(out_x - 7, bar_y - 4, 14, bar_h + 8)

        if in_rect.contains(pos):
            return "in"
        if out_rect.contains(pos):
            return "out"
        if QRectF(self.HANDLE_W, bar_y, self.width() - 2 * self.HANDLE_W, bar_h).contains(pos):
            return "bar"
        return ""

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.duration <= 0:
            return
        hit = self._hit_test(event.position())
        if hit in ("in", "out", "bar"):
            self._dragging = hit
            if hit == "bar":
                t = self._x_to_time(event.position().x())
                self.position = t
                self.position_changed.emit(t)
            self.update()

    def mouseMoveEvent(self, event):
        if self.duration <= 0:
            return
        if self._dragging == "bar":
            t = self._x_to_time(event.position().x())
            self.position = t
            self.position_changed.emit(t)
            self.update()
        elif self._dragging == "in":
            t = self._x_to_time(event.position().x())
            self.in_point = max(0, min(t, self.out_point - 0.01))
            self.in_changed.emit(self.in_point)
            self.update()
        elif self._dragging == "out":
            t = self._x_to_time(event.position().x())
            self.out_point = max(self.in_point + 0.01, min(t, self.duration))
            self.out_changed.emit(self.out_point)
            self.update()
        else:
            hit = self._hit_test(event.position())
            if hit in ("in", "out"):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif hit == "bar":
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event):
        self._dragging = None

    def mouseDoubleClickEvent(self, event):
        if self.duration <= 0:
            return
        hit = self._hit_test(event.position())
        if hit == "bar":
            t = self._x_to_time(event.position().x())
            self.position = t
            self.position_changed.emit(t)

    @staticmethod
    def _fmt(t: float) -> str:
        if t < 0:
            t = 0
        h = int(t // 3600)
        m = int((t % 3600) // 60)
        s = t % 60
        if h > 0:
            return f"{h}:{m:02d}:{s:05.2f}"
        return f"{m}:{s:05.2f}"

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        bar_y = self.BAR_MARGIN
        bar_h = self.BAR_HEIGHT
        pad = self.HANDLE_W
        bar_w = w - 2 * pad

        # Background bar
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#161b22"))
        p.drawRoundedRect(pad, bar_y, bar_w, bar_h, 6, 6)

        if self.duration <= 0:
            p.setPen(QColor("#484f58"))
            p.setFont(QFont("Segoe UI", 11))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Load a file to see timeline")
            p.end()
            return

        # Selection region
        in_x = self._time_to_x(self.in_point)
        out_x = self._time_to_x(self.out_point)
        sel_w = max(out_x - in_x, 0)

        if sel_w > 1:
            grad = QLinearGradient(in_x, 0, out_x, 0)
            grad.setColorAt(0, QColor("#1f6feb55"))
            grad.setColorAt(0.5, QColor("#58a6ff44"))
            grad.setColorAt(1, QColor("#1f6feb55"))
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(QRectF(in_x, bar_y, sel_w, bar_h), 4, 4)

            # Selection border
            p.setPen(QPen(QColor("#58a6ff66"), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(in_x, bar_y, sel_w, bar_h), 4, 4)

        # In handle
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f0883e"))
        p.drawRoundedRect(QRectF(in_x - 4, bar_y - 2, 8, bar_h + 4), 3, 3)
        tri_in = QPolygonF([QPointF(in_x, bar_y - 7), QPointF(in_x - 6, bar_y - 1), QPointF(in_x + 6, bar_y - 1)])
        p.drawPolygon(tri_in)

        # Out handle
        p.setBrush(QColor("#f0883e"))
        p.drawRoundedRect(QRectF(out_x - 4, bar_y - 2, 8, bar_h + 4), 3, 3)
        tri_out = QPolygonF([QPointF(out_x, bar_y - 7), QPointF(out_x - 6, bar_y - 1), QPointF(out_x + 6, bar_y - 1)])
        p.drawPolygon(tri_out)

        # Playhead
        pos_x = self._time_to_x(self.position)
        p.setPen(QPen(QColor("#f0f6fc"), 2))
        p.drawLine(QPointF(pos_x, bar_y + 2), QPointF(pos_x, bar_y + bar_h - 2))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f0f6fc"))
        p.drawEllipse(QPointF(pos_x, bar_y - 3), 4, 4)

        # Time ticks
        p.setPen(QColor("#484f58"))
        p.setFont(QFont("Segoe UI", 8))
        num_ticks = max(2, min(int(w / 100), 25))
        for i in range(num_ticks + 1):
            t = (i / num_ticks) * self.duration
            x = self._time_to_x(t)
            tick_h = 4 if i % 5 == 0 else 2
            p.drawLine(QPointF(x, bar_y + bar_h), QPointF(x, bar_y + bar_h + tick_h))
            if i % max(1, num_ticks // 8) == 0 or i == num_ticks:
                p.drawText(QRectF(x - 30, 0, 60, bar_y - 6), Qt.AlignmentFlag.AlignCenter, self._fmt(t))

        # In/Out labels on the bar
        p.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        if sel_w > 60:
            p.setPen(QColor("#f0883e"))
            p.drawText(QRectF(in_x + 8, bar_y + 4, sel_w - 16, 12), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"In {self._fmt(self.in_point)}")
            p.drawText(QRectF(in_x + 8, bar_y + 16, sel_w - 16, 12), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"Out {self._fmt(self.out_point)}")

        p.end()

