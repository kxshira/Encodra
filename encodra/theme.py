"""Encodra dark theme stylesheet."""

DARK_STYLE = """
QMainWindow { background-color: #101014; }
QWidget#central { background-color: #101014; }
QWidget {
    background-color: transparent; color: #ececf1;
    font-family: 'Segoe UI','Helvetica Neue',Arial,sans-serif; font-size: 13px;
}
QFrame#card {
    background-color: #17171f; border: 1px solid #262633; border-radius: 14px;
}
QLabel#cardTitle {
    font-size: 11px; font-weight: 700; letter-spacing: 1.6px; color: #8f8fa3;
}
QLabel#headerLabel { font-size: 27px; font-weight: 800; color: #f4f4f8; }
QLabel#subLabel { font-size: 12px; color: #9a9aae; }
QLabel#fieldLabel { font-size: 12px; color: #b9b9c9; }
QLabel#captionLabel { font-size: 10px; font-weight: 600; letter-spacing: 0.8px; color: #77778c; }
QLabel#valueLabel { font-size: 13px; color: #c4b5fd; font-weight: 700; }
QLabel#infoValue { font-size: 12px; color: #ececf1; font-weight: 600; }
QLabel#statValue { font-size: 18px; font-weight: 800; color: #f4f4f8; }
QLabel#statLabel { font-size: 10px; color: #8f8fa3; letter-spacing: 0.8px; font-weight: 600; }
QFrame#separator { background-color: #262633; max-height: 1px; }
QFrame#dropZone {
    background-color: #13131a; border: 2px dashed #34344a; border-radius: 12px;
}
QFrame#previewFrame {
    background-color: #08080c; border: 1px solid #262633; border-radius: 12px;
}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
    background-color: #1d1d28; border: 1px solid #2e2e3e; border-radius: 8px;
    padding: 6px 10px; color: #ececf1; min-height: 20px;
}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QLineEdit:hover { border-color: #4c4c66; }
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus { border-color: #8b7cf6; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow {
    image: none; border-left: 5px solid transparent;
    border-right: 5px solid transparent; border-top: 6px solid #a78bfa; margin-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #1d1d28; border: 1px solid #2e2e3e; border-radius: 8px;
    selection-background-color: #6d5bd0; color: #ececf1; outline: none; padding: 4px;
}
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QLineEdit:disabled {
    color: #5c5c70; background-color: #15151d;
}
QPushButton {
    background-color: #22222f; border: 1px solid #323244; border-radius: 9px;
    padding: 8px 16px; color: #ececf1; font-weight: 600; min-height: 20px;
}
QPushButton:hover { background-color: #2a2a3a; border-color: #4c4c66; }
QPushButton:pressed { background-color: #1a1a24; }
QPushButton:disabled { background-color: #17171f; color: #55556a; border-color: #262633; }
QPushButton#primaryBtn {
    background-color: #7c66e8; border: none; border-radius: 11px; color: #ffffff;
    font-weight: 800; font-size: 15px; padding: 12px 28px; min-height: 26px;
}
QPushButton#primaryBtn:hover { background-color: #8b7cf6; }
QPushButton#primaryBtn:disabled { background-color: #262633; color: #6b6b82; }
QPushButton#dangerBtn {
    background-color: transparent; border: 1px solid #5b2b33; color: #fb8b9a; font-weight: 700;
}
QPushButton#dangerBtn:hover { background-color: #3a1d24; border-color: #fb7185; }
QPushButton#dangerBtn:disabled { color: #55556a; border-color: #262633; background-color: transparent; }
QPushButton#ghostBtn {
    background-color: transparent; border: none; color: #a78bfa;
    font-weight: 700; padding: 6px 4px; text-align: left;
}
QPushButton#ghostBtn:hover { color: #c4b5fd; background-color: transparent; }
QPushButton#iconBtn {
    background-color: #1d1d28; border: 1px solid #2e2e3e; border-radius: 8px;
    padding: 5px; min-width: 36px; max-width: 36px; min-height: 32px; max-height: 32px;
}
QPushButton#iconBtn:hover { background-color: #262636; border-color: #8b7cf6; }
QPushButton#smallBtn {
    background-color: #22222f; border: 1px solid #323244; border-radius: 7px;
    padding: 4px 12px; color: #d6d6e2; font-size: 11px; font-weight: 600; min-height: 16px;
}
QPushButton#smallBtn:hover { border-color: #8b7cf6; }
QPushButton#smallBtn:disabled { color: #55556a; }
QPushButton#playBtn {
    background-color: #7c66e8; border: none; border-radius: 10px;
    color: #ffffff; font-weight: 800; font-size: 15px;
}
QPushButton#playBtn:hover { background-color: #8b7cf6; }
QProgressBar {
    background-color: #22222f; border: none; border-radius: 5px;
    min-height: 9px; max-height: 9px;
}
QProgressBar::chunk { background-color: #8b7cf6; border-radius: 5px; }
QSlider::groove:horizontal { background: #262636; height: 6px; border-radius: 3px; }
QSlider::handle:horizontal {
    background: #a78bfa; width: 16px; height: 16px; margin: -5px 0;
    border-radius: 8px; border: 2px solid #101014;
}
QSlider::sub-page:horizontal { background: #7c66e8; border-radius: 3px; }
QSlider:disabled::handle { background: #55556a; }
QCheckBox { spacing: 8px; color: #d6d6e2; }
QCheckBox::indicator {
    width: 18px; height: 18px; border-radius: 5px;
    border: 1px solid #3a3a4e; background-color: #1d1d28;
}
QCheckBox::indicator:checked { background-color: #7c66e8; border-color: #8b7cf6; }
QCheckBox::indicator:hover { border-color: #8b7cf6; }
QCheckBox:disabled { color: #55556a; }
QTextEdit {
    background-color: #111118; border: 1px solid #262633; border-radius: 10px;
    padding: 8px 10px; color: #a9a9c0;
    font-family: 'Cascadia Code','Fira Code','Consolas',monospace; font-size: 12px;
}
QTabWidget::pane {
    border: 1px solid #262633; border-radius: 12px; top: -1px; background-color: #17171f;
}
QTabBar::tab {
    background-color: transparent; border: none; padding: 8px 16px;
    margin-right: 4px; border-radius: 8px; color: #8f8fa3; font-weight: 600;
}
QTabBar::tab:hover { color: #ececf1; background-color: #1d1d28; }
QTabBar::tab:selected { background-color: #262636; color: #c4b5fd; }
QScrollArea { border: none; background-color: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #323244; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 8px; }
QScrollBar::handle:horizontal { background: #323244; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QToolTip {
    background-color: #1d1d28; color: #ececf1; border: 1px solid #323244;
    border-radius: 6px; padding: 6px 10px; font-size: 12px;
}
"""
