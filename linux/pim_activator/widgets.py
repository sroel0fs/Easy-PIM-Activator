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
"""Custom-painted widgets: the cards, role chips, the on/off switch, the flow layout and the corner glows."""
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import (QAbstractButton, QFrame, QGraphicsDropShadowEffect, QLabel, QLayout, QSizePolicy,
                               QWidget)

from . import theme


def _color(key):
    return QColor(theme.current[key])


def _glow_brush(x1, x2):
    grad = QLinearGradient(x1, 0, x2, 0)
    for stop, color in theme.GLOW_STOPS:
        grad.setColorAt(stop, QColor(color))
    return QBrush(grad)


class Background(QWidget):
    """The window background with the faded red glows in two corners."""

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), _color("bg"))
        w, h = self.width(), self.height()
        for (cx, cy, radius, key) in ((0, 0, max(w, h) * 0.7, "glow1"), (w, h, max(w, h) * 0.6, "glow2")):
            r, g, b, a = theme.current[key]
            grad = QRadialGradient(QPointF(cx, cy), radius)
            grad.setColorAt(0.0, QColor(r, g, b, a))
            grad.setColorAt(1.0, QColor(r, g, b, 0))
            p.fillRect(self.rect(), QBrush(grad))


class Card(QFrame):
    """A rounded card; with accent=True the top edge gets the signal gradient, clipped to the rounded outline."""

    def __init__(self, radius=14, accent=False, shadow=True, parent=None):
        super().__init__(parent)
        self.radius = radius
        self.accent = accent
        if shadow:
            effect = QGraphicsDropShadowEffect(self)
            effect.setBlurRadius(24)
            effect.setOffset(0, 4)
            effect.setColor(QColor(0, 0, 0, 70))
            self.setGraphicsEffect(effect)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self.radius, self.radius)
        p.fillPath(path, _color("card"))
        p.setPen(QPen(_color("line"), 1))
        p.drawPath(path)
        if self.accent:
            p.setClipPath(path)
            p.fillRect(QRectF(rect.left(), rect.top(), rect.width(), 3), _glow_brush(rect.left(), rect.right()))


class Dot(QWidget):
    """The status dot; the colour is looked up in the theme when it is painted."""

    def __init__(self, key="amber_ink", size=11, parent=None):
        super().__init__(parent)
        self.key = key
        self.setFixedSize(size, size)

    def set_key(self, key):
        self.key = key
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_color(self.key))
        p.drawEllipse(self.rect().adjusted(0, 0, -1, -1))


class ElidedLabel(QLabel):
    """A label that shortens its text with an ellipsis instead of forcing the window wider (full text in the tooltip)."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.set_full_text(text)

    def set_full_text(self, text):
        self._full = text
        self.setToolTip(text)
        self.updateGeometry()
        self.update()

    def full_text(self):
        return self._full

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self._full) + 2, self.fontMetrics().height() + 2)

    def minimumSizeHint(self):
        return QSize(24, self.fontMetrics().height() + 2)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.setFont(self.font())
        text = self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, self.width())
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)


class Switch(QAbstractButton):
    """An on/off switch (the auto-renew switch)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(40, 22)
        self._hover = False

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        track = QPainterPath()
        track.addRoundedRect(rect, 11, 11)
        if self.isChecked():
            p.fillPath(track, _glow_brush(rect.left(), rect.right()))
            knob_x, knob_color = rect.right() - 17, QColor("white")
        else:
            p.fillPath(track, _color("bg"))
            p.setPen(QPen(_color("accent") if self._hover else _color("line"), 1))
            p.drawPath(track)
            knob_x, knob_color = rect.left() + 3, _color("muted")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(knob_color)
        p.drawEllipse(QRectF(knob_x, rect.top() + 4, 14, 14))


class Chip(QAbstractButton):
    """One role: a dot (amber = eligible, green = active), the name, the time left; red outline + check when ticked."""

    def __init__(self, name, time_text, active, tooltip, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._name, self._time, self._active, self._hover = name, time_text, active, False
        self.setToolTip(tooltip)
        self.setEnabled(not active)
        self.toggled.connect(lambda _checked: self.updateGeometry())

    def update_state(self, time_text, active, tooltip):
        self._time, self._active = time_text, active
        self.setToolTip(tooltip)
        self.setEnabled(not active)
        if active:
            self.setChecked(False)
        self.updateGeometry()
        self.update()

    def _small_font(self):
        font = QFont(self.font())
        font.setPointSizeF(max(6.0, font.pointSizeF() * 0.85)) if font.pointSizeF() > 0 else font.setPixelSize(11)
        return font

    def sizeHint(self):
        fm = self.fontMetrics()
        width = 12 + 8 + 9 + fm.horizontalAdvance(self._name) + 12
        if self._time:
            width += 9 + QFontMetrics(self._small_font()).horizontalAdvance(self._time)
        if self.isChecked():
            width += 20
        return QSize(width + 2, fm.height() + 18)

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        checked = self.isChecked()
        p.fillPath(path, _color("red_tint") if checked else _color("bg"))
        p.setPen(QPen(_color("accent") if (checked or (self._hover and self.isEnabled())) else _color("line"), 1))
        p.drawPath(path)

        mid = rect.center().y()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_color("green_ink" if self._active else "amber_ink"))
        p.drawEllipse(QPointF(rect.left() + 16, mid), 4, 4)

        x = rect.left() + 29
        fm = self.fontMetrics()
        p.setPen(_color("ink"))
        p.setFont(self.font())
        p.drawText(QPointF(x, mid + (fm.ascent() - fm.descent()) / 2.0), self._name)
        x += fm.horizontalAdvance(self._name)
        if self._time:
            small = self._small_font()
            sfm = QFontMetrics(small)
            x += 9
            p.setPen(_color("muted"))
            p.setFont(small)
            p.drawText(QPointF(x, mid + (sfm.ascent() - sfm.descent()) / 2.0), self._time)
            x += sfm.horizontalAdvance(self._time)
        if checked:
            p.setFont(self.font())
            pen = QPen(_color("accent"), 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            cx = x + 10
            p.drawPolyline([QPointF(cx, mid), QPointF(cx + 3.5, mid + 3.5), QPointF(cx + 10, mid - 4)])


class FlowLayout(QLayout):
    """Lays widgets out left to right and wraps them onto new lines (the Qt 'flow layout' example)."""

    def __init__(self, parent=None, h_spacing=8, v_spacing=8):
        super().__init__(parent)
        self._items = []
        self._h = h_spacing
        self._v = v_spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _layout(self, rect, test_only):
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_height = area.x(), area.y(), 0
        for item in self._items:
            if item.isEmpty():
                continue
            hint = item.sizeHint()
            if x + hint.width() > area.right() + 1 and line_height > 0:
                x = area.x()
                y += line_height + self._v
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(x, y, hint.width(), hint.height()))
            x += hint.width() + self._h
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + m.bottom()
