"""Encodra main window and application entry point."""

import html
import os
import subprocess
import sys
from collections import deque
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QProgressBar, QPushButton, QSizePolicy, QSlider, QSpinBox, QStackedWidget,
    QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

from .media import PRESETS, build_command, default_output_path, probe_media
from .theme import DARK_STYLE
from .widgets import DropZone, TimelineWidget
from .worker import FFmpegWorker

# Try multimedia — graceful fallback if unavailable
HAS_MULTIMEDIA = False
try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PyQt6.QtMultimediaWidgets import QVideoWidget
    HAS_MULTIMEDIA = True
except ImportError:
    QAudioOutput = QMediaPlayer = QVideoWidget = None


class EncoderApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Encodra")
        self.setMinimumSize(1150, 860)
        self.resize(1250, 900)
        self.input_path = ""
        self.media_info = {}
        self.worker = None
        self._queue = deque()
        self.player = None
        self.audio_out = None
        self.video_widget = None
        self._build_ui()
        self._apply_style()
        QTimer.singleShot(0, self._check_ff)

    def _apply_style(self):
        self.setStyleSheet(DARK_STYLE)

    # ── UI helpers ────────────────────────────────────────────────────
    def _card(self, title):
        frame = QFrame()
        frame.setObjectName("card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(18, 13, 18, 14)
        lay.setSpacing(8)
        t = QLabel(title)
        t.setObjectName("cardTitle")
        lay.addWidget(t)
        return frame, lay

    def _field(self, label, widget):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        la = QLabel(label)
        la.setObjectName("fieldLabel")
        la.setFixedWidth(92)
        row.addWidget(la, alignment=Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(widget, stretch=1)
        return row

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        # ── Header ─────────────────────────────────────────────────
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        hl = QLabel("Encodra")
        hl.setObjectName("headerLabel")
        title_col.addWidget(hl)
        sub = QLabel("Encode video, simply.")
        sub.setObjectName("subLabel")
        title_col.addWidget(sub)
        hdr.addLayout(title_col)
        hdr.addStretch()
        self.ff_label = QLabel("FFmpeg: checking...")
        self.ff_label.setObjectName("subLabel")
        hdr.addWidget(self.ff_label, alignment=Qt.AlignmentFlag.AlignBottom)
        root.addLayout(hdr)

        # ── Body: left flow / right settings ───────────────────────
        body = QHBoxLayout()
        body.setSpacing(16)
        root.addLayout(body, stretch=1)

        left = QVBoxLayout()
        left.setSpacing(12)
        body.addLayout(left, stretch=1)

        # Source card
        src_card, src = self._card("1 · SOURCE")
        self.drop_zone = DropZone()
        self.drop_zone.setMinimumHeight(92)
        self.drop_zone.fileDropped.connect(self._on_file_dropped)
        src.addWidget(self.drop_zone)
        browse_row = QHBoxLayout()
        browse_btn = QPushButton("Browse files…")
        browse_btn.clicked.connect(self._browse_file)
        browse_row.addWidget(browse_btn)
        browse_row.addStretch()
        src.addLayout(browse_row)
        info_grid = QGridLayout()
        info_grid.setHorizontalSpacing(18)
        info_grid.setVerticalSpacing(8)
        self.info_vals = []
        captions = ["FILE", "DURATION", "VIDEO", "RESOLUTION", "AUDIO", "SIZE"]
        for i, cap in enumerate(captions):
            cell = QVBoxLayout()
            cell.setSpacing(1)
            c = QLabel(cap)
            c.setObjectName("captionLabel")
            cell.addWidget(c)
            v = QLabel("—")
            v.setObjectName("infoValue")
            v.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            cell.addWidget(v)
            info_grid.addLayout(cell, i // 3, i % 3)
            self.info_vals.append(v)
        src.addLayout(info_grid)
        left.addWidget(src_card)

        # Preview & trim card
        prev_card, prev = self._card("2 · PREVIEW & TRIM")
        preview_frame = QFrame()
        preview_frame.setObjectName("previewFrame")
        pf_layout = QVBoxLayout(preview_frame)
        pf_layout.setContentsMargins(6, 6, 6, 6)
        self.preview_stack = QStackedWidget()
        self.preview_stack.setMinimumHeight(150)
        ph = QWidget()
        ph.setStyleSheet("background-color: #08080c; border-radius: 10px;")
        ph_l = QVBoxLayout(ph)
        ph_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph_icon = QLabel("🎬")
        ph_icon.setFont(QFont("Segoe UI Emoji", 34))
        ph_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph_l.addWidget(ph_icon)
        ph_txt = QLabel("Your video will appear here")
        ph_txt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph_txt.setStyleSheet("color: #55556a; font-size: 13px;")
        ph_l.addWidget(ph_txt)
        self.preview_stack.addWidget(ph)
        if HAS_MULTIMEDIA:
            self.video_widget = QVideoWidget()
            self.video_widget.setStyleSheet("background-color: #000;")
            self.preview_stack.addWidget(self.video_widget)
            self.player = QMediaPlayer()
            self.audio_out = QAudioOutput()
            self.player.setAudioOutput(self.audio_out)
            self.player.setVideoOutput(self.video_widget)
            self.player.positionChanged.connect(self._on_player_pos)
            self.player.durationChanged.connect(self._on_player_dur)
        else:
            no_mm = QWidget()
            no_mm.setStyleSheet("background-color: #08080c;")
            nol = QVBoxLayout(no_mm)
            nol.setAlignment(Qt.AlignmentFlag.AlignCenter)
            nol_txt = QLabel("⚠ PyQt6-Multimedia not available")
            nol_txt.setAlignment(Qt.AlignmentFlag.AlignCenter)
            nol_txt.setStyleSheet("color: #77778c; font-size: 12px;")
            nol.addWidget(nol_txt)
            self.preview_stack.addWidget(no_mm)
        pf_layout.addWidget(self.preview_stack)
        prev.addWidget(preview_frame, stretch=1)

        # Transport row
        pb_row = QHBoxLayout()
        pb_row.setSpacing(6)
        self.btn_skip_in = QPushButton("⏮")
        self.btn_skip_in.setObjectName("iconBtn")
        self.btn_skip_in.setToolTip("Skip to In point")
        self.btn_skip_in.clicked.connect(self._skip_to_in)
        self.btn_back = QPushButton("◀◀")
        self.btn_back.setObjectName("iconBtn")
        self.btn_back.setToolTip("Back 5 seconds")
        self.btn_back.clicked.connect(lambda: self._seek_rel(-5))
        self.btn_play = QPushButton("▶")
        self.btn_play.setObjectName("playBtn")
        self.btn_play.setFixedSize(52, 36)
        self.btn_play.setToolTip("Play / Pause (Space)")
        self.btn_play.clicked.connect(self._toggle_play)
        self.btn_fwd = QPushButton("▶▶")
        self.btn_fwd.setObjectName("iconBtn")
        self.btn_fwd.setToolTip("Forward 5 seconds")
        self.btn_fwd.clicked.connect(lambda: self._seek_rel(5))
        self.btn_skip_out = QPushButton("⏭")
        self.btn_skip_out.setObjectName("iconBtn")
        self.btn_skip_out.setToolTip("Skip to Out point")
        self.btn_skip_out.clicked.connect(self._skip_to_out)
        self.btn_stop = QPushButton("⏹")
        self.btn_stop.setObjectName("iconBtn")
        self.btn_stop.setToolTip("Stop")
        self.btn_stop.clicked.connect(self._stop_play)
        for b in [self.btn_skip_in, self.btn_back, self.btn_play,
                  self.btn_fwd, self.btn_skip_out, self.btn_stop]:
            pb_row.addWidget(b)
        pb_row.addSpacing(14)
        self.time_label = QLabel("00:00.00 / 00:00.00")
        self.time_label.setObjectName("valueLabel")
        pb_row.addWidget(self.time_label)
        pb_row.addStretch()
        pb_row.addWidget(QLabel("🔊"))
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(80)
        self.vol_slider.setFixedWidth(110)
        self.vol_slider.valueChanged.connect(self._set_volume)
        pb_row.addWidget(self.vol_slider)
        prev.addLayout(pb_row)

        self.timeline = TimelineWidget()
        self.timeline.position_changed.connect(self._on_timeline_seek)
        self.timeline.in_changed.connect(self._on_timeline_in)
        self.timeline.out_changed.connect(self._on_timeline_out)
        prev.addWidget(self.timeline)

        # Trim row (one calm line)
        trim_row = QHBoxLayout()
        trim_row.setSpacing(8)
        self.cut_check = QCheckBox("Trim")
        self.cut_check.toggled.connect(self._on_cut_toggle)
        trim_row.addWidget(self.cut_check)
        trim_row.addSpacing(6)
        trim_row.addWidget(QLabel("In"))
        self.in_spin = QDoubleSpinBox()
        self.in_spin.setRange(0, 99999)
        self.in_spin.setDecimals(3)
        self.in_spin.setSuffix(" s")
        self.in_spin.setSingleStep(0.1)
        self.in_spin.setFixedWidth(112)
        self.in_spin.valueChanged.connect(self._on_in_spin)
        trim_row.addWidget(self.in_spin)
        self.btn_set_in = QPushButton("Set")
        self.btn_set_in.setObjectName("smallBtn")
        self.btn_set_in.setToolTip("Set In point at current position (I)")
        self.btn_set_in.clicked.connect(self._set_in_at_pos)
        trim_row.addWidget(self.btn_set_in)
        trim_row.addSpacing(8)
        trim_row.addWidget(QLabel("Out"))
        self.out_spin = QDoubleSpinBox()
        self.out_spin.setRange(0, 99999)
        self.out_spin.setDecimals(3)
        self.out_spin.setSuffix(" s")
        self.out_spin.setSingleStep(0.1)
        self.out_spin.setFixedWidth(112)
        self.out_spin.valueChanged.connect(self._on_out_spin)
        trim_row.addWidget(self.out_spin)
        self.btn_set_out = QPushButton("Set")
        self.btn_set_out.setObjectName("smallBtn")
        self.btn_set_out.setToolTip("Set Out point at current position (O)")
        self.btn_set_out.clicked.connect(self._set_out_at_pos)
        trim_row.addWidget(self.btn_set_out)
        trim_row.addSpacing(8)
        self.cut_dur_label = QLabel("—")
        self.cut_dur_label.setObjectName("valueLabel")
        trim_row.addWidget(self.cut_dur_label)
        trim_row.addStretch()
        self.btn_reset_cut = QPushButton("Reset")
        self.btn_reset_cut.setObjectName("smallBtn")
        self.btn_reset_cut.clicked.connect(self._reset_cut)
        trim_row.addWidget(self.btn_reset_cut)
        self.cut_widgets = [self.in_spin, self.out_spin, self.btn_set_in,
                            self.btn_set_out, self.cut_dur_label, self.btn_reset_cut]
        for w in self.cut_widgets:
            w.setEnabled(False)
        prev.addLayout(trim_row)
        left.addWidget(prev_card, stretch=1)

        # ── Right column: encode essentials ────────────────────────
        right = QVBoxLayout()
        right.setSpacing(12)
        right_w = QWidget()
        right_w.setFixedWidth(408)
        right_w.setLayout(right)
        body.addWidget(right_w)

        enc_card, enc = self._card("3 · ENCODE")
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(PRESETS.keys())
        self.preset_combo.currentTextChanged.connect(self._apply_preset)
        enc.addLayout(self._field("Profile", self.preset_combo))
        self.vcodec_combo = QComboBox()
        self.vcodec_combo.addItems(["libx264 (H.264)", "libx265 (H.265/HEVC)", "libvpx-vp9 (VP9)",
                                     "libsvtav1 (AV1)", "libaom-av1 (AV1)", "copy (no re-encode)", "none (disable)"])
        enc.addLayout(self._field("Codec", self.vcodec_combo))
        self.quality_mode = QComboBox()
        self.quality_mode.addItems(["CRF (Constant Quality)", "2-Pass Bitrate", "1-Pass Bitrate"])
        self.quality_mode.currentIndexChanged.connect(self._toggle_qmode)
        enc.addLayout(self._field("Quality", self.quality_mode))
        cr = QHBoxLayout()
        cr.setContentsMargins(0, 0, 0, 0)
        cr.setSpacing(10)
        self.crf_slider = QSlider(Qt.Orientation.Horizontal)
        self.crf_slider.setRange(0, 51)
        self.crf_slider.setValue(23)
        self.crf_slider.setFixedHeight(24)
        self.crf_label = QLabel("23")
        self.crf_label.setObjectName("valueLabel")
        self.crf_label.setFixedWidth(30)
        self.crf_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.crf_slider.valueChanged.connect(lambda v: self.crf_label.setText(str(v)))
        cr.addWidget(self.crf_slider, stretch=1, alignment=Qt.AlignmentFlag.AlignVCenter)
        cr.addWidget(self.crf_label)
        cr_w = QWidget()
        cr_w.setLayout(cr)
        self.crf_field = QWidget()
        self.crf_field.setLayout(self._field("CRF", cr_w))
        self.crf_field.setFixedHeight(36)
        enc.addWidget(self.crf_field)
        self.bitrate_spin = QSpinBox()
        self.bitrate_spin.setRange(100, 100000)
        self.bitrate_spin.setValue(5000)
        self.bitrate_spin.setSuffix(" kbps")
        self.bitrate_spin.setEnabled(False)
        self.bitrate_field = QWidget()
        self.bitrate_field.setLayout(self._field("Bitrate", self.bitrate_spin))
        self.bitrate_field.hide()
        self.bitrate_field.setFixedHeight(36)
        enc.addWidget(self.bitrate_field)
        self.preset_enc = QComboBox()
        self.preset_enc.addItems(["ultrafast", "superfast", "veryfast", "faster", "fast",
                                   "medium", "slow", "slower", "veryslow", "placebo"])
        self.preset_enc.setCurrentText("medium")
        enc.addLayout(self._field("Speed", self.preset_enc))
        self.res_combo = QComboBox()
        self.res_combo.addItems(["source", "3840x2160 (4K)", "2560x1440 (2K)", "1920x1080 (FHD)",
                                  "1280x720 (HD)", "854x480 (SD)", "640x360", "480:-1 (GIF)", "Custom"])
        self.res_combo.currentTextChanged.connect(self._toggle_cres)
        enc.addLayout(self._field("Resolution", self.res_combo))
        self.cres_w = QWidget()
        crl = QHBoxLayout(self.cres_w)
        crl.setContentsMargins(0, 0, 0, 0)
        crl.setSpacing(8)
        crl.addWidget(QLabel("W"))
        self.cw = QSpinBox()
        self.cw.setRange(1, 7680)
        self.cw.setValue(1920)
        crl.addWidget(self.cw, stretch=1)
        crl.addWidget(QLabel("H"))
        self.ch = QSpinBox()
        self.ch.setRange(1, 4320)
        self.ch.setValue(1080)
        crl.addWidget(self.ch, stretch=1)
        self.cres_w.hide()
        self.cres_w.setFixedHeight(36)
        self.cres_field = QWidget()
        self.cres_field.setLayout(self._field("", self.cres_w))
        self.cres_field.setFixedHeight(36)
        self.cres_field.hide()
        enc.addWidget(self.cres_field)
        fps_row = QHBoxLayout()
        fps_row.setSpacing(8)
        self.fps_combo = QComboBox()
        self.fps_combo.addItems(["source", "60", "50", "30", "29.97", "25", "24", "23.976", "15", "Custom"])
        fps_row.addWidget(self.fps_combo, stretch=1)
        self.cfps = QDoubleSpinBox()
        self.cfps.setRange(1, 120)
        self.cfps.setValue(30)
        self.cfps.hide()
        fps_row.addWidget(self.cfps)
        self.fps_combo.currentTextChanged.connect(lambda t: self.cfps.setVisible(t == "Custom"))
        fps_w = QWidget()
        fps_w.setLayout(fps_row)
        fps_w.setFixedHeight(36)
        enc.addLayout(self._field("Frame rate", fps_w))
        self.lanczos_check = QCheckBox("Lanczos scaling")
        self.lanczos_check.setChecked(True)
        enc.addLayout(self._field("", self.lanczos_check))
        right.addWidget(enc_card)

        # Output card
        out_card, out = self._card("4 · OUTPUT & GO")
        self.format_combo = QComboBox()
        self.format_combo.addItems(["mp4", "mkv", "webm", "avi", "mov", "flv", "ts", "gif", "mp3", "flac", "ogg", "wav"])
        out.addLayout(self._field("Format", self.format_combo))
        orow = QHBoxLayout()
        orow.setSpacing(8)
        self.out_path = QLineEdit()
        self.out_path.setPlaceholderText("Auto-generated if empty")
        orow.addWidget(self.out_path, stretch=1)
        ob = QPushButton("📂")
        ob.setObjectName("iconBtn")
        ob.setToolTip("Browse output location")
        ob.clicked.connect(self._browse_output)
        orow.addWidget(ob)
        orow_w = QWidget()
        orow_w.setLayout(orow)
        orow_w.setFixedHeight(36)
        out.addLayout(self._field("File", orow_w))
        self.auto_name = QCheckBox("Auto-generate output filename")
        self.auto_name.setChecked(True)
        self.auto_name.toggled.connect(self._toggle_auto)
        out.addLayout(self._field("", self.auto_name))
        go = out
        go_card = out_card
        self.enc_btn = QPushButton("▶   Start Encoding")
        self.enc_btn.setObjectName("primaryBtn")
        self.enc_btn.clicked.connect(self._start_enc)
        self.enc_btn.setEnabled(False)
        go.addWidget(self.enc_btn)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.stop_btn = QPushButton("⏹  Stop")
        self.stop_btn.setObjectName("dangerBtn")
        self.stop_btn.clicked.connect(self._stop_enc)
        self.stop_btn.setEnabled(False)
        btn_row.addWidget(self.stop_btn, stretch=1)
        self.q_btn = QPushButton("➕  Queue")
        self.q_btn.clicked.connect(self._add_queue)
        self.q_btn.setEnabled(False)
        btn_row.addWidget(self.q_btn, stretch=1)
        go.addLayout(btn_row)
        self.pbar = QProgressBar()
        self.pbar.setValue(0)
        self.pbar.setTextVisible(False)
        go.addWidget(self.pbar)
        stats = QHBoxLayout()
        stats.setSpacing(8)
        self.s_pct = QLabel("0%")
        self.s_spd = QLabel("—")
        self.s_eta = QLabel("—")
        self.s_br = QLabel("—")
        for val, lbl in [(self.s_pct, "PROGRESS"), (self.s_spd, "SPEED"),
                          (self.s_eta, "ETA"), (self.s_br, "BITRATE")]:
            val.setObjectName("statValue")
            val.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(val)
            la = QLabel(lbl)
            la.setObjectName("statLabel")
            la.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(la)
            stats.addLayout(col, stretch=1)
        go.addLayout(stats)
        self.q_label = QLabel("Queue: 0 items")
        self.q_label.setObjectName("subLabel")
        self.q_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        go.addWidget(self.q_label)
        right.addWidget(go_card)
        right.addStretch()

        # ── Advanced (collapsed by default) ────────────────────────
        adv_row = QHBoxLayout()
        self.adv_toggle = QPushButton("▸  Advanced options")
        self.adv_toggle.setObjectName("ghostBtn")
        self.adv_toggle.setCheckable(True)
        self.adv_toggle.toggled.connect(self._toggle_advanced)
        adv_row.addWidget(self.adv_toggle)
        hint = QLabel("Audio · extra FFmpeg options · command · log")
        hint.setObjectName("subLabel")
        adv_row.addWidget(hint)
        adv_row.addStretch()
        root.addLayout(adv_row)

        self.adv_panel = QTabWidget()
        self.adv_panel.setFixedHeight(208)
        self.adv_panel.hide()

        # Audio tab
        aw = QWidget()
        ag = QGridLayout(aw)
        ag.setContentsMargins(18, 14, 18, 14)
        ag.setHorizontalSpacing(28)
        ag.setVerticalSpacing(10)
        self.acodec_combo = QComboBox()
        self.acodec_combo.addItems(["aac", "libmp3lame (MP3)", "libopus (Opus)", "flac",
                                     "libvorbis (Vorbis)", "copy (no re-encode)", "none (disable)"])
        self.audio_br = QComboBox()
        self.audio_br.addItems(["64", "96", "128", "160", "192", "256", "320"])
        self.audio_br.setCurrentText("128")
        self.sr_combo = QComboBox()
        self.sr_combo.addItems(["source", "48000", "44100", "32000", "22050", "16000"])
        self.ch_combo = QComboBox()
        self.ch_combo.addItems(["source", "2 (stereo)", "1 (mono)", "6 (5.1)"])
        for i, (lbl, w) in enumerate([("Codec", self.acodec_combo), ("Bitrate (kbps)", self.audio_br),
                                       ("Sample rate", self.sr_combo), ("Channels", self.ch_combo)]):
            cell = QVBoxLayout()
            cell.setSpacing(6)
            c = QLabel(lbl)
            c.setObjectName("fieldLabel")
            cell.addWidget(c)
            cell.addWidget(w)
            ag.addLayout(cell, i // 2, i % 2)
        ag.setColumnStretch(0, 1)
        ag.setColumnStretch(1, 1)
        self.adv_panel.addTab(aw, "Audio")

        # Extra options tab
        ew = QWidget()
        eg = QGridLayout(ew)
        eg.setContentsMargins(18, 14, 18, 14)
        eg.setHorizontalSpacing(28)
        eg.setVerticalSpacing(10)
        self.extra_video = QLineEdit()
        self.extra_video.setPlaceholderText("e.g. -tune film -x264-params bframes=5")
        self.extra_audio = QLineEdit()
        self.extra_audio.setPlaceholderText("e.g. -volume 1.5")
        self.extra_global = QLineEdit()
        self.extra_global.setPlaceholderText("e.g. -threads 8")
        for i, (lbl, w) in enumerate([("Extra video options", self.extra_video),
                                       ("Extra audio options", self.extra_audio),
                                       ("Extra global options", self.extra_global)]):
            cell = QVBoxLayout()
            cell.setSpacing(6)
            c = QLabel(lbl)
            c.setObjectName("fieldLabel")
            cell.addWidget(c)
            cell.addWidget(w)
            eg.addLayout(cell, 0, i)
            eg.setColumnStretch(i, 1)
        checks = QHBoxLayout()
        checks.setSpacing(28)
        self.overwrite = QCheckBox("Overwrite output without asking")
        self.overwrite.setChecked(True)
        self.faststart = QCheckBox("Faststart (web streaming)")
        self.faststart.setChecked(True)
        self.hwaccel = QCheckBox("Hardware acceleration (auto)")
        self.strip_meta = QCheckBox("Strip all metadata")
        for c in [self.overwrite, self.faststart, self.hwaccel, self.strip_meta]:
            checks.addWidget(c)
        checks.addStretch()
        eg.addLayout(checks, 1, 0, 1, 3)
        self.keep_all_tracks = QCheckBox(
            "Keep all tracks — copy audio, subtitles & fonts (MKV)")
        self.keep_all_tracks.setChecked(True)
        self.keep_all_tracks.setToolTip(
            "MKV output only: keep every audio/subtitle track and font "
            "attachment from the source, copied without re-encoding. "
            "Overrides the Audio tab (unless audio is disabled).")
        keep_row = QHBoxLayout()
        keep_row.addWidget(self.keep_all_tracks)
        keep_row.addStretch()
        eg.addLayout(keep_row, 2, 0, 1, 3)
        self.adv_panel.addTab(ew, "Extra options")

        # Command tab
        cw2 = QWidget()
        cl = QVBoxLayout(cw2)
        cl.setContentsMargins(18, 14, 18, 14)
        cl.setSpacing(10)
        self.cmd_text = QTextEdit()
        self.cmd_text.setReadOnly(True)
        self.cmd_text.setPlaceholderText("Configure settings to see the command...")
        cl.addWidget(self.cmd_text, stretch=1)
        cb_row = QHBoxLayout()
        cb = QPushButton("📋  Copy command")
        cb.clicked.connect(self._copy_cmd)
        cb_row.addWidget(cb)
        cb_row.addStretch()
        cl.addLayout(cb_row)
        self.adv_panel.addTab(cw2, "Command")

        # Log tab
        lw = QWidget()
        ll2 = QVBoxLayout(lw)
        ll2.setContentsMargins(18, 14, 18, 14)
        ll2.setSpacing(10)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        ll2.addWidget(self.log, stretch=1)
        clr_row = QHBoxLayout()
        clr = QPushButton("Clear log")
        clr.clicked.connect(self.log.clear)
        clr_row.addWidget(clr)
        clr_row.addStretch()
        ll2.addLayout(clr_row)
        self.adv_panel.addTab(lw, "Log")

        root.addWidget(self.adv_panel)

        # ── Signal wiring for live command ────────────────────────
        for w in [self.vcodec_combo, self.preset_enc, self.quality_mode,
                   self.crf_slider, self.bitrate_spin, self.res_combo,
                   self.cw, self.ch, self.lanczos_check, self.fps_combo, self.cfps,
                   self.extra_video, self.acodec_combo, self.audio_br,
                   self.sr_combo, self.ch_combo, self.extra_audio,
                   self.format_combo, self.out_path, self.overwrite,
                   self.faststart, self.hwaccel, self.strip_meta,
                   self.keep_all_tracks,
                   self.extra_global, self.cut_check, self.in_spin, self.out_spin]:
            if isinstance(w, QComboBox):
                w.currentTextChanged.connect(self._update_cmd)
            elif isinstance(w, QCheckBox):
                w.toggled.connect(self._update_cmd)
            elif isinstance(w, QSlider):
                w.valueChanged.connect(self._update_cmd)
            elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
                w.valueChanged.connect(self._update_cmd)
            elif isinstance(w, QLineEdit):
                w.textChanged.connect(self._update_cmd)

        for w in self.findChildren((QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit)):
            w.setFixedHeight(34)

    def _toggle_advanced(self, on):
        self.adv_panel.setVisible(on)
        # Grow/shrink the window so the main flow never gets squeezed.
        delta = 222 if on else -222
        self.resize(self.width(), max(860, self.height() + delta))
        self.adv_toggle.setText("▾  Advanced options" if on else "▸  Advanced options")


    def _check_ff(self):
        try:
            r = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=5,
                               creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
            self.ff_label.setText(f"✅ {r.stdout.split(chr(10))[0]}")
            self.ff_label.setStyleSheet("color: #3fb950; font-size: 11px;")
        except FileNotFoundError:
            self.ff_label.setText("❌ FFmpeg not found!")
            self.ff_label.setStyleSheet("color: #f85149; font-size: 11px;")
            QMessageBox.warning(self, "FFmpeg Not Found",
                                "FFmpeg is not installed or not in PATH.\n\n"
                                "Install from:\n  • https://ffmpeg.org/download.html\n"
                                "  • https://www.gyan.dev/ffmpeg/builds/ (Windows)\n"
                                "  • brew install ffmpeg (macOS)\n"
                                "  • sudo apt install ffmpeg (Linux)")
        except Exception as e:
            self.ff_label.setText(f"⚠ {e}")
            self.ff_label.setStyleSheet("color: #d29922; font-size: 11px;")

    # ── Player Controls ───────────────────────────────────────────────

    def _toggle_play(self):
        if not self.player or not self.input_path:
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.btn_play.setText("▶")
        else:
            self.player.play()
            self.btn_play.setText("⏸")

    def _stop_play(self):
        if not self.player:
            return
        self.player.stop()
        self.btn_play.setText("▶")
        self.timeline.set_position(0)

    def _seek_rel(self, delta: float):
        if not self.player or self.player.playbackState() == QMediaPlayer.PlaybackState.StoppedState:
            return
        new = self.player.position() / 1000.0 + delta
        new = max(0, min(new, self.player.duration() / 1000.0))
        self.player.setPosition(int(new * 1000))

    def _skip_to_in(self):
        if not self.player:
            return
        self.player.setPosition(int(self.timeline.in_point * 1000))

    def _skip_to_out(self):
        if not self.player:
            return
        self.player.setPosition(int(self.timeline.out_point * 1000))

    def _set_volume(self, v):
        if self.player and self.audio_out:
            self.audio_out.setVolume(v / 100.0)

    def _on_player_pos(self, ms):
        t = ms / 1000.0
        self.timeline.set_position(t)
        dur = self.player.duration() / 1000.0
        self.time_label.setText(f"{self._fmt(t)} / {self._fmt(dur)}")

    def _on_player_dur(self, ms):
        self.timeline.set_duration(ms / 1000.0)

    def _on_timeline_seek(self, t):
        if self.player:
            self.player.setPosition(int(t * 1000))

    # ── Cut Controls ──────────────────────────────────────────────────

    def _on_cut_toggle(self, on):
        for w in self.cut_widgets:
            w.setEnabled(on)
        self._update_cmd()

    def _on_timeline_in(self, t):
        self.in_spin.blockSignals(True)
        self.in_spin.setValue(t)
        self.in_spin.blockSignals(False)
        self._update_cut_dur()
        self._update_cmd()

    def _on_timeline_out(self, t):
        self.out_spin.blockSignals(True)
        self.out_spin.setValue(t)
        self.out_spin.blockSignals(False)
        self._update_cut_dur()
        self._update_cmd()

    def _on_in_spin(self, v):
        self.timeline.set_in(v)
        self._update_cut_dur()
        self._update_cmd()

    def _on_out_spin(self, v):
        self.timeline.set_out(v)
        self._update_cut_dur()
        self._update_cmd()

    def _set_in_at_pos(self):
        if self.player:
            t = self.player.position() / 1000.0
            self.in_spin.setValue(t)
            self.timeline.set_in(t)

    def _set_out_at_pos(self):
        if self.player:
            t = self.player.position() / 1000.0
            self.out_spin.setValue(t)
            self.timeline.set_out(t)

    def _reset_cut(self):
        self.timeline.reset_cut()
        self.in_spin.setValue(0)
        self.out_spin.setValue(self.timeline.duration)
        self._update_cut_dur()
        self._update_cmd()

    def _update_cut_dur(self):
        d = self.out_spin.value() - self.in_spin.value()
        self.cut_dur_label.setText(f"{d:.3f} s" if d > 0 else "—")

    # ── File Handling ─────────────────────────────────────────────────

    def _browse_file(self):
        p, _ = QFileDialog.getOpenFileName(self, "Select Media File", "",
            "Media Files (*.mp4 *.mkv *.avi *.mov *.webm *.flv *.ts *.mp3 *.flac *.wav *.ogg *.m4a *.gif *.wmv);;All Files (*)")
        if p:
            self._load_file(p)

    def _on_file_dropped(self, p):
        self._load_file(p)

    def _load_file(self, path: str):
        # Stop previous playback
        if self.player:
            self.player.stop()
            self.btn_play.setText("▶")

        self.input_path = path
        self.drop_zone.set_file(path)
        self.enc_btn.setEnabled(True)
        self.q_btn.setEnabled(True)

        self.log.append(f"<span style='color:#8b949e;'>Probing: {html.escape(Path(path).name)}...</span>")
        QApplication.processEvents()
        self.media_info = probe_media(path)

        p = Path(path)
        dur = self.media_info.get("duration", 0)
        v = self.media_info.get("video", {})
        a = self.media_info.get("audio", {})
        fmt = self.media_info.get("format", {})

        self.info_vals[0].setText(p.name)
        self.info_vals[1].setText(self._fmt(dur))
        self.info_vals[2].setText(v.get("codec", "N/A") or "N/A")
        self.info_vals[3].setText(f"{v.get('width','?')}x{v.get('height','?')}" if v.get("width") else "N/A")
        self.info_vals[4].setText(f"{a.get('codec','N/A')} {a.get('sample_rate','')}" if a.get("codec") else "N/A")
        sz = fmt.get("size", 0)
        self.info_vals[5].setText(self._fmt_size(sz) if sz else "N/A")

        self.log.append(f"<span style='color:#3fb950;'>✔ {html.escape(p.name)} ({self._fmt(dur)})</span>")

        # Set up preview
        self.timeline.set_duration(dur)
        self.in_spin.setMaximum(dur if dur > 0 else 99999)
        self.out_spin.setMaximum(dur if dur > 0 else 99999)
        self.out_spin.setValue(dur)
        self._update_cut_dur()

        if self.player:
            self.preview_stack.setCurrentIndex(1)
            self.player.setSource(QUrl.fromLocalFile(path))
        else:
            self.preview_stack.setCurrentIndex(2)

        if self.auto_name.isChecked():
            self._gen_out_name()
        self._update_cmd()

    def _browse_output(self):
        ext = self.format_combo.currentText()
        p, _ = QFileDialog.getSaveFileName(self, "Output", f"output.{ext}", f"Files (*.{ext});;All (*)")
        if p:
            self.auto_name.setChecked(False)
            self.out_path.setText(p)
            self._update_cmd()

    def _gen_out_name(self):
        if not self.input_path:
            return
        p = Path(self.input_path)
        ext = self.format_combo.currentText()
        suffix = ""
        if self.cut_check.isChecked():
            s = self.in_spin.value()
            e = self.out_spin.value()
            suffix = f"_cut_{s:.1f}s-{e:.1f}s"
        self.out_path.setText(default_output_path(str(p), ext, suffix))
        self._update_cmd()

    def _toggle_auto(self, on):
        if on:
            self._gen_out_name()

    # ── Presets ───────────────────────────────────────────────────────

    def _apply_preset(self, name: str):
        pr = PRESETS.get(name, {})
        if not pr:
            return
        vc_map = {"libx264": "libx264 (H.264)", "libx265": "libx265 (H.265/HEVC)",
                  "libvpx-vp9": "libvpx-vp9 (VP9)", "libsvtav1": "libsvtav1 (AV1)",
                  "libaom-av1": "libaom-av1 (AV1)", "copy": "copy (no re-encode)", "none": "none (disable)"}
        vc = pr.get("vcodec", "")
        if vc in vc_map:
            idx = self.vcodec_combo.findText(vc_map[vc])
            if idx >= 0: self.vcodec_combo.setCurrentIndex(idx)
        p = pr.get("preset", "")
        if p:
            idx = self.preset_enc.findText(p)
            if idx >= 0: self.preset_enc.setCurrentIndex(idx)
        self.crf_slider.setValue(pr.get("crf", 23))
        abr = pr.get("audio_bitrate", 128)
        idx = self.audio_br.findText(str(abr))
        if idx >= 0: self.audio_br.setCurrentIndex(idx)
        ac_map = {"aac": "aac", "libmp3lame": "libmp3lame (MP3)", "libopus": "libopus (Opus)",
                  "flac": "flac", "libvorbis": "libvorbis (Vorbis)", "copy": "copy (no re-encode)",
                  "none": "none (disable)"}
        ac = pr.get("acodec", "")
        if ac in ac_map:
            idx = self.acodec_combo.findText(ac_map[ac])
            if idx >= 0: self.acodec_combo.setCurrentIndex(idx)
        fmt = pr.get("format", "mp4")
        idx = self.format_combo.findText(fmt)
        if idx >= 0: self.format_combo.setCurrentIndex(idx)
        res = pr.get("resolution", "source")
        if res in ("source", "none"):
            self.res_combo.setCurrentText("source")
        else:
            found = False
            for i in range(self.res_combo.count()):
                if res in self.res_combo.itemText(i):
                    self.res_combo.setCurrentIndex(i)
                    found = True
                    break
            if not found:
                self.res_combo.setCurrentText("Custom")
                parts = res.split("x")
                if len(parts) == 2:
                    self.cw.setValue(int(parts[0]))
                    self.ch.setValue(int(parts[1]))
        self.faststart.setChecked("-movflags" in " ".join(pr.get("extra", [])) or self.faststart.isChecked())
        self._update_cmd()

    def _toggle_qmode(self, idx):
        self.crf_slider.setEnabled(idx == 0)
        self.crf_label.setEnabled(idx == 0)
        self.bitrate_spin.setEnabled(idx != 0)
        if hasattr(self, "crf_field"):
            self.crf_field.setVisible(idx == 0)
            self.bitrate_field.setVisible(idx != 0)
        self._update_cmd()

    def _toggle_cres(self, t):
        self.cres_w.setVisible(t == "Custom")
        if hasattr(self, "cres_field"):
            self.cres_field.setVisible(t == "Custom")

    # ── Command Builder ───────────────────────────────────────────────

    def _collect_settings(self) -> dict:
        return {
            "overwrite": self.overwrite.isChecked(),
            "hwaccel": self.hwaccel.isChecked(),
            "extra_global": self.extra_global.text(),
            "input_path": self.input_path,
            "cut": self.cut_check.isChecked(),
            "cut_in": self.in_spin.value(),
            "cut_out": self.out_spin.value(),
            "vcodec": self.vcodec_combo.currentText(),
            "resolution": self.res_combo.currentText(),
            "custom_w": self.cw.value(),
            "custom_h": self.ch.value(),
            "lanczos": self.lanczos_check.isChecked(),
            "fps": self.fps_combo.currentText(),
            "custom_fps": self.cfps.value(),
            "preset": self.preset_enc.currentText(),
            "quality_mode": self.quality_mode.currentIndex(),
            "crf": self.crf_slider.value(),
            "bitrate": self.bitrate_spin.value(),
            "extra_video": self.extra_video.text(),
            "acodec": self.acodec_combo.currentText(),
            "audio_bitrate": self.audio_br.currentText(),
            "sample_rate": self.sr_combo.currentText(),
            "channels": self.ch_combo.currentText(),
            "extra_audio": self.extra_audio.text(),
            "faststart": self.faststart.isChecked(),
            "strip_meta": self.strip_meta.isChecked(),
            "keep_all_tracks": self.keep_all_tracks.isChecked(),
            "format": self.format_combo.currentText(),
            "output_path": self.out_path.text(),
        }

    def _build_cmd(self) -> list:
        return build_command(self._collect_settings())

    def _update_cmd(self, *_):
        try:
            self.cmd_text.setPlainText(" ".join(self._build_cmd()))
        except Exception:
            pass

    def _copy_cmd(self):
        c = self.cmd_text.toPlainText()
        if c:
            QApplication.clipboard().setText(c)
            self.log.append("<span style='color:#d2a8ff;'>📋 Command copied.</span>")

    # ── Encoding ──────────────────────────────────────────────────────

    def _start_enc(self):
        if not self.input_path:
            return
        cmd = self._build_cmd()
        qm = self.quality_mode.currentIndex()
        if qm == 1:
            self._run_pass(cmd, 1)
        else:
            self._run_pass(cmd, 0)

    def _run_pass(self, base_cmd, pass_num):
        cmd = list(base_cmd)
        if pass_num == 1:
            cmd[-1] = "NUL" if sys.platform == "win32" else "/dev/null"
        label = f"Pass {pass_num}" if pass_num else "Encoding"
        self.log.append(f"<span style='color:#58a6ff;'>═══ {label} ═══</span>")
        self.log.append(f"<span style='color:#8b949e;'>$ {html.escape(' '.join(cmd))}</span>")
        dur = self.media_info.get("duration", 0)
        if self.cut_check.isChecked():
            dur = self.out_spin.value() - self.in_spin.value()
        self.worker = FFmpegWorker(cmd, dur)
        self.worker.progress.connect(self._on_prog)
        self.worker.output.connect(self._on_log)
        self.worker.finished_signal.connect(lambda c, m: self._on_fin(c, m, base_cmd, pass_num))
        self.worker.duration_found.connect(self._on_dur_found)
        self.enc_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.q_btn.setEnabled(False)
        self.pbar.setValue(0)
        self.s_pct.setText("0%")
        self.s_spd.setText("—")
        self.s_eta.setText("—")
        self.s_br.setText("—")
        self.worker.start()

    def _on_dur_found(self, d):
        self.media_info["duration"] = d

    def _on_prog(self, pct, spd, eta, br):
        self.pbar.setValue(int(pct))
        self.s_pct.setText(f"{pct:.1f}%")
        self.s_spd.setText(spd)
        self.s_eta.setText(self._fmt(eta) if eta > 0 else "—")
        self.s_br.setText(f"{br/1000:.1f} Mbps" if br >= 1000 else f"{br:.0f} kbps" if br > 0 else "—")

    def _on_log(self, line):
        if line and not line.startswith("frame="):
            self.log.append(f"<span style='color:#484f58;'>{html.escape(line)}</span>")

    def _on_fin(self, code, msg, base_cmd, pass_num):
        self.enc_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.q_btn.setEnabled(bool(self.input_path))
        for f in ["ffmpeg2pass-0.log", "ffmpeg2pass-0.log.mbtree"]:
            try: Path(f).unlink(missing_ok=True)
            except OSError: pass
        if code == 0:
            self.log.append(f"<span style='color:#3fb950;'>✔ {html.escape(msg)}</span>")
            self.pbar.setValue(100)
            self.s_pct.setText("100%")
            if pass_num == 1:
                self.log.append("<span style='color:#d2a8ff;'>Starting pass 2...</span>")
                cmd2 = list(base_cmd)
                if "-pass" in cmd2:
                    i = cmd2.index("-pass")
                    cmd2[i + 1] = "2"
                else:
                    for i, c in enumerate(cmd2):
                        if c == "-b:v" and i + 2 < len(cmd2):
                            cmd2.insert(i + 2, "-pass")
                            cmd2.insert(i + 3, "2")
                            break
                self._run_pass(cmd2, 2)
            elif self._queue:
                nxt = self._queue.popleft()
                self.q_label.setText(f"Queue: {len(self._queue)} items")
                self._load_file(nxt)
                self._start_enc()
        else:
            self.log.append(f"<span style='color:#f85149;'>✘ Failed (code {code}): {html.escape(msg)}</span>")

    def _stop_enc(self):
        if self.worker:
            self.worker.stop()
            self.log.append("<span style='color:#d29922;'>⏹ Stopped by user.</span>")

    def _add_queue(self):
        if self.input_path:
            self._queue.append(self.input_path)
            self.q_label.setText(f"Queue: {len(self._queue)} items")
            self.log.append(f"<span style='color:#d2a8ff;'>➕ Queued: {html.escape(Path(self.input_path).name)}</span>")

    # ── Keyboard Shortcuts ────────────────────────────────────────────

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Space and self.player and self.input_path:
            # Don't toggle play if a text widget is focused
            fw = self.focusWidget()
            if not isinstance(fw, (QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox)):
                self._toggle_play()
                return
        if event.key() == Qt.Key.Key_I and self.cut_check.isChecked() and self.player:
            self._set_in_at_pos()
            return
        if event.key() == Qt.Key.Key_O and self.cut_check.isChecked() and self.player:
            self._set_out_at_pos()
            return
        if event.key() == Qt.Key.Key_Left and self.player:
            self._seek_rel(-5)
            return
        if event.key() == Qt.Key.Key_Right and self.player:
            self._seek_rel(5)
            return
        super().keyPressEvent(event)

    # ── Helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _fmt(seconds: float) -> str:
        if seconds <= 0:
            return "00:00.00"
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = seconds % 60
        if h > 0:
            return f"{h}:{m:02d}:{s:05.2f}"
        return f"{m:02d}:{s:05.2f}"

    @staticmethod
    def _fmt_size(b: int) -> str:
        if b >= 1_073_741_824:
            return f"{b / 1_073_741_824:.2f} GB"
        if b >= 1_048_576:
            return f"{b / 1_048_576:.1f} MB"
        if b >= 1024:
            return f"{b / 1024:.1f} KB"
        return f"{b} B"


def main():
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor("#0d1117"))
    pal.setColor(QPalette.ColorRole.WindowText, QColor("#c9d1d9"))
    pal.setColor(QPalette.ColorRole.Base, QColor("#161b22"))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#21262d"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#161b22"))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#c9d1d9"))
    pal.setColor(QPalette.ColorRole.Text, QColor("#c9d1d9"))
    pal.setColor(QPalette.ColorRole.Button, QColor("#21262d"))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor("#c9d1d9"))
    pal.setColor(QPalette.ColorRole.Highlight, QColor("#1f6feb"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)
    w = EncoderApp()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
