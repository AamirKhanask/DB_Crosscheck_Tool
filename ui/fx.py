"""Hand-painted, animated widgets: backdrop, sky greeting, Bismillah, clock, cards, buttons, progress, tiles, tabs."""
import math
import os
import random
import time
from datetime import datetime

from PyQt6.QtCore import (QEasingCurve, QObject, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, pyqtSignal)
from PyQt6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                         QPixmap, QRadialGradient, QConicalGradient, QBrush)
from PyQt6.QtWidgets import QAbstractButton, QFrame, QSizePolicy, QWidget

from . import content as C
from . import theme as T
from .theme import qc, mix

AA = QPainter.RenderHint.Antialiasing
SMOOTH = QPainter.RenderHint.SmoothPixmapTransform
TEXT_AA = QPainter.RenderHint.TextAntialiasing


def flags(*fs) -> int:
    v = 0
    for f in fs:
        v |= f.value if hasattr(f, "value") else int(f)
    return v


CENTER = flags(Qt.AlignmentFlag.AlignCenter)
WRAP_CENTER = flags(Qt.AlignmentFlag.AlignHCenter, Qt.AlignmentFlag.AlignVCenter, Qt.TextFlag.TextWordWrap)
LEFT_V = flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter)
RIGHT_V = flags(Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignVCenter)


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_out_back(t, s=1.70158):
    t = max(0.0, min(1.0, t)) - 1
    return t * t * ((s + 1) * t + s) + 1


def icon_family():
    from PyQt6.QtGui import QFontDatabase
    have = set(QFontDatabase.families())
    for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if f in have:
            return f
    return None


ICONS = {"open": "", "folder": "", "play": "", "stop": "", "excel": "", "chart": "",
         "bell": "", "bell_off": "", "prev": "", "next": "", "pause": "", "edit": "",
         "search": "", "check": "", "doc": "", "both": "", "refresh": "", "up": "",
         "down": "", "heart": "", "paw": ""}
_ICON_FAMILY = None


def icon_font(size):
    global _ICON_FAMILY
    if _ICON_FAMILY is None:
        _ICON_FAMILY = icon_family() or ""
    f = QFont(_ICON_FAMILY or T.UI_FAMILY)
    f.setPointSizeF(size)
    return f


def rounded(r: QRectF, rad: float) -> QPainterPath:
    p = QPainterPath()
    p.addRoundedRect(r, rad, rad)
    return p


def debug_hour():
    v = os.environ.get("MWLC_HOUR")
    try:
        return float(v) if v else None
    except ValueError:
        return None


def now_hour():
    h = debug_hour()
    if h is not None:
        return h
    n = datetime.now()
    return n.hour + n.minute / 60 + n.second / 3600


# ---------------------------------------------------------------------------------------------- one clock for all animations
class Ticker(QObject):
    tick = pyqtSignal(float)
    _inst = None

    def __init__(self):
        super().__init__()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.frame = 0
        self.timer.timeout.connect(self._emit)
        self.timer.start(16)                      # ~60 Hz; each widget decides how often it really repaints

    def _emit(self):
        self.frame += 1
        self.tick.emit(time.monotonic())

    @classmethod
    def get(cls):
        if cls._inst is None:
            cls._inst = Ticker()
        return cls._inst


def alive(w: QWidget) -> bool:
    """Worth repainting: shown, not folded to zero height, window not minimised."""
    if not w.isVisible() or w.height() < 3 or w.width() < 3:
        return False
    win = w.window()
    return not win.isMinimized()


def due(w, t, fps) -> bool:
    """Frame limiter. All widgets of the same rate repaint on the SAME tick, so the window composites once per frame
    instead of once per widget."""
    step = max(1, int(round(60.0 / fps)))
    return Ticker.get().frame % step == 0


def hipix(w: QWidget, size: QSize = None) -> QPixmap:
    """Transparent pixmap at the screen's pixel density (crisp on scaled displays)."""
    size = size or w.size()
    dpr = w.devicePixelRatioF()
    pm = QPixmap(max(1, int(size.width() * dpr)), max(1, int(size.height() * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    return pm


# ---------------------------------------------------------------------------------------------- background
class Backdrop(QWidget):
    """Black/graphite base with soft royal + maroon light, a faint geometric star lattice and a vignette.
    Rendered once per size into a pixmap: repainting it is a single blit, so nothing behind the cards ever slows down."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self._cache = None
        self._cache_size = QSize()
        self.orbs = [(T.ROYAL, 0.20, 0.20, 0.55, 0.30), (T.MAROON, 0.88, 0.28, 0.50, 0.34),
                     (T.ROYAL_D, 0.72, 0.98, 0.60, 0.30), ("#3A3F4C", 0.30, 0.88, 0.45, 0.20),
                     (T.MAROON_D, 0.04, 0.78, 0.40, 0.30)]

    def _build_cache(self):
        w, h = self.width(), self.height()
        pm = hipix(self)
        p = QPainter(pm)
        p.setRenderHint(AA)
        base = QLinearGradient(0, 0, 0, h)
        base.setColorAt(0, qc("#0B0D13"))
        base.setColorAt(0.5, qc(T.BG0))
        base.setColorAt(1, qc(T.INK))
        p.fillRect(QRectF(0, 0, w, h), base)
        for col, fx_, fy, fr, a in self.orbs:
            r = fr * max(w, h)
            g = QRadialGradient(fx_ * w, fy * h, r)
            g.setColorAt(0, qc(col, a))
            g.setColorAt(1, qc(col, 0))
            p.fillRect(QRectF(0, 0, w, h), g)
        p.setPen(QPen(qc(T.IVORY, 0.028), 1))
        s = 72
        r = s * 0.30
        for gy in range(-1, h // s + 2):
            for gx in range(-1, w // s + 2):
                cx, cy = gx * s + (s / 2 if gy % 2 else 0), gy * s
                p.drawRect(QRectF(cx - r, cy - r, 2 * r, 2 * r))
                p.save()
                p.translate(cx, cy)
                p.rotate(45)
                p.drawRect(QRectF(-r, -r, 2 * r, 2 * r))
                p.restore()
        g = QRadialGradient(w * 0.5, h * 0.42, max(w, h) * 0.75)
        g.setColorAt(0.0, qc("#000000", 0.0))
        g.setColorAt(0.65, qc("#000000", 0.10))
        g.setColorAt(1.0, qc("#000000", 0.62))
        p.fillRect(QRectF(0, 0, w, h), g)
        p.end()
        self._cache, self._cache_size = pm, QSize(w, h)

    def paintEvent(self, e):
        if self._cache is None or self._cache_size != self.size():
            self._build_cache()
        p = QPainter(self)
        r = e.rect()
        p.drawPixmap(r, self._cache, QRectF(r.x() * self._cache.devicePixelRatio(), r.y() * self._cache.devicePixelRatio(),
                                             r.width() * self._cache.devicePixelRatio(),
                                             r.height() * self._cache.devicePixelRatio()).toRect())
        p.end()

# ---------------------------------------------------------------------------------------------- glass card
class GlassCard(QFrame):
    def __init__(self, parent=None, radius=16, accent=False, alpha=0.80):
        super().__init__(parent)
        self.radius, self.accent, self.alpha = radius, accent, alpha
        self.glow = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = rounded(r, self.radius)
        g = QLinearGradient(0, 0, 0, r.height())
        g.setColorAt(0, qc(T.CARD2, self.alpha))
        g.setColorAt(1, qc(T.CARD, self.alpha))
        p.fillPath(path, g)
        b = QLinearGradient(0, 0, 0, r.height())
        b.setColorAt(0, qc(T.IVORY, 0.10 + 0.10 * self.glow))
        b.setColorAt(1, qc(T.IVORY, 0.03))
        p.setPen(QPen(QBrush(b), 1))
        p.drawPath(path)
        if self.accent:
            a = QLinearGradient(r.left() + self.radius, 0, r.right() - self.radius, 0)
            a.setColorAt(0, qc(T.ROYAL_L, 0.0))
            a.setColorAt(0.3, qc(T.ROYAL_L, 0.85))
            a.setColorAt(0.7, qc(T.MAROON_L, 0.85))
            a.setColorAt(1, qc(T.MAROON_L, 0.0))
            p.setPen(QPen(QBrush(a), 2))
            p.drawLine(QPointF(r.left() + self.radius, r.top() + 1), QPointF(r.right() - self.radius, r.top() + 1))
        p.end()


# ---------------------------------------------------------------------------------------------- buttons
class FancyButton(QAbstractButton):
    """kind: primary (royal), danger (maroon), ghost (outline), icon (round, glyph only)."""

    def __init__(self, text="", kind="ghost", icon=None, parent=None, tooltip=None, big=False, small=False):
        super().__init__(parent)
        self.setText(text)
        self.kind, self.icon, self.big, self.small = kind, icon, big, small
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        if tooltip:
            self.setToolTip(tooltip)
        self._hover = 0.0
        self._press = 0.0
        self.ripples = []
        self.shine = None
        self.anim = QVariantAnimation(self, duration=220, easingCurve=QEasingCurve(QEasingCurve.Type.OutCubic))
        self.anim.valueChanged.connect(self._set_hover)
        self._ticking = False
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.glow_margin = 7 if kind in ("primary", "danger") else 0

    def _set_hover(self, v):
        self._hover = float(v)
        self.update()

    def _font(self):
        return T.font(11.5 if self.big else 10, QFont.Weight.DemiBold)

    def sizeHint(self):
        if self.kind == "icon":
            s = 28 if self.small else (40 if self.big else 34)
            return QSize(s, s)
        fm = QFontMetricsF(self._font())
        w = fm.horizontalAdvance(self.text()) + (40 if self.big else 30) + (24 if self.icon else 0)
        h = (46 if self.big else 36)
        return QSize(int(w + 2 * self.glow_margin), int(h + 2 * self.glow_margin))

    def minimumSizeHint(self):
        return self.sizeHint()

    def enterEvent(self, e):
        self._animate_hover(1.0)
        if self.kind == "primary" and self.isEnabled():
            self.shine = time.monotonic()
            self._ensure_tick()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._animate_hover(0.0)
        super().leaveEvent(e)

    def _animate_hover(self, to):
        self.anim.stop()
        self.anim.setStartValue(self._hover)
        self.anim.setEndValue(to)
        self.anim.start()

    def mousePressEvent(self, e):
        if self.isEnabled():
            self.ripples.append((e.position(), time.monotonic()))
            self._press = 1.0
            self._ensure_tick()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._press = 0.0
        self.update()
        super().mouseReleaseEvent(e)

    def _ensure_tick(self):
        if not self._ticking:
            Ticker.get().tick.connect(self._tick)
            self._ticking = True

    def _tick(self, t):
        self.ripples = [(p, s) for p, s in self.ripples if t - s < 0.65]
        if self.shine and t - self.shine > 0.9:
            self.shine = None
        if not self.ripples and not self.shine:
            Ticker.get().tick.disconnect(self._tick)
            self._ticking = False
        self.update()

    def _paint_body(self, p, r, rad, path, h, en):
        if not en:
            p.setOpacity(0.38)
        m = self.glow_margin
        if self.kind in ("primary", "danger"):
            c0, c1, c2 = (T.ROYAL_D, T.ROYAL, T.ROYAL_L) if self.kind == "primary" else (T.MAROON_D, T.MAROON, T.MAROON_L)
            for i in range(m, 0, -1):                   # soft glow
                a = (0.05 + 0.10 * h) * (1 - i / (m + 1))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc(c2, a))
                p.drawRoundedRect(r.adjusted(-i, -i + 2, i, i + 2), rad + i, rad + i)
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, mix(c1, c2, 0.15 + 0.35 * h))
            g.setColorAt(1, mix(c0, c1, 0.4 + 0.4 * h))
            p.fillPath(path, g)
            hl = QLinearGradient(0, r.top(), 0, r.center().y())
            hl.setColorAt(0, qc("#FFFFFF", 0.20))
            hl.setColorAt(1, qc("#FFFFFF", 0.0))
            p.fillPath(rounded(r.adjusted(1, 1, -1, -r.height() / 2), rad - 1), hl)
            p.setPen(QPen(qc("#FFFFFF", 0.14 + 0.12 * h), 1))
            p.drawPath(path)
            fg = qc(T.IVORY)
        elif self.kind == "icon":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc(T.IVORY, 0.04 + 0.08 * h))
            p.drawPath(path)
            p.setPen(QPen(qc(T.ROYAL_L, 0.15 + 0.5 * h), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            fg = mix(T.IVORY2, T.IVORY, h)
        else:
            p.fillPath(path, mix(qc(T.CARD2, 0.85), qc("#222A3A", 0.95), h))
            p.setPen(QPen(mix(T.LINE2, T.ROYAL_L, h), 1))
            p.drawPath(path)
            fg = mix(T.IVORY2, T.IVORY, h)
        p.setPen(fg)
        if self.kind == "icon":
            p.setFont(icon_font(10 if self.small else (14 if self.big else 12)))
            p.drawText(r, CENTER, ICONS.get(self.icon, self.icon or ""))
        else:
            f = self._font()
            fm = QFontMetricsF(f)
            tw = fm.horizontalAdvance(self.text())
            iw = 24 if self.icon else 0
            x0 = r.center().x() - (tw + iw) / 2
            if self.icon:
                p.setFont(icon_font(11.5 if self.big else 10.5))
                p.drawText(QRectF(x0, r.top(), 18, r.height()), CENTER, ICONS.get(self.icon, self.icon))
            p.setFont(f)
            p.drawText(QRectF(x0 + iw, r.top(), tw + 2, r.height()), LEFT_V, self.text())

    def paintEvent(self, _e):
        m = self.glow_margin
        r = QRectF(self.rect()).adjusted(m + 0.5, m + 0.5, -m - 0.5, -m - 0.5)
        en = self.isEnabled()
        h = round((self._hover if en else 0.0) * 12) / 12      # 13 hover levels, each painted once then cached
        rad = r.height() / 2 if self.kind == "icon" else 11
        path = rounded(r, rad)
        key = (self.width(), self.height(), self.devicePixelRatioF(), en, h, self.text(), self.icon, self.kind)
        cache = self.__dict__.setdefault("_looks", {})
        pm = cache.get(key)
        if pm is None:
            if len(cache) > 40:
                cache.clear()
            pm = hipix(self)
            bp = QPainter(pm)
            bp.setRenderHint(AA)
            bp.setRenderHint(TEXT_AA)
            self._paint_body(bp, r, rad, path, h, en)
            bp.end()
            cache[key] = pm
        p = QPainter(self)
        p.setRenderHint(AA)
        if self._press and en:
            p.setRenderHint(SMOOTH)
            p.translate(r.center())
            p.scale(0.975, 0.975)
            p.translate(-r.center())
        p.drawPixmap(0, 0, pm)
        now = time.monotonic()
        if self.ripples:                                   # click ripples
            p.save()
            p.setClipPath(path)
            for pos, s in self.ripples:
                k = (now - s) / 0.65
                rr = ease_out_cubic(k) * max(r.width(), r.height()) * 1.2
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc("#FFFFFF", 0.28 * (1 - k)))
                p.drawEllipse(pos, rr, rr)
            p.restore()
        if self.shine:
            k = (now - self.shine) / 0.9
            p.save()
            p.setClipPath(path)
            x = r.left() - 60 + (r.width() + 120) * ease_out_cubic(k)
            g = QLinearGradient(x - 40, 0, x + 40, 0)
            g.setColorAt(0, qc("#FFFFFF", 0))
            g.setColorAt(0.5, qc("#FFFFFF", 0.28))
            g.setColorAt(1, qc("#FFFFFF", 0))
            p.fillRect(r, g)
            p.restore()
        if self.hasFocus() and en:
            p.setPen(QPen(qc(T.ROYAL_L, 0.7), 1.2, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(rounded(r.adjusted(-2, -2, 2, 2), rad + 2))
        p.end()

# ---------------------------------------------------------------------------------------------- spinner
class Spinner(QWidget):
    def __init__(self, size=22, parent=None, color=T.ROYAL_L):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.color = color
        self.t0 = time.monotonic()
        Ticker.get().tick.connect(lambda t: alive(self) and due(self, t, 60) and self.update())

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        s = self.width()
        r = QRectF(2.5, 2.5, s - 5, s - 5)
        p.setPen(QPen(qc(T.IVORY, 0.08), 2.5))
        p.drawEllipse(r)
        t = time.monotonic() - self.t0
        g = QConicalGradient(r.center(), -t * 360)
        g.setColorAt(0, qc(self.color, 1))
        g.setColorAt(0.7, qc(T.MAROON_L, 0.0))
        g.setColorAt(1, qc(self.color, 1))
        pen = QPen(QBrush(g), 2.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(r, int(-t * 360 * 16), int(260 * 16))
        p.end()


# ---------------------------------------------------------------------------------------------- progress
class GlowProgress(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(16)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.target = 0.0
        self.shown = 0.0
        self.busy = False
        self.t0 = time.monotonic()
        Ticker.get().tick.connect(self._tick)

    def sizeHint(self):
        return QSize(200, 16)

    def set_value(self, v, instant=False):
        self.target = max(0.0, min(100.0, float(v)))
        if instant:
            self.shown = self.target
        self.update()

    def _tick(self, _t):
        if not alive(self):
            return
        if abs(self.target - self.shown) > 0.05:
            self.shown += (self.target - self.shown) * 0.18
        if self.busy or 0 < self.shown < 100 or abs(self.target - self.shown) > 0.05:
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(1, 3, -1, -3)
        rad = r.height() / 2
        track = rounded(r, rad)
        p.fillPath(track, qc(T.FIELD))
        p.setPen(QPen(qc(T.LINE2), 1))
        p.drawPath(track)
        t = time.monotonic() - self.t0
        w = r.width() * self.shown / 100.0
        if self.busy and self.shown < 0.5:
            seg = r.width() * 0.28
            x = r.left() - seg + (r.width() + seg) * ((t * 0.55) % 1.0)
            fill = QRectF(x, r.top(), seg, r.height()).intersected(r)
        else:
            fill = QRectF(r.left(), r.top(), w, r.height())
        if fill.width() > 0.5:
            p.save()
            p.setClipPath(track)
            g = QLinearGradient(r.left(), 0, r.right(), 0)
            g.setColorAt(0, qc(T.ROYAL_D))
            g.setColorAt(0.55, qc(T.ROYAL_L))
            g.setColorAt(1, qc(T.MAROON_L))
            fp = rounded(fill, rad)
            p.fillPath(fp, g)
            p.setClipPath(fp, Qt.ClipOperation.IntersectClip)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc("#FFFFFF", 0.10))
            off = (t * 26) % 18
            x = fill.left() - 18 + off
            while x < fill.right():
                stripe = QPainterPath()
                stripe.moveTo(x, r.bottom())
                stripe.lineTo(x + 8, r.bottom())
                stripe.lineTo(x + 8 + r.height(), r.top())
                stripe.lineTo(x + r.height(), r.top())
                p.drawPath(stripe)
                x += 18
            hl = QLinearGradient(0, r.top(), 0, r.bottom())
            hl.setColorAt(0, qc("#FFFFFF", 0.22))
            hl.setColorAt(0.5, qc("#FFFFFF", 0.0))
            p.fillRect(fill, hl)
            p.restore()
            if not self.busy or self.shown >= 0.5:
                gx = fill.right()
                rg = QRadialGradient(gx, r.center().y(), r.height() * 1.6)
                rg.setColorAt(0, qc("#FFFFFF", 0.55))
                rg.setColorAt(1, qc(T.ROYAL_L, 0.0))
                p.setBrush(rg)
                p.drawEllipse(QPointF(gx, r.center().y()), r.height() * 1.6, r.height() * 1.6)
        p.end()


# ---------------------------------------------------------------------------------------------- stat tile
class StatTile(QWidget):
    def __init__(self, caption, color, parent=None):
        super().__init__(parent)
        self.caption, self.color = caption, color
        self.value = None
        self.shown = 0.0
        self.anim = QVariantAnimation(self, duration=1400, easingCurve=QEasingCurve(QEasingCurve.Type.OutCubic))
        self.anim.valueChanged.connect(self._set_shown)
        self.hover = 0.0
        self.hanim = QVariantAnimation(self, duration=200)
        self.hanim.valueChanged.connect(lambda v: (setattr(self, "hover", float(v)), self.update()))
        self.setMinimumSize(120, 80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _set_shown(self, v):
        self.shown = float(v)
        self.update()

    def set_value(self, v):
        self.value = v
        if v is None:
            self.anim.stop()
            self.shown = 0
            self.update()
            return
        self.anim.stop()
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(float(v))
        self.anim.start()

    def text(self):
        return "-" if self.value is None else f"{int(round(self.value)):,}"

    def enterEvent(self, e):
        self.hanim.stop(); self.hanim.setStartValue(self.hover); self.hanim.setEndValue(1.0); self.hanim.start()

    def leaveEvent(self, e):
        self.hanim.stop(); self.hanim.setStartValue(self.hover); self.hanim.setEndValue(0.0); self.hanim.start()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(1, 1 + 3 * (1 - self.hover), -1, -1 - 3 * self.hover)
        path = rounded(r, 13)
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, qc("#1E2431", 0.92))
        g.setColorAt(1, qc("#151A24", 0.92))
        p.fillPath(path, g)
        rg = QRadialGradient(r.right() - 10, r.top() + 10, r.width() * 0.9)
        rg.setColorAt(0, qc(self.color, 0.16 + 0.10 * self.hover))
        rg.setColorAt(1, qc(self.color, 0.0))
        p.fillPath(path, rg)
        p.setPen(QPen(mix(qc(T.LINE2), qc(self.color, 0.8), self.hover * 0.8), 1))
        p.drawPath(path)
        bar = QRectF(r.left() + 12, r.top() + 10, 4, 24)
        p.fillPath(rounded(bar, 2), qc(self.color))
        v = "-" if self.value is None else f"{int(round(self.shown)):,}"
        p.setPen(qc(T.IVORY) if self.value is not None else qc(T.GREY2))
        p.setFont(T.font(18, QFont.Weight.Bold, T.DISPLAY_FAMILY))
        p.drawText(QRectF(r.left() + 24, r.top() + 4, r.width() - 30, 36), LEFT_V, v)
        p.setPen(qc(T.GREY))
        p.setFont(T.font(8.8, QFont.Weight.Medium))
        p.drawText(QRectF(r.left() + 14, r.top() + 42, r.width() - 22, r.height() - 44),
                   flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignTop, Qt.TextFlag.TextWordWrap), self.caption)
        p.end()


# ---------------------------------------------------------------------------------------------- segmented tabs
class SegmentedTabs(QWidget):
    changed = pyqtSignal(int)

    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.items = list(items)
        self.badges = [""] * len(items)
        self.index = 0
        self.ind = None                      # QRectF of the indicator (animated)
        self.hover = -1
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.anim = QVariantAnimation(self, duration=380, easingCurve=QEasingCurve(QEasingCurve.Type.OutBack))
        self.anim.valueChanged.connect(self._set_ind)
        self.setFixedHeight(46)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def _font(self):
        return T.font(10.5, QFont.Weight.DemiBold)

    def _rects(self):
        fm = QFontMetricsF(self._font())
        x, out = 5.0, []
        for i, it in enumerate(self.items):
            w = fm.horizontalAdvance(it) + 44 + (fm.horizontalAdvance(self.badges[i]) + 16 if self.badges[i] else 0)
            out.append(QRectF(x, 5, w, self.height() - 10))
            x += w + 4
        return out

    def sizeHint(self):
        rs = self._rects()
        return QSize(int(rs[-1].right() + 5), 46)

    def set_badge(self, i, text):
        self.badges[i] = text
        self.updateGeometry()
        self.resize(self.sizeHint())
        self.ind = self._rects()[self.index]
        self.update()

    def _set_ind(self, v):
        self.ind = v
        self.update()

    def set_index(self, i, emit=True):
        if i == self.index and self.ind is not None:
            return
        rs = self._rects()
        self.anim.stop()
        self.anim.setStartValue(self.ind or rs[i])
        self.anim.setEndValue(rs[i])
        self.index = i
        self.anim.start()
        if emit:
            self.changed.emit(i)

    def mouseMoveEvent(self, e):
        h = next((i for i, r in enumerate(self._rects()) if r.contains(e.position())), -1)
        if h != self.hover:
            self.hover = h
            self.update()

    def leaveEvent(self, _e):
        self.hover = -1
        self.update()

    def mousePressEvent(self, e):
        for i, r in enumerate(self._rects()):
            if r.contains(e.position()):
                self.set_index(i)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.fillPath(rounded(r, r.height() / 2), qc(T.CARD, 0.85))
        p.setPen(QPen(qc(T.IVORY, 0.08), 1))
        p.drawPath(rounded(r, r.height() / 2))
        rs = self._rects()
        ind = self.ind or rs[self.index]
        for i in range(3, 0, -1):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc(T.ROYAL, 0.08 * (4 - i) / 3))
            p.drawRoundedRect(ind.adjusted(-i, -i + 1, i, i + 1), ind.height() / 2 + i, ind.height() / 2 + i)
        g = QLinearGradient(ind.topLeft(), ind.bottomRight())
        g.setColorAt(0, qc(T.ROYAL))
        g.setColorAt(1, qc(T.ROYAL_D))
        p.fillPath(rounded(ind, ind.height() / 2), g)
        p.setPen(QPen(qc("#FFFFFF", 0.18), 1))
        p.drawPath(rounded(ind, ind.height() / 2))
        f = self._font()
        p.setFont(f)
        fm = QFontMetricsF(f)
        for i, (it, rr) in enumerate(zip(self.items, rs)):
            active = i == self.index
            p.setPen(qc(T.IVORY) if active else (qc(T.IVORY2) if i == self.hover else qc(T.GREY)))
            if self.badges[i]:
                bw = fm.horizontalAdvance(self.badges[i]) + 12
                tw = fm.horizontalAdvance(it)
                x0 = rr.center().x() - (tw + 6 + bw) / 2
                p.drawText(QRectF(x0, rr.top(), tw + 2, rr.height()), LEFT_V, it)
                br = QRectF(x0 + tw + 8, rr.center().y() - 10, bw, 20)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc(T.MAROON_L if not active else "#FFFFFF", 0.9 if not active else 0.22))
                p.drawRoundedRect(br, 10, 10)
                p.setPen(qc(T.IVORY))
                p.setFont(T.font(8.5, QFont.Weight.Bold))
                p.drawText(br, CENTER, self.badges[i])
                p.setFont(f)
            else:
                p.drawText(rr, CENTER, it)
        p.end()


# ---------------------------------------------------------------------------------------------- clock
class ClockWidget(QWidget):
    """Live time with rolling digits, a seconds ring, the day and the date. Digits, AM/PM and the date are cached once a
    minute; each frame only draws the seconds ring and the blinking colon (and the digits while they roll)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(270, 62)
        self.prev = ""
        self.changed = {}                   # index -> (old char, start time)
        self._static = None
        self._skey = None
        self._geo = None
        Ticker.get().tick.connect(self._tick)

    def _tick(self, t):
        if alive(self) and (self.changed or due(self, t, 30)):
            self.update()

    def _geometry(self):
        if self._geo is None:
            big = T.font(23, QFont.Weight.DemiBold, T.DISPLAY_FAMILY)
            fm = QFontMetricsF(big)
            dw = max(fm.horizontalAdvance(d) for d in "0123456789")
            cw = fm.horizontalAdvance(":")
            small = T.font(9.4, QFont.Weight.DemiBold, T.DISPLAY_FAMILY)
            sfm = QFontMetricsF(small)
            side_w = max(sfm.horizontalAdvance("PM"), sfm.horizontalAdvance("00")) + 6
            ring = 34
            total = ring + 12 + 4 * dw + cw + 8 + side_w
            x0 = self.width() - total
            top, th = 2, fm.height()
            slots, x = [], x0 + ring + 12
            colon_x = 0
            for i in range(4):
                slots.append(x)
                x += dw
                if i == 1:
                    colon_x = x
                    x += cw
            self._geo = dict(big=big, small=small, dw=dw, cw=cw, side_w=side_w, ring=ring, x0=x0, top=top, th=th,
                             slots=slots, colon_x=colon_x, ampm_x=x + 8)
        return self._geo

    def _digit_pen(self, g):
        lg = QLinearGradient(0, g["top"], 0, g["top"] + g["th"])
        lg.setColorAt(0, qc(T.IVORY))
        lg.setColorAt(1, qc("#C7D3FF"))
        return QPen(QBrush(lg), 1)

    def _build_static(self, n, cur, with_digits):
        g = self._geometry()
        pm = hipix(self)
        p = QPainter(pm)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        if with_digits:
            p.setFont(g["big"])
            p.setPen(self._digit_pen(g))
            for sx, ch in zip(g["slots"], cur):
                p.drawText(QRectF(sx, g["top"], g["dw"], g["th"]), CENTER, ch)
        p.setFont(g["small"])
        p.setPen(qc(T.ROYAL_L))
        p.drawText(QRectF(g["ampm_x"], g["top"], g["side_w"], g["th"]), LEFT_V, n.strftime("%p"))
        day = n.strftime("%A")
        date = f"{n.day} {n.strftime('%B %Y')}"
        f1, f2 = T.font(9.4, QFont.Weight.DemiBold), T.font(9.4)
        w1 = QFontMetricsF(f1).horizontalAdvance(day)
        w2 = QFontMetricsF(f2).horizontalAdvance("  ·  " + date)
        y = g["top"] + g["th"] + 2
        xr = self.width() - (w1 + w2) - 2
        p.setFont(f1)
        p.setPen(qc(T.IVORY))
        p.drawText(QRectF(xr, y, w1 + 2, 18), LEFT_V, day)
        p.setFont(f2)
        p.setPen(qc(T.GREY))
        p.drawText(QRectF(xr + w1, y, w2 + 2, 18), LEFT_V, "  ·  " + date)
        ring, cx, cy = g["ring"], g["x0"] + g["ring"] / 2, g["top"] + g["th"] / 2 + 1
        p.setPen(QPen(qc(T.IVORY, 0.08), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), ring / 2 - 3, ring / 2 - 3)
        p.end()
        return pm

    def paintEvent(self, _e):
        n = datetime.now()
        hh = n.strftime("%I").lstrip("0") or "12"
        cur = f"{hh:>2}{n.strftime('%M')}"
        now_t = time.monotonic()
        if self.prev and cur != self.prev:
            for i, (a, b) in enumerate(zip(self.prev.ljust(len(cur)), cur)):
                if a != b:
                    self.changed[i] = (a, now_t)
        self.prev = cur
        g = self._geometry()
        rolling = bool(self.changed)
        key = (cur, n.strftime("%p%A%d"), self.devicePixelRatioF(), rolling)
        if key != self._skey:
            self._static = self._build_static(n, cur, not rolling)
            self._skey = key
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        p.drawPixmap(0, 0, self._static)
        # seconds ring
        ring, cx, cy = g["ring"], g["x0"] + g["ring"] / 2, g["top"] + g["th"] / 2 + 1
        sec = n.second + n.microsecond / 1e6
        cg = QConicalGradient(QPointF(cx, cy), 90)
        cg.setColorAt(0, qc(T.MAROON_L))
        cg.setColorAt(0.5, qc(T.ROYAL_L))
        cg.setColorAt(1, qc(T.ROYAL))
        pen = QPen(QBrush(cg), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        rr = QRectF(cx - ring / 2 + 3, cy - ring / 2 + 3, ring - 6, ring - 6)
        p.drawArc(rr, 90 * 16, int(-sec / 60 * 360 * 16))
        ang = math.radians(90 - sec / 60 * 360)
        dot = QPointF(cx + math.cos(ang) * (ring / 2 - 3), cy - math.sin(ang) * (ring / 2 - 3))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc("#FFFFFF", 0.35))
        p.drawEllipse(dot, 4.5, 4.5)
        p.setBrush(qc("#FFFFFF", 0.95))
        p.drawEllipse(dot, 2.2, 2.2)
        p.setPen(qc(T.IVORY2))
        p.setFont(T.font(8, QFont.Weight.Bold, T.DISPLAY_FAMILY))
        p.drawText(QRectF(cx - 14, cy - 8, 28, 16), CENTER, f"{n.second:02d}")
        # digits while they roll
        if rolling:
            p.setFont(g["big"])
            p.setPen(self._digit_pen(g))
            for i, (sx, ch) in enumerate(zip(g["slots"], cur)):
                box = QRectF(sx, g["top"], g["dw"], g["th"])
                old = self.changed.get(i)
                if old and now_t - old[1] > 0.6:
                    self.changed.pop(i, None)
                    old = None
                if old:
                    k = ease_out_back(min(1.0, (now_t - old[1]) / 0.55), 1.2)
                    p.save()
                    p.setClipRect(box.adjusted(0, -2, 0, 2))
                    p.drawText(box.translated(0, -k * g["th"]), CENTER, old[0])
                    p.drawText(box.translated(0, (1 - k) * g["th"]), CENTER, ch)
                    p.restore()
                else:
                    p.drawText(box, CENTER, ch)
        blink = 0.35 + 0.65 * (0.5 + 0.5 * math.cos(sec * math.pi * 2))
        p.setFont(g["big"])
        p.setPen(qc(T.MAROON_L, blink))
        p.drawText(QRectF(g["colon_x"], g["top"] - 2, g["cw"], g["th"]), CENTER, ":")
        p.end()


# ---------------------------------------------------------------------------------------------- emblem / logo
def _octagon(c, r):
    path = QPainterPath()
    for i in range(8):
        a = math.radians(22.5 + i * 45)
        pt = QPointF(c.x() + r * math.cos(a), c.y() + r * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    return path


def paint_emblem(p: QPainter, rect: QRectF, t: float = 0.0, sweep=True):
    """Rounded octagon emblem with royal->maroon gradient and 'MW'."""
    p.save()
    p.setRenderHint(AA)
    c = rect.center()
    r = min(rect.width(), rect.height()) / 2
    path = _octagon(c, r)
    g = QLinearGradient(rect.topLeft(), rect.bottomRight())
    g.setColorAt(0, qc(T.ROYAL_L))
    g.setColorAt(0.5, qc(T.ROYAL_D))
    g.setColorAt(1, qc(T.MAROON))
    p.fillPath(path, g)
    hl = QRadialGradient(c.x() - r * 0.4, c.y() - r * 0.5, r * 1.2)
    hl.setColorAt(0, qc("#FFFFFF", 0.35))
    hl.setColorAt(1, qc("#FFFFFF", 0.0))
    p.fillPath(path, hl)
    if sweep:
        paint_emblem_sweep(p, rect, t)
    p.setPen(QPen(qc("#FFFFFF", 0.25), 1))
    p.drawPath(path)
    f = QFont(T.DISPLAY_FAMILY)
    f.setPixelSize(max(4, int(r * 0.80)))
    f.setWeight(QFont.Weight.Black)
    tp = QPainterPath()
    tp.addText(0, 0, f, "MW")
    br = tp.boundingRect()
    k = (r * 1.15) / max(1.0, br.width())
    if k < 1:
        from PyQt6.QtGui import QTransform
        tp = QTransform().scale(k, k).map(tp)
        br = tp.boundingRect()
    tp.translate(c.x() - br.center().x(), c.y() - br.center().y())
    p.fillPath(tp, qc(T.IVORY))
    p.restore()


def paint_emblem_sweep(p: QPainter, rect: QRectF, t: float):
    c = rect.center()
    r = min(rect.width(), rect.height()) / 2
    sweep = QConicalGradient(c, -t * 120)
    sweep.setColorAt(0, qc("#FFFFFF", 0.9))
    sweep.setColorAt(0.15, qc("#FFFFFF", 0.0))
    sweep.setColorAt(1, qc("#FFFFFF", 0.0))
    p.setPen(QPen(QBrush(sweep), max(1.0, r * 0.07)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(_octagon(c, r))


class Emblem(QWidget):
    """Emblem body cached; only the glint running round the edge is drawn per frame."""

    def __init__(self, size=46, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.t0 = time.monotonic()
        self._base = None
        Ticker.get().tick.connect(self._tick)

    def _tick(self, t):
        if alive(self) and due(self, t, 30):
            self.update()

    def paintEvent(self, _e):
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        if self._base is None or self._base.devicePixelRatio() != self.devicePixelRatioF():
            self._base = hipix(self)
            bp = QPainter(self._base)
            paint_emblem(bp, r, 0, sweep=False)
            bp.end()
        p = QPainter(self)
        p.setRenderHint(AA)
        p.drawPixmap(0, 0, self._base)
        paint_emblem_sweep(p, r, time.monotonic() - self.t0)
        p.end()

# ---------------------------------------------------------------------------------------------- Bismillah
class BismillahBanner(QWidget):
    """The calligraphy, its glow, ornaments and translation are drawn once per size; each frame only adds the moving
    shine (a cheap image composite) and the two turning stars."""
    HEIGHT = 70

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.t0 = time.monotonic()
        self._path = None
        self._pkey = None
        self._key = None
        Ticker.get().tick.connect(self._tick)

    def _tick(self, t):
        if alive(self) and due(self, t, 30):
            self.update()

    def sizeHint(self):
        return QSize(520, self.HEIGHT)

    def _text_path(self, h):
        key = (h, T.ARABIC_FAMILY)
        if self._pkey == key:
            return self._path
        path = QPainterPath()
        if T.HAS_AMIRI:
            path.addText(0, 0, T.font(h * 0.36, QFont.Weight.Normal, T.ARABIC_FAMILY), C.BISMILLAH)
        else:
            path.addText(0, 0, T.font(h * 0.58, QFont.Weight.Normal, "Times New Roman"), C.BISMILLAH_LIGATURE)
        self._path, self._pkey = path, key
        return path

    def _build(self):
        W, H = self.width(), self.height()
        path = self._text_path(56)
        br = path.boundingRect()
        sc = min(1.0, (W * 0.92) / max(1.0, br.width()))
        cy = 27
        self.cy, self.tw, self.br, self.sc = cy, br.width() * sc, br, sc
        static = hipix(self)
        p = QPainter(static)
        p.setRenderHint(AA)
        p.save()
        p.translate(W / 2, cy)
        p.scale(sc, sc)
        p.translate(-br.center().x(), -br.center().y())
        for w_, a in ((10, 0.05), (6, 0.08), (3, 0.12)):
            pen = QPen(qc(T.ROYAL_L, a), w_)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        g = QLinearGradient(br.left(), br.top(), br.right(), br.bottom())
        g.setColorAt(0, qc("#E9DCC8"))
        g.setColorAt(0.45, qc(T.IVORY))
        g.setColorAt(1, qc("#C9D4FF"))
        p.fillPath(path, g)
        p.restore()
        self.stars = []
        room = W / 2 - 10 - (self.tw / 2 + 18)
        for side in ((-1, 1) if room > 36 else ()):
            x0 = W / 2 + side * (self.tw / 2 + 18)
            x1 = W / 2 + side * min(W / 2 - 10, self.tw / 2 + 18 + max(40, W * 0.16))
            g = QLinearGradient(x0, 0, x1, 0)
            g.setColorAt(0, qc(T.MAROON_L, 0.9))
            g.setColorAt(0.5, qc(T.ROYAL_L, 0.5))
            g.setColorAt(1, qc(T.ROYAL_L, 0.0))
            p.setPen(QPen(QBrush(g), 1.4))
            p.drawLine(QPointF(x0 + side * 12, cy), QPointF(x1, cy))
            p.setPen(QPen(QBrush(g), 0.8))
            p.drawLine(QPointF(x0 + side * 22, cy + 5), QPointF(x0 + side * (abs(x1 - x0) * 0.6), cy + 5))
            p.drawLine(QPointF(x0 + side * 22, cy - 5), QPointF(x0 + side * (abs(x1 - x0) * 0.6), cy - 5))
            self.stars.append((x0, side))
        p.setPen(qc(T.GREY))
        txt = C.BISMILLAH_EN.upper()
        for sz, sp in ((8.0, 108), (7.6, 104), (7.0, 100), (6.6, 100)):
            f = T.font(sz, QFont.Weight.Medium, spacing=sp)
            if QFontMetricsF(f).horizontalAdvance(txt) <= W - 6:
                break
        p.setFont(f)
        p.drawText(QRectF(0, H - 18, W, 16), CENTER, txt)
        p.end()
        # white silhouette of the letters, used as the mask for the moving shine
        dpr = self.devicePixelRatioF()
        mask = QImage(static.width(), static.height(), QImage.Format.Format_ARGB32_Premultiplied)
        mask.setDevicePixelRatio(dpr)
        mask.fill(Qt.GlobalColor.transparent)
        mp = QPainter(mask)
        mp.setRenderHint(AA)
        mp.translate(W / 2, cy)
        mp.scale(sc, sc)
        mp.translate(-br.center().x(), -br.center().y())
        mp.fillPath(path, qc("#FFFFFF"))
        mp.end()
        self._static, self._mask, self._key = static, mask, (W, H, dpr)

    def paintEvent(self, _e):
        W = self.width()
        if self._key != (W, self.height(), self.devicePixelRatioF()):
            self._build()
        t = time.monotonic() - self.t0
        p = QPainter(self)
        p.setRenderHint(AA)
        p.drawPixmap(0, 0, self._static)
        k = (t % 6.0) / 6.0
        if k < 0.75:                                       # shine passes, then rests a moment
            kk = k / 0.75
            x0 = W / 2 - self.tw / 2
            sx = x0 - self.tw * 0.25 + self.tw * 1.5 * kk
            shine = QImage(self._mask)
            sp = QPainter(shine)
            sp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            sh = QLinearGradient(sx - self.tw * 0.10, 0, sx + self.tw * 0.10, self.height())
            sh.setColorAt(0, qc("#FFFFFF", 0))
            sh.setColorAt(0.5, qc("#FFFFFF", 0.85))
            sh.setColorAt(1, qc("#FFFFFF", 0))
            sp.fillRect(QRectF(0, 0, W, self.height()), sh)
            sp.end()
            p.drawImage(0, 0, shine)
        for x0, side in self.stars:                        # eight-point stars
            p.save()
            p.translate(x0, self.cy)
            p.rotate(t * 20 * side)
            r = 6
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc(T.MAROON_L))
            p.drawRect(QRectF(-r, -r, 2 * r, 2 * r))
            p.rotate(45)
            p.setBrush(qc(T.ROYAL_L))
            p.drawRect(QRectF(-r, -r, 2 * r, 2 * r))
            p.setBrush(qc(T.IVORY))
            p.drawEllipse(QPointF(0, 0), 2.2, 2.2)
            p.restore()
        p.end()

# ---------------------------------------------------------------------------------------------- sky + greeting
SKY_KEYS = [  # hour, top, middle, horizon
    (0.0, "#03050C", "#0A1030", "#151B3F"),
    (4.3, "#05081A", "#141A45", "#2F2048"),
    (5.4, "#15205A", "#4A2C5E", "#B4585A"),
    (6.4, "#22449C", "#7A5B98", "#F2A36C"),
    (8.0, "#1E4CC6", "#4C7BE6", "#AFCBF6"),
    (12.0, "#1A47C2", "#3E78F0", "#A4C8FF"),
    (15.5, "#2148B5", "#5C84DA", "#E7D2A4"),
    (17.4, "#1A2A72", "#8E3A5A", "#F2894C"),
    (18.4, "#0E1640", "#3E1838", "#7D1F31"),
    (19.6, "#060A1E", "#111843", "#2A1B3E"),
    (24.0, "#03050C", "#0A1030", "#151B3F"),
]
PHASE_LABEL = {"fajr": "FAJR  ·  DAWN", "morning": "MORNING", "noon": "MIDDAY", "afternoon": "AFTERNOON",
               "evening": "SUNSET", "night": "NIGHT", "late": "MIDNIGHT"}


def sky_colors(h):
    for (h0, *a), (h1, *b) in zip(SKY_KEYS, SKY_KEYS[1:]):
        if h0 <= h <= h1:
            k = (h - h0) / (h1 - h0) if h1 > h0 else 0
            k = k * k * (3 - 2 * k)
            return [mix(x, y, k) for x, y in zip(a, b)]
    return [qc(x) for x in SKY_KEYS[0][1:]]


def night_amount(h):
    if 6.3 <= h <= 17.8:
        return 0.0
    if h < 4.6 or h > 19.4:
        return 1.0
    if h < 6.3:
        return 1 - (h - 4.6) / 1.7
    return (h - 17.8) / 1.6


class SkyGreeting(QWidget):
    """Time-of-day sky with greeting. The sky gradient and the hills/mosque/shade are cached (rebuilt once a minute or on
    resize); each frame only draws the moving parts: stars, sun or moon, clouds, birds and the text."""
    nameClicked = pyqtSignal()
    FPS = 30

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.name = ""
        rnd = random.Random(7)
        self.stars = [(rnd.random(), rnd.random() * 0.72, rnd.uniform(0.6, 1.8), rnd.uniform(0, 6.3), rnd.uniform(0.8, 2.6))
                      for _ in range(80)]
        self.clouds = []
        for _ in range(5):
            puffs = [(rnd.uniform(-1, 1), rnd.uniform(-0.25, 0.25), rnd.uniform(0.35, 0.6)) for _ in range(6)]
            path = QPainterPath()
            path.setFillRule(Qt.FillRule.WindingFill)
            for dx, dy, r in puffs:
                path.addEllipse(QPointF(dx * 60, dy * 40), r * 48, r * 36)
            path.addRoundedRect(QRectF(-60, -6, 120, 22), 11, 11)
            self.clouds.append((rnd.random(), rnd.uniform(0.12, 0.42), rnd.uniform(0.55, 0.95), rnd.uniform(0.006, 0.016), path))
        self.t0 = time.monotonic()
        self.shoot = None
        self.next_shoot = self.t0 + 4
        self.birds = None
        self.next_birds = self.t0 + 6
        self.next_pick = self.t0 + 5
        self.phase = None
        self.headline, self.subline = "", ""
        self.type_start = self.t0
        self.last_pick = 0
        self._layers = None
        self._lkey = None
        self.hover_text = False
        self.text_rect = QRectF()
        Ticker.get().tick.connect(self._tick)
        self._pick(True)

    def set_name(self, name):
        self.name = (name or "").strip()
        self._pick(True, keep=True)

    def full_headline(self):
        return f"{self.headline}, {self.name}" if self.name else self.headline

    def _pick(self, force=False, keep=False):
        ph = C.phase_for(now_hour())
        if force or ph != self.phase or time.monotonic() - self.last_pick > 420:
            heads, subs = C.GREETINGS[ph]
            if not (keep and self.headline and ph == self.phase):
                self.headline = random.choice(heads)
                self.subline = random.choice(subs)
            self.phase = ph
            self.type_start = time.monotonic()
            self.last_pick = time.monotonic()
            self._lkey = None
            self.update()

    def _tick(self, t):
        if not alive(self) or not due(self, t, self.FPS):
            return
        if t >= self.next_pick:
            self.next_pick = t + 5
            self._pick()
        h = now_hour()
        night = night_amount(h)
        if night > 0.4 and t > self.next_shoot and self.shoot is None:
            rnd = random.random
            self.shoot = (t, rnd() * 0.6 + 0.3, rnd() * 0.25 + 0.05, rnd() * 0.25 + 0.2)
        if self.shoot and t - self.shoot[0] > 1.1:
            self.shoot = None
            self.next_shoot = t + random.uniform(7, 16)
        if night < 0.5 and t > self.next_birds and self.birds is None:
            self.birds = (t, random.uniform(0.15, 0.35), random.choice((-1, 1)))
        if self.birds and t - self.birds[0] > 14:
            self.birds = None
            self.next_birds = t + random.uniform(18, 40)
        self.update()

    def mouseMoveEvent(self, e):
        h = self.text_rect.contains(e.position())
        if h != self.hover_text:
            self.hover_text = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, _e):
        self.hover_text = False
        self.update()

    def mousePressEvent(self, e):
        if self.text_rect.contains(e.position()):
            self.nameClicked.emit()

    # ---- cached layers
    def _build_layers(self, W, H, hour):
        top, mid, hor = sky_colors(hour)
        night = night_amount(hour)
        back = hipix(self)
        p = QPainter(back)
        g = QLinearGradient(0, 0, 0, H * 0.85)
        g.setColorAt(0, top)
        g.setColorAt(0.55, mid)
        g.setColorAt(1, hor)
        p.fillRect(QRectF(0, 0, W, H), g)
        p.end()
        front = hipix(self)
        p = QPainter(front)
        p.setRenderHint(AA)
        cols = [mix(hor, "#0B0E1A", 0.45 + 0.3 * night), mix(hor, "#090B14", 0.68 + 0.2 * night),
                mix("#0C0F18", T.MAROON_D, 0.18)]
        specs = [(0.70, H * 0.06, 0.010, 0.0), (0.78, H * 0.05, 0.016, 1.3), (0.88, H * 0.035, 0.023, 2.6)]
        hills = []
        for base, amp, f, ph in specs:
            path = QPainterPath()
            path.moveTo(0, H)
            x = 0.0
            while x <= W + 8:
                path.lineTo(x, H * base - amp * math.sin(x * f + ph) - amp * 0.6 * math.sin(x * f * 2.3 + ph * 1.7))
                x += 6
            path.lineTo(W, H)
            path.closeSubpath()
            hills.append(path)
        p.fillPath(hills[0], cols[0])
        p.fillPath(hills[1], cols[1])
        m = H / 236.0                                         # mosque, designed at 236 px height
        p.save()
        p.translate(W * 0.80, H * 0.80)
        p.scale(m, m)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(cols[1])
        body = QPainterPath()
        body.setFillRule(Qt.FillRule.WindingFill)
        body.addRect(QRectF(-30, -22, 60, 40))
        body.addEllipse(QPointF(0, -24), 19, 17)
        body.addRect(QRectF(36, -58, 7, 76))
        body.addEllipse(QPointF(39.5, -58), 5, 6)
        body.addRect(QRectF(-43, -46, 6, 64))
        body.addEllipse(QPointF(-40, -46), 4.5, 5.5)
        p.drawPath(body)
        p.drawRect(QRectF(-0.8, -50, 1.6, 10))
        p.setPen(QPen(cols[1], 1.6))
        p.drawArc(QRectF(-4, -58, 8, 8), 60 * 16, 240 * 16)
        if night > 0.2:
            p.setPen(Qt.PenStyle.NoPen)
            for wx in (-18, -6, 6, 18):
                p.setBrush(qc(T.GOLD, 0.25 + 0.6 * night))
                p.drawRoundedRect(QRectF(wx - 2.5, -12, 5, 9), 2.5, 2.5)
        p.restore()
        p.fillPath(hills[2], cols[2])
        sh = QLinearGradient(0, 0, W * 0.75, 0)
        sh.setColorAt(0, qc("#05070D", 0.62))
        sh.setColorAt(0.6, qc("#05070D", 0.22))
        sh.setColorAt(1, qc("#05070D", 0.0))
        p.fillRect(QRectF(0, 0, W, H), sh)
        # phase chip
        chip_f = T.font(7.8, QFont.Weight.Bold, spacing=118)
        label = PHASE_LABEL.get(self.phase, "")
        cw = QFontMetricsF(chip_f).horizontalAdvance(label) + 28
        chip = QRectF(22, 14, cw, 22)
        p.setPen(QPen(qc("#FFFFFF", 0.20), 1))
        p.setBrush(qc("#FFFFFF", 0.08))
        p.drawRoundedRect(chip, 11, 11)
        p.setFont(chip_f)
        p.setPen(qc(T.IVORY))
        p.drawText(chip.adjusted(19, 0, 0, 0), LEFT_V, label)
        p.end()
        self.chip = chip
        # sprites: clouds and sun/moon glow are rasterised once here, then only moved each frame
        rs = H / 236.0
        day = 1 - night
        top_c = mix(mix("#FFFFFF", hor, 0.25), "#3B4266", night)
        bot_c = mix(hor, "#1A1F35", night * 0.7)
        self.cloud_sprites = []
        for _cx, _cy, s, _sp, path in self.clouds:
            s = s * max(0.7, rs * 1.15)
            br = path.boundingRect()
            sz = QSize(int(br.width() * s) + 4, int(br.height() * s) + 4)
            pm = hipix(self, sz)
            cp = QPainter(pm)
            cp.setRenderHint(AA)
            cp.translate(2 - br.left() * s, 2 - br.top() * s)
            cp.scale(s, s)
            cg = QLinearGradient(0, -40, 0, 30)
            cg.setColorAt(0, qc(top_c, 0.75 * (0.35 + 0.65 * day)))
            cg.setColorAt(1, qc(bot_c, 0.45 * (0.35 + 0.65 * day)))
            cp.fillPath(path, cg)
            cp.end()
            self.cloud_sprites.append((pm, br.left() * s - 2, br.top() * s - 2))
        self.sun_glow = None
        self.sun_core = None
        if 5.6 <= hour <= 18.6:
            k = max(0.0, min(1.0, (hour - 5.9) / 12.4))
            high = math.sin(math.pi * k)
            core = mix("#FF9A55", "#FFF4D8", high)
            gr = (70 + 40 * high) * 2.0 * rs
            pm = hipix(self, QSize(int(2 * gr) + 2, int(2 * gr) + 2))
            gp = QPainter(pm)
            rg = QRadialGradient(gr + 1, gr + 1, gr)
            rg.setColorAt(0, qc(core, 0.55))
            rg.setColorAt(0.3, qc(core, 0.18))
            rg.setColorAt(1, qc(core, 0))
            gp.fillRect(QRectF(0, 0, 2 * gr + 2, 2 * gr + 2), rg)
            gp.end()
            self.sun_glow = (pm, gr + 1, core)
            sr = 20 * max(0.75, rs)
            pm = hipix(self, QSize(int(2 * sr) + 4, int(2 * sr) + 4))
            gp = QPainter(pm)
            gp.setRenderHint(AA)
            c0 = sr + 2
            sg = QRadialGradient(c0 - sr * 0.25, c0 - sr * 0.3, sr * 1.2)
            sg.setColorAt(0, qc("#FFFFFF"))
            sg.setColorAt(0.6, core)
            sg.setColorAt(1, mix(core, "#FF7A3D", 0.4))
            gp.setPen(Qt.PenStyle.NoPen)
            gp.setBrush(sg)
            gp.drawEllipse(QPointF(c0, c0), sr, sr)
            gp.end()
            self.sun_core = (pm, c0)
        self.moon_glow = None
        if night > 0.05:
            mr = 18 * max(0.75, rs)
            R = mr * 4.5
            pm = hipix(self, QSize(int(2 * R) + 2, int(2 * R) + 2))
            gp = QPainter(pm)
            mg = QRadialGradient(R + 1, R + 1, R)
            mg.setColorAt(0, qc("#DCE4FF", 0.30))
            mg.setColorAt(1, qc("#DCE4FF", 0))
            gp.fillRect(QRectF(0, 0, 2 * R + 2, 2 * R + 2), mg)
            gp.end()
            self.moon_glow = (pm, R + 1)
        frame = hipix(self)
        fp = QPainter(frame)
        fp.setRenderHint(AA)
        bg = QLinearGradient(0, 0, 0, H)
        bg.setColorAt(0, qc("#FFFFFF", 0.16))
        bg.setColorAt(1, qc(T.MAROON_L, 0.30))
        fp.setPen(QPen(QBrush(bg), 1))
        fp.setBrush(Qt.BrushStyle.NoBrush)
        fp.drawPath(rounded(QRectF(0, 0, W, H).adjusted(0.5, 0.5, -0.5, -0.5), 16))
        fp.end()
        self.frame_pm = frame
        self._text_pm = None
        self._layers = (back, front, top, mid, hor, night)

    def _draw_text(self, p, W, full, shown, hf, fm, x0, hy, sub_a, caret):
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        hr = QRectF(x0, hy, W - x0 - 20, fm.height() + 2)
        p.setFont(hf)
        p.setPen(qc("#000000", 0.35))
        p.drawText(hr.translated(0, 2), LEFT_V, shown)
        hg = QLinearGradient(x0, hy, x0 + fm.horizontalAdvance(full), hy + fm.height())
        hg.setColorAt(0, qc(T.IVORY))
        hg.setColorAt(1, qc("#D6DEFF"))
        p.setPen(QPen(QBrush(hg), 1))
        p.drawText(hr, LEFT_V, shown)
        if caret:
            cx = x0 + fm.horizontalAdvance(shown) + 3
            p.fillRect(QRectF(cx, hy + 6, 2.2, fm.height() - 10), qc(T.MAROON_L))
        if sub_a > 0:
            p.setFont(T.font(10.4))
            p.setPen(qc(T.IVORY2, sub_a))
            sr_ = QRectF(x0, hy + fm.height() + 2 + 5 * (1 - sub_a), W * 0.6, 36)
            p.drawText(sr_, flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignTop, Qt.TextFlag.TextWordWrap),
                       self.subline)
    def paintEvent(self, _e):
        W, H = self.width(), self.height()
        hour = now_hour()
        key = (W, H, self.devicePixelRatioF(), int(hour * 60), self.phase)
        if key != self._lkey:
            self._build_layers(W, H, hour)
            self._lkey = key
        back, front, top, mid, hor, night = self._layers
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        rect = QRectF(0, 0, W, H)
        clip = rounded(rect.adjusted(0.5, 0.5, -0.5, -0.5), 16)
        p.setClipPath(clip)
        now = time.monotonic()
        t = now - self.t0
        p.drawPixmap(0, 0, back)
        # stars
        if night > 0.02:
            p.setPen(Qt.PenStyle.NoPen)
            for sx, sy, sz, ph, sp in self.stars:
                a = night * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * sp + ph)))
                p.setBrush(qc("#FFFFFF", a * 0.9))
                p.drawEllipse(QPointF(sx * W, sy * H), sz * 0.8, sz * 0.8)
        if self.shoot:
            k = (now - self.shoot[0]) / 1.1
            x0, y0, ln = self.shoot[1] * W, self.shoot[2] * H, self.shoot[3] * W
            hx, hy = x0 + ln * k, y0 + ln * 0.25 * k
            sg = QLinearGradient(hx, hy, hx - 80, hy - 22)
            sg.setColorAt(0, qc("#FFFFFF", 0.95 * (1 - k)))
            sg.setColorAt(1, qc("#FFFFFF", 0))
            p.setPen(QPen(QBrush(sg), 2, cap=Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(hx, hy), QPointF(hx - 80, hy - 22))
        horizon = H * 0.74
        rs = H / 236.0
        # sun
        if 5.6 <= hour <= 18.6:
            k = max(0.0, min(1.0, (hour - 5.9) / 12.4))
            high = math.sin(math.pi * k)
            sx = W * (0.30 + 0.64 * k)
            sy = horizon - high * H * 0.56 + 8 * rs
            core = mix("#FF9A55", "#FFF4D8", high)
            p.setPen(Qt.PenStyle.NoPen)
            if self.sun_glow:
                p.drawPixmap(QPointF(sx - self.sun_glow[1], sy - self.sun_glow[1]), self.sun_glow[0])
            rays = QPainterPath()
            base = t * 7
            for i in range(12):
                a = math.radians(base + 30 * (i + 1))
                ln = (60 + 8 * math.sin(t * 2 + i)) * rs
                ca, sa = math.cos(a), math.sin(a)
                r0, hw = 24 * rs, 4 * rs
                rays.moveTo(sx + sa * r0, sy - ca * r0)
                rays.lineTo(sx + sa * ln + ca * hw, sy - ca * ln + sa * hw)
                rays.lineTo(sx + sa * ln - ca * hw, sy - ca * ln - sa * hw)
                rays.closeSubpath()
            p.fillPath(rays, qc(core, 0.16))
            if self.sun_core:
                p.drawPixmap(QPointF(sx - self.sun_core[1], sy - self.sun_core[1]), self.sun_core[0])
        # moon
        if night > 0.05:
            hm = hour if hour >= 12 else hour + 24
            k = max(0.0, min(1.0, (hm - 18.0) / 12.0))
            mx = W * (0.34 + 0.60 * k)
            my = horizon - math.sin(math.pi * k) * H * 0.50 + 14 * rs
            mr = 18 * max(0.75, rs)
            p.setOpacity(min(1.0, night * 1.3))
            p.setPen(Qt.PenStyle.NoPen)
            if self.moon_glow:
                p.drawPixmap(QPointF(mx - self.moon_glow[1], my - self.moon_glow[1]), self.moon_glow[0])
            full = QPainterPath()
            full.addEllipse(QPointF(mx, my), mr, mr)
            cut = QPainterPath()
            cut.addEllipse(QPointF(mx + mr * 0.45, my - mr * 0.28), mr * 0.9, mr * 0.9)
            cg = QLinearGradient(mx - mr, my - mr, mx + mr * 0.5, my + mr)
            cg.setColorAt(0, qc("#FFF8E8"))
            cg.setColorAt(1, qc("#E3D7B8"))
            p.fillPath(full.subtracted(cut), cg)
            p.setOpacity(1.0)
        # clouds (cached shapes, only moved)
        day = 1 - night
        p.setRenderHint(SMOOTH)
        for (cx, cy, s, sp, _path), (pm, ox, oy) in zip(self.clouds, self.cloud_sprites):
            x = ((cx + t * sp) % 1.4) * (W + 260) - 200
            p.drawPixmap(QPointF(x + ox, cy * H + oy), pm)
        # birds
        if self.birds:
            bt = now - self.birds[0]
            dirn = self.birds[2]
            base_x = (bt / 14) * (W + 200) - 100
            if dirn < 0:
                base_x = W - base_x
            by = self.birds[1] * H
            p.setPen(QPen(qc("#101425", 0.75 * day), 1.5, cap=Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for i, (ox, oy) in enumerate(((0, 0), (-16, 7), (-27, -5), (-40, 10))):
                bx, byy = base_x + ox * dirn, by + oy * rs * 1.4
                flap = math.sin(bt * 9 + i) * 3.5
                path = QPainterPath()
                path.moveTo(bx - 6, byy - flap)
                path.quadTo(bx - 3, byy - 3, bx, byy)
                path.quadTo(bx + 3, byy - 3, bx + 6, byy - flap)
                p.drawPath(path)
        p.drawPixmap(0, 0, front)
        # chip light
        chip = self.chip
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(T.GOLD if night < 0.5 else "#C9D4FF", 0.6 + 0.4 * math.sin(t * 3)))
        p.drawEllipse(QPointF(chip.left() + 11, chip.center().y()), 3, 3)
        # text: live while typing, then one cached image
        x0 = 22
        full = self.full_headline()
        n = int((now - self.type_start) * 30)
        sub_a = max(0.0, min(1.0, (n - len(full)) / 18))
        hf = T.font(20 if W > 560 else 17, QFont.Weight.DemiBold, T.DISPLAY_FAMILY)
        fm = QFontMetricsF(hf)
        hy = chip.bottom() + 6
        self.text_rect = QRectF(x0, hy, max(fm.horizontalAdvance(full), 200) + 30, fm.height() + 2)
        settled = sub_a >= 1.0 and n >= len(full) + 45
        if settled:
            if self._text_pm is None:
                self._text_pm = hipix(self)
                tp = QPainter(self._text_pm)
                self._draw_text(tp, W, full, full, hf, fm, x0, hy, 1.0, False)
                tp.end()
            p.drawPixmap(0, 0, self._text_pm)
        else:
            self._text_pm = None
            caret = n < len(full) + 45 and int((now - self.type_start) * 2.2) % 2 == 0
            self._draw_text(p, W, full, full[:max(0, n)], hf, fm, x0, hy, sub_a, caret)
        if self.hover_text:
            p.setPen(qc(T.IVORY2, 0.85))
            p.setFont(T.font(8.2))
            tip = "✎  Click to change your name" if self.name else "✎  Click to add your name"
            p.drawText(QRectF(chip.right() + 10, chip.top(), 260, chip.height()), LEFT_V, tip)
        p.setClipping(False)
        p.drawPixmap(0, 0, self.frame_pm)
        p.end()

# ---------------------------------------------------------------------------------------------- Ayah / Hadith card
class _TextCache:
    """Small LRU of pre-rendered text blocks (layout + glyph rendering done once per item and size)."""

    def __init__(self, n=8):
        self.n, self.d = n, {}

    def get(self, key, make):
        if key in self.d:
            v = self.d.pop(key)
        else:
            v = make()
            if len(self.d) >= self.n:
                self.d.pop(next(iter(self.d)))
        self.d[key] = v
        return v


class InspirationCard(GlassCard):
    PERIOD = 16.0

    def __init__(self, parent=None):
        super().__init__(parent, radius=16, accent=False, alpha=0.82)
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.bag = C.ShuffleBag(C.inspirations())
        self.cur = self.bag.next()
        self.old = None
        self.k = 1.0
        self.paused = False
        self.hovered = False
        self.elapsed = 0.0
        self.last = time.monotonic()
        self.cache = _TextCache()
        self.fade = QVariantAnimation(self, duration=700, easingCurve=QEasingCurve(QEasingCurve.Type.InOutCubic))
        self.fade.valueChanged.connect(lambda v: (setattr(self, "k", float(v)), self.update()))
        self.b_prev = FancyButton(kind="icon", icon="prev", parent=self, tooltip="Previous", small=True)
        self.b_pause = FancyButton(kind="icon", icon="pause", parent=self, tooltip="Pause", small=True)
        self.b_next = FancyButton(kind="icon", icon="next", parent=self, tooltip="Next", small=True)
        self.b_prev.clicked.connect(lambda: self.show_item(self.bag.prev()))
        self.b_next.clicked.connect(lambda: self.show_item(self.bag.next()))
        self.b_pause.clicked.connect(self.toggle_pause)
        self.chip = QRectF()
        Ticker.get().tick.connect(self._tick)

    def toggle_pause(self):
        self.paused = not self.paused
        self.b_pause.icon = "play" if self.paused else "pause"
        self.b_pause.setToolTip("Play" if self.paused else "Pause")
        self.b_pause.update()

    def show_item(self, item):
        if item == self.cur:
            return
        self.old, self.cur = self.cur, item
        self.elapsed = 0.0
        self.fade.stop()
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.start()

    def enterEvent(self, e):
        self.hovered = True
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.hovered = False
        super().leaveEvent(e)

    def resizeEvent(self, e):
        x = self.width() - 12
        for b in (self.b_next, self.b_pause, self.b_prev):
            b.resize(b.sizeHint())
            x -= b.width()
            b.move(x, 9)
            x -= 4
        super().resizeEvent(e)

    def _tick(self, t):
        dt = t - self.last
        self.last = t
        if not alive(self):
            return
        if not self.paused and not self.hovered:
            self.elapsed += dt
            if self.elapsed >= self.PERIOD:
                self.show_item(self.bag.next())
        if self.fade.state() != QVariantAnimation.State.Running and due(self, t, 30):
            H = self.height()                              # only the progress line and the chip star move
            self.update(QRectF(14, H - 11, self.width() - 28, 8).toRect())
            self.update(QRectF(self.chip.left(), self.chip.top(), 26, self.chip.height()).toRect())

    def _area(self):
        return QRectF(22, 40, self.width() - 44, self.height() - 40 - 14)

    def _block(self, item):
        area = self._area()
        w, h = max(40, int(area.width())), max(30, int(area.height()))
        return self.cache.get((item, w, h, self.devicePixelRatioF()), lambda: self._render_block(item, w, h))

    def _render_block(self, item, w, h):
        kind, ar, en, ref = item
        wf = flags(Qt.AlignmentFlag.AlignHCenter, Qt.TextFlag.TextWordWrap)
        for sc in (1.0, 0.93, 0.86, 0.80, 0.74, 0.68, 0.62, 0.56):
            fa = T.font(18 * sc, QFont.Weight.Normal, T.ARABIC_FAMILY)
            fe = T.font(10.8 * sc, QFont.Weight.Normal, italic=True)
            fr = T.font(8.6, QFont.Weight.DemiBold, spacing=104)
            ha = QFontMetricsF(fa).boundingRect(QRectF(0, 0, w, 4000), wf, ar).height() if ar else 0
            he = QFontMetricsF(fe).boundingRect(QRectF(0, 0, w, 4000), wf, f"“{en}”").height()
            hr = QFontMetricsF(fr).height()
            gap = 6 * sc
            total = ha + (gap if ar else 0) + he + gap + hr
            if total <= h:
                break
        pm = hipix(self, QSize(w, h))
        p = QPainter(pm)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        y = max(0.0, (h - total) / 2)
        tf = flags(Qt.AlignmentFlag.AlignHCenter, Qt.AlignmentFlag.AlignTop, Qt.TextFlag.TextWordWrap)
        if ar:
            p.setFont(fa)
            ag = QLinearGradient(0, y, w, y + ha)
            ag.setColorAt(0, qc("#EADFC9"))
            ag.setColorAt(1, qc("#CDD7FF"))
            p.setPen(QPen(QBrush(ag), 1))
            p.drawText(QRectF(0, y, w, ha + 4), tf, ar)
            y += ha + gap
        p.setFont(fe)
        p.setPen(qc(T.IVORY))
        p.drawText(QRectF(0, y, w, he + 4), tf, f"“{en}”")
        y += he + gap
        p.setFont(fr)
        p.setPen(qc(T.ROYAL_L) if kind == "AYAH" else qc(T.MAROON_L))
        p.drawText(QRectF(0, y, w, hr + 2), tf, f"—  {ref}")
        p.end()
        return pm

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        W, H = self.width(), self.height()
        kind = self.cur[0]
        col = T.ROYAL_L if kind == "AYAH" else T.MAROON_L
        label = "AYAH  ·  QURAN" if kind == "AYAH" else "HADITH  ·  SUNNAH"
        f = T.font(7.8, QFont.Weight.Bold, spacing=118)
        cw = QFontMetricsF(f).horizontalAdvance(label) + 30
        chip = QRectF(16, 12, cw, 22)
        self.chip = chip
        p.setPen(QPen(qc(col, 0.6), 1))
        p.setBrush(qc(col, 0.14))
        p.drawRoundedRect(chip, 11, 11)
        p.save()
        p.translate(chip.left() + 12, chip.center().y())
        p.rotate((time.monotonic() * 30) % 360)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(col))
        p.drawRect(QRectF(-3, -3, 6, 6))
        p.rotate(45)
        p.drawRect(QRectF(-3, -3, 6, 6))
        p.restore()
        p.setFont(f)
        p.setPen(qc(T.IVORY))
        p.drawText(chip.adjusted(22, 0, 0, 0), LEFT_V, label)
        area = self._area()
        if self.old is not None and self.k < 0.999:
            p.setOpacity(1 - self.k)
            p.drawPixmap(QPointF(area.left(), area.top() - 10 * self.k), self._block(self.old))
        p.setOpacity(self.k)
        p.drawPixmap(QPointF(area.left(), area.top() + 10 * (1 - self.k)), self._block(self.cur))
        p.setOpacity(1.0)
        pr = QRectF(16, H - 7, W - 32, 2.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(T.IVORY, 0.06))
        p.drawRoundedRect(pr, 1.2, 1.2)
        g = QLinearGradient(pr.left(), 0, pr.right(), 0)
        g.setColorAt(0, qc(T.ROYAL_L))
        g.setColorAt(1, qc(T.MAROON_L))
        p.setBrush(g)
        p.drawRoundedRect(QRectF(pr.left(), pr.top(), pr.width() * min(1.0, self.elapsed / self.PERIOD), pr.height()), 1.2, 1.2)
        p.end()


# ---------------------------------------------------------------------------------------------- quotes strip
class QuoteStrip(GlassCard):
    PERIOD = 11.0
    HEIGHT = 54
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent, radius=14, accent=True, alpha=0.80)
        self.setFixedHeight(self.HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click for another one")
        self.bag = C.ShuffleBag(C.QUOTES)
        self.cur = self.bag.next()
        self.old = None
        self.k = 1.0
        self.elapsed = 0.0
        self.hovered = False
        self.last = time.monotonic()
        self.cache = _TextCache()
        self._mark = None
        self.fade = QVariantAnimation(self, duration=600, easingCurve=QEasingCurve(QEasingCurve.Type.InOutCubic))
        self.fade.valueChanged.connect(lambda v: (setattr(self, "k", float(v)), self.update()))
        Ticker.get().tick.connect(self._tick)

    def sizeHint(self):
        return QSize(600, self.HEIGHT)

    def minimumSizeHint(self):
        return QSize(200, self.HEIGHT)       # the parent's maximumHeight animation still folds it away

    def next(self):
        self.old, self.cur = self.cur, self.bag.next()
        self.elapsed = 0.0
        self.fade.stop()
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.start()

    def mousePressEvent(self, _e):
        self.next()

    def enterEvent(self, e):
        self.hovered = True
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.hovered = False
        super().leaveEvent(e)

    def _tick(self, t):
        dt = t - self.last
        self.last = t
        if not alive(self):
            return
        if not self.hovered:
            self.elapsed += dt
            if self.elapsed > self.PERIOD:
                self.next()
        if self.fade.state() != QVariantAnimation.State.Running and due(self, t, 30):
            self.update(QRectF(50, self.height() - 6, self.width() - 100, 5).toRect())

    def _chip_w(self, tag):
        label = "SMILE" if tag == "smile" else "MOTIVATION"
        return QFontMetricsF(T.font(7.4, QFont.Weight.Bold, spacing=120)).horizontalAdvance(label) + 20

    def _area(self):
        return QRectF(58, 4, self.width() - 58 - self._chip_w("motivation") - 34, self.height() - 10)

    def _block(self, item):
        area = self._area()
        w, h = max(40, int(area.width())), max(20, int(area.height()))
        return self.cache.get((item, w, h, self.devicePixelRatioF()), lambda: self._render_block(item, w, h))

    def _render_block(self, item, w, h):
        text, tag = item
        for sz in (11.6, 11.0, 10.4, 9.8, 9.2, 8.6):
            f = T.font(sz, QFont.Weight.Medium, italic=(tag == "motivation"))
            if QFontMetricsF(f).boundingRect(QRectF(0, 0, w, 400), WRAP_CENTER, text).height() <= h:
                break
        pm = hipix(self, QSize(w, h))
        p = QPainter(pm)
        p.setRenderHint(TEXT_AA)
        p.setFont(f)
        p.setPen(qc(T.IVORY))
        p.drawText(QRectF(0, 0, w, h), WRAP_CENTER, text)
        p.end()
        return pm

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        W, H = self.width(), self.height()
        if self._mark is None or self._mark[0] != H:
            qp = QPainterPath()
            qp.addText(0, 0, T.font(30, QFont.Weight.Bold, "Times New Roman"), "“")
            br = qp.boundingRect()
            qp.translate(18 - br.left(), H / 2 - br.center().y() - 1)
            self._mark = (H, qp)
        g = QLinearGradient(14, 8, 44, H - 8)
        g.setColorAt(0, qc(T.ROYAL_L))
        g.setColorAt(1, qc(T.MAROON_L))
        p.fillPath(self._mark[1], g)
        tag = self.cur[1]
        label = "SMILE" if tag == "smile" else "MOTIVATION"
        col = T.MAROON_L if tag == "smile" else T.ROYAL_L
        cw = self._chip_w(tag)
        chip = QRectF(W - cw - 16, H / 2 - 10, cw, 20)
        p.setPen(QPen(qc(col, 0.55), 1))
        p.setBrush(qc(col, 0.12))
        p.drawRoundedRect(chip, 10, 10)
        p.setFont(T.font(7.4, QFont.Weight.Bold, spacing=120))
        p.setPen(qc(T.IVORY2))
        p.drawText(chip, CENTER, label)
        area = self._area()
        if self.old is not None and self.k < 0.999:
            p.setOpacity(1 - self.k)
            p.drawPixmap(QPointF(area.left(), area.top() - 8 * self.k), self._block(self.old))
        p.setOpacity(self.k)
        p.drawPixmap(QPointF(area.left(), area.top() + 8 * (1 - self.k)), self._block(self.cur))
        p.setOpacity(1.0)
        pr = QRectF(58, H - 4, W - 116, 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(T.IVORY, 0.05))
        p.drawRect(pr)
        p.setBrush(qc(col, 0.7))
        p.drawRect(QRectF(pr.left(), pr.top(), pr.width() * min(1.0, self.elapsed / self.PERIOD), pr.height()))
        p.end()

# ---------------------------------------------------------------------------------------------- file icon (state)
class DocIcon(QWidget):
    IDLE, BUSY, OK, ERR = range(4)

    def __init__(self, label="XLS", parent=None):
        super().__init__(parent)
        self.setFixedSize(60, 60)
        self.label = label
        self.state = DocIcon.IDLE
        self.since = time.monotonic()
        Ticker.get().tick.connect(self._tick)

    def set_state(self, s):
        if s != self.state:
            self.state = s
            self.since = time.monotonic()
            self.update()

    def _tick(self, t):
        if not alive(self):
            return
        if self.state == DocIcon.BUSY or t - self.since < 1.2:
            if due(self, t, 60):
                self.update()


    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        now = time.monotonic()
        k = now - self.since
        bob = 0
        doc = QRectF(14, 9 + bob, 32, 40)
        path = QPainterPath()
        path.moveTo(doc.left() + 4, doc.top())
        path.lineTo(doc.right() - 10, doc.top())
        path.lineTo(doc.right(), doc.top() + 10)
        path.lineTo(doc.right(), doc.bottom() - 4)
        path.quadTo(doc.right(), doc.bottom(), doc.right() - 4, doc.bottom())
        path.lineTo(doc.left() + 4, doc.bottom())
        path.quadTo(doc.left(), doc.bottom(), doc.left(), doc.bottom() - 4)
        path.lineTo(doc.left(), doc.top() + 4)
        path.quadTo(doc.left(), doc.top(), doc.left() + 4, doc.top())
        g = QLinearGradient(doc.topLeft(), doc.bottomRight())
        g.setColorAt(0, qc("#2A3245"))
        g.setColorAt(1, qc("#1A2030"))
        p.fillPath(path, g)
        p.setPen(QPen(qc(T.IVORY, 0.25), 1))
        p.drawPath(path)
        fold = QPainterPath()
        fold.moveTo(doc.right() - 10, doc.top())
        fold.lineTo(doc.right() - 10, doc.top() + 10)
        fold.lineTo(doc.right(), doc.top() + 10)
        p.drawPath(fold)
        for i in range(3):
            p.fillRect(QRectF(doc.left() + 6, doc.top() + 14 + i * 6, 20 - i * 4, 2), qc(T.IVORY, 0.25))
        band = QRectF(doc.left() - 5, doc.bottom() - 15, 26, 12)
        bc = {DocIcon.OK: T.PASS_C, DocIcon.ERR: T.FAIL_C}.get(self.state, T.ROYAL)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(bc))
        p.drawRoundedRect(band, 3, 3)
        p.setPen(qc("#FFFFFF"))
        p.setFont(T.font(6.6, QFont.Weight.Black))
        p.drawText(band, CENTER, self.label)
        if self.state == DocIcon.BUSY:
            r = QRectF(3, 3, 54, 54)
            g = QConicalGradient(r.center(), -k * 300)
            g.setColorAt(0, qc(T.ROYAL_L))
            g.setColorAt(0.6, qc(T.MAROON_L, 0))
            g.setColorAt(1, qc(T.ROYAL_L))
            pen = QPen(QBrush(g), 3)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(r, int(-k * 300 * 16), 250 * 16)
        elif self.state in (DocIcon.OK, DocIcon.ERR):
            s = ease_out_back(min(1.0, k / 0.45), 2.2)
            c = QPointF(46, 44)
            rad = 9 * s
            col = T.PASS_C if self.state == DocIcon.OK else T.FAIL_C
            if k < 0.9:
                p.setPen(QPen(qc(col, 0.6 * (1 - k / 0.9)), 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(c, 9 + 18 * k, 9 + 18 * k)
            p.setPen(QPen(qc(T.CARD), 2))
            p.setBrush(qc(col))
            p.drawEllipse(c, rad, rad)
            p.setPen(QPen(qc("#FFFFFF"), 2, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin))
            if self.state == DocIcon.OK and s > 0.3:
                path = QPainterPath()
                path.moveTo(c.x() - 4 * s, c.y())
                path.lineTo(c.x() - 1 * s, c.y() + 3 * s)
                path.lineTo(c.x() + 4.5 * s, c.y() - 3.5 * s)
                p.drawPath(path)
            elif s > 0.3:
                p.drawLine(QPointF(c.x(), c.y() - 4 * s), QPointF(c.x(), c.y() + 1 * s))
                p.drawPoint(QPointF(c.x(), c.y() + 4 * s))
        p.end()


# ---------------------------------------------------------------------------------------------- confetti
class Confetti(QWidget):
    """Short celebration burst over the whole window (mouse passes through)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.parts = []
        self.last = time.monotonic()
        self.hide()
        Ticker.get().tick.connect(self._tick)

    def burst(self, origin: QPointF, n=110):
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        cols = [T.ROYAL_L, T.ROYAL, T.MAROON_L, T.MAROON, T.IVORY, "#9AA3B5", T.GOLD]
        for _ in range(n):
            a = random.uniform(-math.pi * 0.95, -math.pi * 0.05)
            sp = random.uniform(260, 720)
            self.parts.append([origin.x(), origin.y(), math.cos(a) * sp, math.sin(a) * sp, random.uniform(0, 360),
                               random.uniform(-540, 540), random.choice(cols), random.uniform(5, 10), random.uniform(3, 5),
                               random.uniform(1.8, 2.8), 0.0])
        self.last = time.monotonic()

    def _tick(self, t):
        if not self.parts:
            return
        dt = min(0.05, t - self.last)
        self.last = t
        for q in self.parts:
            q[2] *= (1 - 0.9 * dt)
            q[3] = q[3] * (1 - 0.9 * dt) + 620 * dt
            q[0] += q[2] * dt
            q[1] += q[3] * dt
            q[4] += q[5] * dt
            q[10] += dt
        self.parts = [q for q in self.parts if q[10] < q[9] and q[1] < self.height() + 20]
        if not self.parts:
            self.hide()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, _vx, _vy, rot, _vr, col, w, h, life, age in self.parts:
            p.save()
            p.translate(x, y)
            p.rotate(rot)
            p.scale(1.0, abs(math.cos(math.radians(rot * 2))) * 0.8 + 0.2)
            p.setOpacity(max(0.0, 1 - max(0.0, age - life * 0.6) / (life * 0.4)))
            p.setBrush(qc(col))
            p.drawRoundedRect(QRectF(-w / 2, -h / 2, w, h), 1.5, 1.5)
            p.restore()
        p.end()
