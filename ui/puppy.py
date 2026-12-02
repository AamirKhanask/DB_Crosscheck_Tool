"""CupCake - a soft-shaded (pseudo-3D) puppy that hops in with reminders: water, meals, stretching, eye breaks."""
import math
import random
import time
from datetime import datetime, timedelta

from PyQt6.QtCore import QEasingCurve, QObject, QPoint, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient, QRegion
from PyQt6.QtWidgets import QWidget

from . import content as C
from . import theme as T
from .fx import AA, TEXT_AA, FancyButton, Ticker, due, ease_out_back, flags, rounded
from .theme import mix, qc

TITLES = {"hello": "Hello there!", "water": "Water time", "stretch": "Stretch break", "eyes": "Rest your eyes",
          "breakfast": "Breakfast time", "lunch": "Lunch time", "tea": "Chai break", "dinner": "Dinner time",
          "sleep": "Time to rest"}


# ---------------------------------------------------------------------------------------------- the puppy itself
class PuppyArt:
    """CupCake built from pre-rendered parts (shadow, tail, body, paws, ears, head, collar, tag). Each frame only moves
    and rotates the parts and draws the tiny live details (eyes, brows, mouth) - about 10x cheaper than painting the whole
    dog with gradients every frame. Coordinates are the 200 x 190 puppy box, light from the upper left."""
    FUR_HI, FUR, FUR_LO, FUR_DARK = "#FFE7BF", "#F0C68A", "#C98F52", "#8A5530"
    CREAM_HI, CREAM = "#FFFBF2", "#F7E4C8"

    def __init__(self):
        self.dpr = None
        self.parts = {}

    def _sprite(self, x, y, w, h, draw):
        from PyQt6.QtGui import QPixmap
        pm = QPixmap(int(w * self.dpr), int(h * self.dpr))
        pm.setDevicePixelRatio(self.dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        p.translate(-x, -y)
        draw(p)
        p.end()
        return pm, QPointF(x, y)

    def build(self, dpr):
        if self.dpr == dpr and self.parts:
            return
        self.dpr = dpr
        S = self._sprite
        P = self.parts

        def shadow(p):
            sg = QRadialGradient(108, 176, 70)
            sg.setColorAt(0, qc("#000000", 0.45))
            sg.setColorAt(1, qc("#000000", 0.0))
            p.translate(108, 176)
            p.scale(1, 0.18)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(sg)
            p.drawEllipse(QPointF(0, 0), 78, 78)
        P["shadow"] = S(26, 158, 166, 34, shadow)

        def tail(p):
            path = QPainterPath()
            path.moveTo(0, 0)
            path.cubicTo(10, -18, 18, -34, 12, -52)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(qc(self.FUR_LO), 13, cap=Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
            p.setPen(QPen(qc(self.FUR), 8, cap=Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
            p.setPen(QPen(qc(self.CREAM_HI), 6, cap=Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(12, -50), QPointF(12.5, -53))
        P["tail"] = S(-10, -64, 40, 76, tail)

        def body(p):
            bg = QRadialGradient(112 - 18, 140 - 22, 70)
            bg.setColorAt(0, qc(self.FUR_HI))
            bg.setColorAt(0.5, qc(self.FUR))
            bg.setColorAt(1, qc(self.FUR_LO))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawEllipse(QPointF(112, 140), 46, 34)
            chest = QRadialGradient(112 - 26, 140 - 4, 30)
            chest.setColorAt(0, qc(self.CREAM_HI))
            chest.setColorAt(1, qc(self.CREAM, 0.0))
            p.setBrush(chest)
            p.drawEllipse(QPointF(88, 140), 24, 28)
        P["body"] = S(62, 102, 100, 76, body)

        def paws(p):
            for cx, cy, w in ((140, 166, 17), (86, 168, 15), (112, 169, 15)):
                pg = QRadialGradient(cx - 4, cy - 5, w * 1.4)
                pg.setColorAt(0, qc(self.CREAM_HI))
                pg.setColorAt(1, qc("#E2C49D"))
                p.setBrush(pg)
                p.setPen(QPen(qc(self.FUR_LO, 0.55), 1))
                p.drawEllipse(QPointF(cx, cy), w, 8)
                p.setPen(QPen(qc(self.FUR_LO, 0.7), 1.2))
                p.drawLine(QPointF(cx - 4, cy + 2), QPointF(cx - 4, cy + 6))
                p.drawLine(QPointF(cx + 4, cy + 2), QPointF(cx + 4, cy + 6))
        P["paws"] = S(66, 156, 96, 24, paws)

        for side in (-1, 1):
            def ear(p, side=side):
                e = QPainterPath()
                e.moveTo(0, -6)
                e.cubicTo(side * 22, 0, side * 26, 40, side * 12, 58)
                e.cubicTo(side * 4, 66, side * -12, 56, side * -10, 34)
                e.cubicTo(side * -8, 18, side * -8, 2, 0, -6)
                eg = QLinearGradient(0, -6, side * 14, 60)
                eg.setColorAt(0, qc("#A86C3D"))
                eg.setColorAt(1, qc(self.FUR_DARK))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(eg)
                p.drawPath(e)
                p.setBrush(qc("#FFFFFF", 0.10))
                p.drawEllipse(QPointF(side * 6, 18), 4, 12)
            P[f"ear{side}"] = S(-30, -10, 60, 80, ear)

        def head(p):
            hg = QRadialGradient(62, 56, 62)
            hg.setColorAt(0, qc(self.FUR_HI))
            hg.setColorAt(0.55, qc(self.FUR))
            hg.setColorAt(1, qc(self.FUR_LO))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(hg)
            p.drawEllipse(QPointF(80, 78), 44, 41)
            patch = QRadialGradient(100, 70, 22)
            patch.setColorAt(0, qc("#B57A45", 0.95))
            patch.setColorAt(1, qc("#B57A45", 0.0))
            p.setBrush(patch)
            p.drawEllipse(QPointF(100, 72), 20, 18)
            mg = QRadialGradient(74, 94, 30)
            mg.setColorAt(0, qc(self.CREAM_HI))
            mg.setColorAt(1, qc(self.CREAM))
            p.setBrush(mg)
            p.drawEllipse(QPointF(80, 100), 25, 18)
            p.setBrush(qc("#FF8FA0", 0.35))
            p.drawEllipse(QPointF(52, 98), 7, 4.5)
            p.drawEllipse(QPointF(108, 98), 7, 4.5)
            nose = QPainterPath()
            nose.moveTo(72, 89)
            nose.quadTo(80, 85, 88, 89)
            nose.quadTo(88, 95, 80, 98)
            nose.quadTo(72, 95, 72, 89)
            ng = QLinearGradient(72, 86, 88, 98)
            ng.setColorAt(0, qc("#3A2A26"))
            ng.setColorAt(1, qc("#120C0B"))
            p.fillPath(nose, ng)
            p.setBrush(qc("#FFFFFF", 0.7))
            p.drawEllipse(QPointF(77, 88.5), 2.6, 1.4)
        P["head"] = S(34, 35, 92, 86, head)

        def collar(p):
            cp = QPainterPath()
            cp.moveTo(48, 112)
            cp.quadTo(80, 128, 112, 112)
            p.setPen(QPen(qc(T.MAROON), 7, cap=Qt.PenCapStyle.RoundCap))
            p.drawPath(cp)
            p.setPen(QPen(qc(T.MAROON_L, 0.8), 2, cap=Qt.PenCapStyle.RoundCap))
            p.drawPath(cp.translated(0, -2))
        P["collar"] = S(42, 104, 76, 24, collar)

        def tag(p):
            p.setPen(QPen(qc("#C9C2B5"), 1.2))
            p.drawLine(QPointF(0, 0), QPointF(0, 5))
            tgc = QRadialGradient(-2, 8, 9)
            tgc.setColorAt(0, qc(T.ROYAL_L))
            tgc.setColorAt(1, qc(T.ROYAL_D))
            p.setPen(QPen(qc("#FFFFFF", 0.5), 1))
            p.setBrush(tgc)
            p.drawEllipse(QPointF(0, 11), 6.5, 6.5)
            p.setPen(qc(T.IVORY))
            p.setFont(T.font(6.5, QFont.Weight.Black))
            p.drawText(QRectF(-6, 5, 12, 12), flags(Qt.AlignmentFlag.AlignCenter), "C")
        P["tag"] = S(-9, -2, 18, 22, tag)

    def _put(self, p, name):
        pm, o = self.parts[name]
        p.drawPixmap(o, pm)

    def draw(self, p: QPainter, t: float, blink: float, talk: float, wag_speed: float = 1.0):
        self.build(p.device().devicePixelRatioF() if hasattr(p.device(), "devicePixelRatioF") else 1.0)
        p.save()
        p.setRenderHint(AA)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._put(p, "shadow")
        wag = math.sin(t * 13 * wag_speed) * 28
        p.save()
        p.translate(150, 132)
        p.rotate(-35 + wag)
        self._put(p, "tail")
        p.restore()
        breathe = 1 + 0.018 * math.sin(t * 2.6)
        p.save()
        p.translate(112, 140)
        p.scale(1, breathe)
        p.translate(-112, -140)
        self._put(p, "body")
        p.restore()
        self._put(p, "paws")
        tilt = math.sin(t * 1.3) * 6
        p.save()
        p.translate(80, 116)
        p.rotate(tilt)
        p.translate(-80, -116)
        flop = math.sin(t * 2.1) * 4 + math.sin(t * 13 * wag_speed) * 1.2
        for side in (-1, 1):
            p.save()
            p.translate(80 + side * 36, 50)
            p.rotate(side * (-22 + flop))
            self._put(p, f"ear{side}")
            p.restore()
        self._put(p, "head")
        p.setPen(Qt.PenStyle.NoPen)
        for ex in (63, 97):                               # eyes (blink)
            p.save()
            p.translate(ex, 78)
            p.scale(1, max(0.08, 1 - blink))
            p.setBrush(qc("#1B1210"))
            p.drawEllipse(QPointF(0, 0), 7.5, 8.5)
            if blink < 0.5:
                p.setBrush(qc("#FFFFFF", 0.95))
                p.drawEllipse(QPointF(-2.4, -3.2), 2.8, 2.8)
                p.setBrush(qc("#FFFFFF", 0.6))
                p.drawEllipse(QPointF(2.6, 2.8), 1.3, 1.3)
            p.restore()
        p.setPen(QPen(qc(self.FUR_DARK, 0.55), 2, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(57, 64 - talk * 2), QPointF(67, 62 - talk * 2))
        p.drawLine(QPointF(93, 62 - talk * 2), QPointF(103, 64 - talk * 2))
        open_ = 2 + 5 * talk
        if open_ > 2.5:
            mouth = QPainterPath()
            mouth.moveTo(72, 103)
            mouth.quadTo(80, 103 + open_ * 2.2, 88, 103)
            mouth.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc("#5A1F27"))
            p.drawPath(mouth)
            p.setBrush(qc("#F0738A"))
            p.drawEllipse(QPointF(80, 104 + open_ * 1.2), 5, open_ * 1.0)
        p.setPen(QPen(qc("#3A2622"), 1.6, cap=Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        m = QPainterPath()
        m.moveTo(70, 101)
        m.quadTo(75, 106, 80, 101)
        m.quadTo(85, 106, 90, 101)
        p.drawPath(m)
        p.drawLine(QPointF(80, 98), QPointF(80, 101))
        p.restore()
        p.save()
        p.translate(80, 116)
        p.rotate(tilt * 0.4)
        p.translate(-80, -116)
        self._put(p, "collar")
        p.translate(80, 122)
        p.rotate(math.sin(t * 13 * wag_speed + 1) * 6)
        self._put(p, "tag")
        p.restore()
        p.restore()


ART = PuppyArt()

class PuppyPopup(QWidget):
    """Lives inside the main window, bottom right. Hops in, talks, and hops out when you answer."""
    answered = pyqtSignal(str, str)           # kind, "done" | "later"

    W, H = 470, 220

    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(self.W, self.H)
        self.kind, self.title, self.msg = "", "", ""
        self.t0 = time.monotonic()
        self.shown_at = 0.0
        self.next_blink = self.t0 + 2.5
        self.blink_at = 0.0
        self.hearts = []
        self._bubble = None
        self.b_done = FancyButton("Done", kind="primary", icon="check", parent=self)
        self.b_later = FancyButton("Later", kind="ghost", parent=self, tooltip="Remind me again in 10 minutes")
        self.b_done.clicked.connect(lambda: self._answer("done"))
        self.b_later.clicked.connect(lambda: self._answer("later"))
        self.anim = QPropertyAnimation(self, b"pos", self)
        self.hide()
        self.auto = QTimer(self, singleShot=True)
        self.auto.timeout.connect(lambda: self._answer("timeout"))
        Ticker.get().tick.connect(self._tick)

    # ---- geometry
    def bubble_rect(self):
        return QRectF(8, 10, self.W - 200, 150)

    def puppy_rect(self):
        return QRectF(self.W - 200, self.H - 196, 200, 190)

    def _home(self):
        par = self.parentWidget()
        return QPoint(par.width() - self.W - 18, par.height() - self.H - 34)

    def reposition(self):
        if self.isVisible() and self.anim.state() != QPropertyAnimation.State.Running:
            self.move(self._home())

    def _layout_buttons(self):
        br = self.bubble_rect()
        for b in (self.b_done, self.b_later):
            b.resize(b.sizeHint())
        y = int(br.bottom() - self.b_done.height() - 4)
        self.b_later.move(int(br.right() - self.b_later.width() - 10), y + self.b_done.glow_margin)
        self.b_done.move(int(self.b_later.x() - self.b_done.width() - 4), y)
        reg = QRegion(self.bubble_rect().adjusted(-4, -4, 4, 4).toRect()) | QRegion(self.puppy_rect().toRect())
        self.setMask(reg)

    # ---- show / hide
    def pop(self, kind, title, msg):
        self.kind, self.title, self.msg = kind, title, msg
        self._bubble = None
        self.b_done.setText("Thanks!" if kind == "hello" else "Done")
        self.b_done.hide()
        self.b_later.hide()
        self._layout_buttons()
        home = self._home()
        self.move(home.x(), self.parentWidget().height() + 10)
        self.show()
        self.raise_()
        self.shown_at = time.monotonic()
        self.anim.stop()
        self.anim.setDuration(900)
        self.anim.setEasingCurve(QEasingCurve(QEasingCurve.Type.OutBack))
        self.anim.setStartValue(self.pos())
        self.anim.setEndValue(home)
        self.anim.start()
        self.auto.start(75_000)

    def _answer(self, how):
        self.auto.stop()
        if how == "done":
            for _ in range(9):
                self.hearts.append([self.W - 110 + random.uniform(-30, 30), 60 + random.uniform(-10, 10),
                                    random.uniform(-25, 25), random.uniform(-90, -50), time.monotonic()])
        self.answered.emit(self.kind, how)
        QTimer.singleShot(650 if how == "done" else 0, self._leave)

    def _leave(self):
        self.anim.stop()
        self.anim.setDuration(520)
        self.anim.setEasingCurve(QEasingCurve(QEasingCurve.Type.InBack))
        self.anim.setStartValue(self.pos())
        self.anim.setEndValue(QPoint(self.x(), self.parentWidget().height() + 10))
        try:
            self.anim.finished.disconnect()
        except TypeError:
            pass
        self.anim.finished.connect(self._hidden)
        self.anim.start()

    def _hidden(self):
        try:
            self.anim.finished.disconnect()
        except TypeError:
            pass
        self.hide()
        self.hearts.clear()

    # ---- animation
    def _settled(self, since):
        return since > max(0.9, 0.65 + len(self.msg) / 55)

    def _hipix(self):
        from .fx import hipix
        return hipix(self)

    def _tick(self, t):
        if not self.isVisible() or not due(self, t, 30):
            return
        if t > self.next_blink:
            self.blink_at = t
            self.next_blink = t + random.uniform(2.2, 4.8)
        self.hearts = [h for h in self.hearts if t - h[4] < 1.4]
        since = t - self.shown_at
        if self.hearts or self.anim.state() == QPropertyAnimation.State.Running or not self._settled(since - 0.1):
            self.update()
        else:                                             # only CupCake moves: repaint just that corner
            self.update(self.puppy_rect().adjusted(0, -20, 0, 0).toRect())

    def _draw_bubble(self, p, pop, n):
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        br = self.bubble_rect()
        p.save()
        anchor = QPointF(br.right(), br.bottom() - 30)
        p.translate(anchor)
        p.scale(pop, pop)
        p.translate(-anchor)
        path = rounded(br, 18)
        tail = QPainterPath()
        tail.moveTo(br.right() - 4, br.bottom() - 52)
        tail.quadTo(br.right() + 26, br.bottom() - 40, br.right() + 34, br.bottom() - 22)
        tail.quadTo(br.right() + 8, br.bottom() - 26, br.right() - 4, br.bottom() - 28)
        path = path.united(tail)
        for i in range(6, 0, -1):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc("#000000", 0.05))
            p.drawRoundedRect(br.adjusted(-i, -i + 4, i, i + 4), 18 + i, 18 + i)
        g = QLinearGradient(br.topLeft(), br.bottomRight())
        g.setColorAt(0, qc("#1F2533", 0.98))
        g.setColorAt(1, qc("#151A25", 0.98))
        p.fillPath(path, g)
        bg = QLinearGradient(br.left(), 0, br.right(), 0)
        bg.setColorAt(0, qc(T.ROYAL_L, 0.8))
        bg.setColorAt(1, qc(T.MAROON_L, 0.8))
        p.setPen(QPen(QBrush(bg), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setPen(qc(T.IVORY))
        p.setFont(T.font(12, QFont.Weight.Bold, T.DISPLAY_FAMILY))
        p.drawText(QRectF(br.left() + 18, br.top() + 12, br.width() - 36, 24),
                   flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter), self.title)
        p.setPen(qc(T.GREY))
        p.setFont(T.font(8, QFont.Weight.Bold, spacing=115))
        p.drawText(QRectF(br.left() + 18, br.top() + 12, br.width() - 36, 24),
                   flags(Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignVCenter), "CUPCAKE 🐾")
        p.setPen(qc(T.IVORY2))
        p.setFont(T.font(10.6))
        p.drawText(QRectF(br.left() + 18, br.top() + 42, br.width() - 36, 60),
                   flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignTop, Qt.TextFlag.TextWordWrap), self.msg[:n])
        p.restore()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        now = time.monotonic()
        since = now - self.shown_at
        # bubble: drawn live while it pops and types, then a cached image
        br = self.bubble_rect()
        pop = ease_out_back(min(1.0, max(0.0, (since - 0.35) / 0.45)), 1.6)
        n = int(max(0.0, since - 0.6) * 55)
        if self._settled(since):
            if self._bubble is None:
                self._bubble = self._hipix()
                bp = QPainter(self._bubble)
                self._draw_bubble(bp, 1.0, len(self.msg))
                bp.end()
            p.drawPixmap(0, 0, self._bubble)
        elif pop > 0:
            self._draw_bubble(p, pop, n)
        ready = pop > 0.95
        for b, want in ((self.b_done, ready), (self.b_later, ready and self.kind != "hello")):
            if b.isVisible() != want:
                b.setVisible(want)
        # puppy
        pr = self.puppy_rect()
        hop = abs(math.sin(min(since, 1.2) * math.pi * 2.5)) * 14 * max(0.0, 1 - since / 1.2)
        idle_hop = abs(math.sin(now * 3.2)) * 3 if since > 1.2 else 0
        bk = now - self.blink_at
        blink = 1.0 - abs(bk - 0.07) / 0.07 if bk < 0.14 else 0.0
        talk = (0.5 + 0.5 * math.sin(now * 14)) if 0.6 < since < 0.6 + len(self.msg) / 55 else 0.15
        p.save()
        p.translate(pr.left(), pr.top() - hop - idle_hop)
        p.scale(pr.width() / 200, pr.height() / 190)
        ART.draw(p, now - self.t0, max(0.0, blink), talk, 1.4 if since < 3 else 1.0)
        p.restore()
        # hearts
        for x, y, vx, vy, s in self.hearts:
            k = (now - s) / 1.4
            hx, hy = x + vx * k, y + vy * k * 1.5
            p.setOpacity(max(0.0, 1 - k))
            hp = QPainterPath()
            sz = 7 + 3 * k
            hp.moveTo(hx, hy + sz * 0.9)
            hp.cubicTo(hx - sz * 1.6, hy - sz * 0.2, hx - sz * 0.6, hy - sz * 1.3, hx, hy - sz * 0.4)
            hp.cubicTo(hx + sz * 0.6, hy - sz * 1.3, hx + sz * 1.6, hy - sz * 0.2, hx, hy + sz * 0.9)
            p.fillPath(hp, qc(T.MAROON_L))
            p.setOpacity(1.0)
        p.end()


# ---------------------------------------------------------------------------------------------- when to show what
class ReminderScheduler(QObject):
    show = pyqtSignal(str, str, str)       # kind, title, message

    INTERVALS = {"water": 60, "eyes": 45, "stretch": 90}          # minutes
    MEALS = [("breakfast", (8, 30), (10, 30)), ("lunch", (13, 15), (15, 0)), ("tea", (17, 0), (18, 30)),
             ("dinner", (20, 30), (22, 0)), ("sleep", (23, 30), (23, 59))]
    MIN_GAP = 12                                                    # minutes between two reminders

    def __init__(self, settings: dict, save, parent=None):
        super().__init__(parent)
        self.settings, self.save = settings, save
        self.enabled = settings.get("reminders", True)
        start = datetime.now()
        self.due = {k: start + timedelta(minutes=v * (0.5 if k == "water" else 1)) for k, v in self.INTERVALS.items()}
        self.last_shown = start - timedelta(minutes=self.MIN_GAP - 3)
        self.busy = lambda: False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(20_000)

    def set_enabled(self, on: bool):
        self.enabled = on
        self.settings["reminders"] = on
        self.save()

    def message(self, kind):
        return random.choice(C.REMINDERS[kind])

    def fire(self, kind):
        self.last_shown = datetime.now()
        self.show.emit(kind, TITLES.get(kind, "Reminder"), self.message(kind))

    def answered(self, kind, how):
        now = datetime.now()
        if how == "later":
            if kind in self.due:
                self.due[kind] = now + timedelta(minutes=10)
            else:
                self.settings.setdefault("meal_snooze", {})[kind] = (now + timedelta(minutes=10)).isoformat(timespec="minutes")
                self.save()
        elif kind in self.INTERVALS:
            self.due[kind] = now + timedelta(minutes=self.INTERVALS[kind])

    def check(self):
        if not self.enabled or self.busy():
            return
        now = datetime.now()
        if now - self.last_shown < timedelta(minutes=self.MIN_GAP):
            return
        today = now.date().isoformat()
        done = self.settings.setdefault("meals_done", {})
        snooze = self.settings.setdefault("meal_snooze", {})
        for kind, (h0, m0), (h1, m1) in self.MEALS:
            start, end = now.replace(hour=h0, minute=m0, second=0), now.replace(hour=h1, minute=m1, second=59)
            if start <= now <= end and done.get(kind) != today:
                if snooze.get(kind) and now.isoformat(timespec="minutes") < snooze[kind]:
                    continue
                done[kind] = today
                snooze.pop(kind, None)
                self.save()
                self.fire(kind)
                return
        due_now = [k for k, d in self.due.items() if now >= d]
        if due_now:
            kind = min(due_now, key=lambda k: self.due[k])
            self.due[kind] = now + timedelta(minutes=self.INTERVALS[kind])
            self.fire(kind)
