"""Game-style splash: the app name floats on the desktop with no window behind it."""
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QBrush, QFont, QFontMetricsF, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from . import theme as T
from .fx import AA, TEXT_AA, CENTER, Ticker, ease_out_back, ease_out_cubic, paint_emblem
from .theme import qc

TITLE = "MW LIVE"
SUB = "REPORT  CHECK"
DURATION = 3.9


class Splash(QWidget):
    finished = pyqtSignal()

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.resize(1000, 500)
        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2, scr.center().y() - self.height() // 2 - 30)
        self.t0 = time.monotonic()
        self.sparks = []
        self.letters = None
        self.done = False
        Ticker.get().tick.connect(self._tick)
        self.fade = QVariantAnimation(self, duration=520)
        self.fade.setStartValue(1.0)
        self.fade.setEndValue(0.0)
        self.fade.valueChanged.connect(lambda v: self.setWindowOpacity(float(v)))
        self.fade.finished.connect(self._closed)

    def _closed(self):
        self.close()
        self.finished.emit()

    def _build(self):
        f = T.font(86, QFont.Weight.Black if "Bahnschrift" in T.TITLE_FAMILY or "Black" in T.TITLE_FAMILY else QFont.Weight.Bold,
                   T.TITLE_FAMILY, spacing=104)
        fm = QFontMetricsF(f)
        total = fm.horizontalAdvance(TITLE)
        x = (self.width() - total) / 2
        base = 250
        out = []
        for i, ch in enumerate(TITLE):
            w = fm.horizontalAdvance(ch)
            if ch.strip():
                path = QPainterPath()
                path.addText(x, base, f, ch)
                out.append((path, QPointF(x + w / 2, base - fm.ascent() / 2), i))
            x += w
        self.letters = out
        self.title_rect = QRectF((self.width() - total) / 2, base - fm.ascent(), total, fm.ascent() + fm.descent())

    def _tick(self, t):
        if self.done:
            return
        el = t - self.t0
        if el < DURATION - 0.3 and random.random() < 0.6 and self.letters:
            r = self.title_rect
            self.sparks.append([random.uniform(r.left() - 40, r.right() + 40), random.uniform(r.top() - 10, r.bottom() + 70),
                                random.uniform(-12, 12), random.uniform(-55, -20), t, random.uniform(1.0, 2.2),
                                random.choice((T.IVORY, T.ROYAL_L, T.MAROON_L, "#C9D4FF")), random.uniform(1.2, 2.8)])
        self.sparks = [s for s in self.sparks if t - s[4] < s[5]]
        if el > DURATION and not self.done:
            self.done = True
            self.fade.start()
        self.update()

    def paintEvent(self, _e):
        if self.letters is None:
            self._build()
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        now = time.monotonic()
        el = now - self.t0
        W = self.width()
        # sparks
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, vx, vy, s, life, col, sz in self.sparks:
            k = (now - s) / life
            a = math.sin(math.pi * k)
            g = QRadialGradient(x + vx * k * life, y + vy * k * life, sz * 3)
            g.setColorAt(0, qc(col, a))
            g.setColorAt(1, qc(col, 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(x + vx * k * life, y + vy * k * life), sz * 3, sz * 3)
        # emblem
        ek = ease_out_back(min(1.0, el / 0.8), 1.8)
        if ek > 0:
            p.save()
            c = QPointF(W / 2, 92)
            p.translate(c)
            p.rotate((1 - ek) * -180)
            p.scale(ek, ek)
            p.translate(-c)
            for i in range(5, 0, -1):
                rg = QRadialGradient(c, 40 + i * 9)
                rg.setColorAt(0, qc(T.ROYAL_L, 0.10))
                rg.setColorAt(1, qc(T.ROYAL_L, 0))
                p.setBrush(rg)
                p.drawEllipse(c, 40 + i * 9, 40 + i * 9)
            paint_emblem(p, QRectF(c.x() - 40, c.y() - 40, 80, 80), el)
            p.restore()
        # title letters
        for path, center, i in self.letters:
            k = (el - 0.25 - i * 0.09) / 0.6
            if k <= 0:
                continue
            s = 1 + 1.3 * (1 - ease_out_back(min(1.0, k), 1.5))
            a = min(1.0, k * 1.8)
            dy = -40 * (1 - ease_out_cubic(min(1.0, k)))
            p.save()
            p.setOpacity(a)
            p.translate(center.x(), center.y() + dy)
            p.scale(s, s)
            p.translate(-center.x(), -center.y())
            br = path.boundingRect()
            for w, col, al in ((22, T.ROYAL, 0.06), (15, T.ROYAL_L, 0.10), (11, "#000000", 0.85)):
                pen = QPen(qc(col, al), w)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
            pen = QPen(qc(T.MAROON), 6)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPath(path)
            pen = QPen(qc(T.MAROON_L), 2)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPath(path.translated(0, -1))
            g = QLinearGradient(0, br.top(), 0, br.bottom())
            g.setColorAt(0, qc("#FFFFFF"))
            g.setColorAt(0.45, qc(T.IVORY))
            g.setColorAt(0.55, qc("#B9C8FF"))
            g.setColorAt(1, qc(T.ROYAL_L))
            p.fillPath(path, g)
            hl = QLinearGradient(0, br.top(), 0, br.center().y())
            hl.setColorAt(0, qc("#FFFFFF", 0.55))
            hl.setColorAt(1, qc("#FFFFFF", 0))
            p.save()
            p.setClipRect(QRectF(br.left() - 5, br.top() - 5, br.width() + 10, br.height() * 0.45))
            p.fillPath(path, hl)
            p.restore()
            p.restore()
        # shine sweep
        sk = (el - 1.35) / 0.9
        if 0 < sk < 1:
            r = self.title_rect
            x = r.left() - 120 + (r.width() + 240) * ease_out_cubic(sk)
            g = QLinearGradient(x - 50, r.top(), x + 50, r.bottom())
            g.setColorAt(0, qc("#FFFFFF", 0))
            g.setColorAt(0.5, qc("#FFFFFF", 0.95))
            g.setColorAt(1, qc("#FFFFFF", 0))
            allp = QPainterPath()
            for path, _c, _i in self.letters:
                allp.addPath(path)
            p.fillPath(allp, g)
        # subtitle
        sk = (el - 1.0) / 0.8
        if sk > 0:
            e = ease_out_cubic(min(1.0, sk))
            f = T.font(22, QFont.Weight.DemiBold, T.DISPLAY_FAMILY, spacing=100 + 60 * e)
            p.setOpacity(min(1.0, sk * 1.5))
            p.setFont(f)
            r = QRectF(0, self.title_rect.bottom() + 6, W, 40)
            p.setPen(qc("#000000", 0.8))
            p.drawText(r.translated(0, 2), CENTER, SUB)
            g = QLinearGradient(W / 2 - 200, 0, W / 2 + 200, 0)
            g.setColorAt(0, qc(T.IVORY2))
            g.setColorAt(0.5, qc(T.IVORY))
            g.setColorAt(1, qc(T.IVORY2))
            p.setPen(QPen(QBrush(g), 1))
            p.drawText(r, CENTER, SUB)
            lw = 160 * e
            for side in (-1, 1):
                lg = QLinearGradient(W / 2 + side * 190, 0, W / 2 + side * (190 + lw), 0)
                lg.setColorAt(0, qc(T.MAROON_L))
                lg.setColorAt(1, qc(T.ROYAL_L, 0))
                p.setPen(QPen(QBrush(lg), 2))
                p.drawLine(QPointF(W / 2 + side * 190, r.center().y()), QPointF(W / 2 + side * (190 + lw), r.center().y()))
            p.setOpacity(1.0)
        # loading bar
        lk = max(0.0, min(1.0, (el - 0.4) / (DURATION - 0.7)))
        bw = 300
        bar = QRectF(W / 2 - bw / 2, 400, bw, 4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc("#000000", 0.55))
        p.drawRoundedRect(bar.adjusted(-2, -2, 2, 2), 4, 4)
        g = QLinearGradient(bar.left(), 0, bar.right(), 0)
        g.setColorAt(0, qc(T.ROYAL))
        g.setColorAt(0.6, qc(T.ROYAL_L))
        g.setColorAt(1, qc(T.MAROON_L))
        p.setBrush(g)
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * ease_out_cubic(lk), bar.height()), 2, 2)
        tips = ["Bismillah", "Polishing the pixels", "Waking up CupCake", "Almost there"]
        tip = tips[min(len(tips) - 1, int(lk * len(tips)))]
        p.setFont(T.font(9.5, QFont.Weight.DemiBold, spacing=110))
        p.setPen(qc("#000000", 0.85))
        p.drawText(QRectF(0, 413, W, 22), CENTER, tip + " …")
        p.setPen(qc(T.IVORY))
        p.drawText(QRectF(0, 412, W, 22), CENTER, tip + " …")
        p.end()
