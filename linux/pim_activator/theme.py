# PIM Activator - activate Microsoft Entra PIM roles.
# Copyright (C) 2026 PIM Activator contributors
# SPDX-License-Identifier: GPL-3.0-only
#
# This program is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License version 3 as published by the Free
# Software Foundation.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
# PARTICULAR PURPOSE. See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along with
# this program (see the LICENSE file). If not, see <https://www.gnu.org/licenses/>.
"""Signal Noir: the palette (dark and light) and the style sheet. Same colours as the Windows edition."""

PALETTE = {
    "dark": {
        "bg": "#2B2C34", "card": "#363742", "line": "#4C4D5B", "ink": "#F5F5F9", "muted": "#A9AAB8", "accent": "#FF3B4A",
        "green_tint": "#1F4030", "green_ink": "#7BE0A4", "amber_tint": "#4D3E18", "amber_ink": "#FFD36B",
        "red_tint": "#52262F", "red_ink": "#FF8A95",
        "glow1": (255, 59, 74, 51), "glow2": (255, 46, 147, 38), "logo": "logo-dark.png",
    },
    "light": {
        "bg": "#F5F5F9", "card": "#FFFFFF", "line": "#E6E6EC", "ink": "#0E0E12", "muted": "#6A6A76", "accent": "#D21523",
        "green_tint": "#DDF6E6", "green_ink": "#1B7A43", "amber_tint": "#FFF0C7", "amber_ink": "#8A5A00",
        "red_tint": "#FFE1E5", "red_ink": "#B3202F",
        "glow1": (210, 21, 35, 31), "glow2": (255, 46, 147, 20), "logo": "logo.png",
    },
}

GLOW_STOPS = [(0.0, "#D21523"), (0.55, "#FF3B4A"), (1.0, "#FF2E93")]
_GLOW_QSS = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #D21523, stop:0.55 #FF3B4A, stop:1 #FF2E93)"
_GLOW_QSS_OFF = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #66D21523, stop:0.55 #66FF3B4A, stop:1 #66FF2E93)"

name = "dark"
current = dict(PALETTE["dark"])


def set_theme(theme_name):
    """Switches the palette that all custom-painted widgets read; returns the style sheet to apply."""
    global name, current
    name = theme_name if theme_name in PALETTE else "dark"
    current = dict(PALETTE[name])
    return qss()


def qss():
    p = current
    return """
QWidget {{ color: {ink}; }}
QWidget#root, QMainWindow, QDialog {{ background: {bg}; }}
QLabel {{ background: transparent; }}
QLabel[muted="true"] {{ color: {muted}; }}
QToolTip {{ background: {card}; color: {ink}; border: 1px solid {line}; padding: 5px; }}

QLineEdit {{ background: {bg}; border: 1px solid {line}; border-radius: 9px; padding: 8px 11px; color: {ink};
            selection-background-color: {accent}; selection-color: white; }}
QLineEdit:focus {{ border: 1px solid {accent}; }}

QComboBox {{ background: {bg}; border: 1px solid {line}; border-radius: 9px; padding: 8px 12px; color: {ink}; }}
QComboBox:hover {{ border: 1px solid {accent}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{ background: {card}; color: {ink}; border: 1px solid {line}; border-radius: 6px;
            selection-background-color: {bg}; selection-color: {ink}; outline: 0; padding: 4px; }}

QPushButton {{ background: transparent; border: none; }}
QPushButton[role="ghost"] {{ border: 1px solid {line}; border-radius: 10px; padding: 8px 14px; color: {ink}; }}
QPushButton[role="ghost"]:hover {{ border: 1px solid {accent}; }}
QPushButton[role="ghost"]:disabled {{ color: {muted}; background: transparent; }}
QPushButton[role="glow"] {{ color: white; font-weight: 600; border: none; border-radius: 10px; padding: 10px 20px;
            background: {glow}; }}
QPushButton[role="glow"]:hover {{ border: 1px solid white; }}
QPushButton[role="glow"]:disabled {{ color: rgba(255,255,255,130); background: {glow_off}; }}
QPushButton[role="link"] {{ color: {accent}; font-weight: 600; padding: 0; text-align: left; }}
QPushButton[role="link"]:hover {{ text-decoration: underline; }}
QPushButton[role="seg"] {{ color: {muted}; font-weight: 600; font-size: 12px; border-radius: 7px; padding: 5px 12px; }}
QPushButton[role="seg"]:checked {{ color: white; background: {glow}; }}
QPushButton[role="toggle"] {{ color: {ink}; font-weight: 600; padding: 0; text-align: left; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ width: 8px; background: transparent; margin: 0; }}
QScrollBar::handle:vertical {{ background: {line}; border-radius: 4px; min-height: 24px; margin: 1px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

QProgressBar {{ border: none; background: {line}; max-height: 4px; min-height: 4px; border-radius: 2px; }}
QProgressBar::chunk {{ background: {glow}; border-radius: 2px; }}

QPlainTextEdit, QTextBrowser {{ background: transparent; border: none; color: {muted}; font-size: 12px;
            selection-background-color: {accent}; selection-color: white; }}
QTextBrowser {{ color: {ink}; font-size: 13px; }}
QMenu {{ background: {card}; color: {ink}; border: 1px solid {line}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
QMenu::item:selected {{ background: {bg}; }}
QMessageBox {{ background: {bg}; }}
""".format(glow=_GLOW_QSS, glow_off=_GLOW_QSS_OFF, **{k: v for k, v in p.items() if isinstance(v, str)})
