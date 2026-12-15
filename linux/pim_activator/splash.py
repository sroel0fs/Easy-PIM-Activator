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
"""The splash screen: shown first, before the main window is built, so the app never looks dead while it loads.

Only Qt and the standard library are used here; the heavy parts (Graph client, main window) are imported afterwards.
"""
import time

from PySide6.QtCore import QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtWidgets import QApplication, QWidget

from . import APP_NAME, VERSION, resources, theme

W, H, PAD = 460, 310, 24            # PAD = room for the shadow


class Splash(QWidget):
    def __init__(self, demo=False):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(W, H)
        self._demo = demo
        self._status = "Starting..."
        self._t0 = time.monotonic()
        logo_path = resources.find(theme.current["logo"])
        self._logo = QPixmap(logo_path) if logo_path else QPixmap()
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            self.move(area.center().x() - W // 2, area.center().y() - H // 2)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(25)

    def show_now(self):
        self.show()
        QApplication.processEvents()

    def set_status(self, text):
        self._status = text
        self.update()
        QApplication.processEvents()

    def close_fade(self):
        self._timer.stop()
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(180)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.finished.connect(self.close)
        anim.start()
        self._anim = anim

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        c = theme.current
        cx, cy, cw, ch = PAD, PAD, W - 2 * PAD, H - 2 * PAD

        for i in range(14, 0, -1):                                   # soft shadow
            path = QPainterPath()
            path.addRoundedRect(QRectF(cx - i, cy - i + 5, cw + 2 * i, ch + 2 * i), 18 + i, 18 + i)
            p.fillPath(path, QColor(0, 0, 0, 5 if theme.name == "light" else 9))

        card = QPainterPath()
        card.addRoundedRect(QRectF(cx + 0.5, cy + 0.5, cw - 1, ch - 1), 18, 18)
        p.fillPath(card, QColor(c["card"]))
        p.setPen(QPen(QColor(c["line"]), 1))
        p.drawPath(card)

        p.save()                                                     # signal accent, clipped to the rounded outline
        p.setClipPath(card)
        grad = QLinearGradient(cx, 0, cx + cw, 0)
        for stop, color in theme.GLOW_STOPS:
            grad.setColorAt(stop, QColor(color))
        p.fillRect(QRectF(cx, cy, cw, 3), QBrush(grad))
        p.restore()

        if not self._logo.isNull():
            lh = 58
            scaled = self._logo.scaledToHeight(lh, Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(int(cx + (cw - scaled.width()) / 2), int(cy + 36), scaled)

        p.setPen(QColor(c["ink"]))
        title = QFont(self.font())
        title.setPointSizeF(15)
        title.setBold(True)
        p.setFont(title)
        p.drawText(QRectF(cx, cy + 108, cw, 30), Qt.AlignmentFlag.AlignCenter, APP_NAME)

        small = QFont(self.font())
        small.setPointSizeF(9)
        p.setFont(small)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(cx, cy + 138, cw, 22), Qt.AlignmentFlag.AlignCenter, self._status)

        bw, bx, by = 240.0, cx + (cw - 240.0) / 2, cy + 172.0       # moving bar, clipped to its rounded track
        track = QPainterPath()
        track.addRoundedRect(QRectF(bx, by, bw, 4), 2, 2)
        p.fillPath(track, QColor(c["line"]))
        phase = ((time.monotonic() - self._t0) % 1.25) / 1.25
        seg = 90.0
        x = bx - seg + phase * (bw + seg)
        p.save()
        p.setClipPath(track)
        bar = QLinearGradient(x, 0, x + seg, 0)
        bar.setColorAt(0.0, QColor("#D21523"))
        bar.setColorAt(1.0, QColor("#FF2E93"))
        p.fillRect(QRectF(x, by, seg, 4), QBrush(bar))
        p.restore()

        tiny = QFont(self.font())
        tiny.setPointSizeF(8)
        p.setFont(tiny)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(cx, cy + 190, cw, 20), Qt.AlignmentFlag.AlignCenter,
                   "v%s%s" % (VERSION, " (demo)" if self._demo else ""))
