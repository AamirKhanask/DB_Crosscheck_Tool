"""MW Live Report Check - main window (PyQt6).

Live Check page: two files (each read on its own thread, at the same time), output folder, run, animated summary.
Results page: one line per database row with filter + search, and the per-check detail of the selected row.
"""
import itertools
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from PyQt6.QtCore import (QAbstractTableModel, QEasingCurve, QModelIndex, QPointF, QPropertyAnimation, QRectF, QSize, Qt,
                          QTimer, QObject, QVariantAnimation, pyqtSignal)
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QIcon, QPainter, QPixmap, QPen, QLinearGradient, QBrush
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QFileDialog, QGraphicsOpacityEffect, QGridLayout,
                             QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow, QMessageBox,
                             QScrollArea, QSizePolicy, QSplitter, QStackedWidget, QTableView, QVBoxLayout, QWidget)

import paths
from core import live_check as LC
from core.engine import Cancelled
from core.header_detect import make_schema
from core.normalize import label_key
from core.reader import load_sheet, read_top_rows

from . import content as C
from . import theme as T
from .fx import (AA, TEXT_AA, BismillahBanner, ClockWidget, Confetti, DocIcon, Emblem, FancyButton, GlassCard,
                 GlowProgress, InspirationCard, QuoteStrip, SegmentedTabs, SkyGreeting, StatTile, Ticker, alive, due, flags,
                 paint_emblem, rounded)
from .puppy import TITLES, PuppyPopup, ReminderScheduler
from .splash import Splash
from .theme import qc

APP_TITLE = "MW Live Report Check"
VERSION = "2.0"

ROLE_TITLE = {LC.ROLE_DB: "Filled customer database", LC.ROLE_LIVE: "MW Live Report"}
ROLE_TAG = {LC.ROLE_DB: "XLSX", LC.ROLE_LIVE: "XLS"}
EXCEL_EXT = (".xlsx", ".xlsm", ".xls")
FILE_FILTER = "Excel files (*.xlsx *.xlsm *.xls);;All files (*.*)"
FILTERS = ["Everything that is not PASS", "All rows", "Layer 1 FAIL", "Layer 1 PASS", "Link not found", "Cannot verify",
           "Layer 2 FAIL", "Layer 2 PASS", "Layer 1 FAIL but Layer 2 PASS", "FAIL in both layers"]
L2_SHORT = {LC.L2_NE: "L2 NE freq", LC.L2_FE: "L2 FE freq", LC.L2_PDB: "L2 P vs DB", LC.L2_PLIVE: "L2 P vs Live"}
VERDICT_COLOR = {LC.PASS: T.PASS_C, LC.FAIL: T.FAIL_C, LC.NO_LIVE: T.WARN_C, LC.NOT_FOUND: T.WARN_C, LC.EMPTY: T.GREY,
                 LC.O_NO_NAME: T.GREY, LC.O_PASS: T.PASS_C, LC.O_FAIL: T.FAIL_C, LC.O_NOT_FOUND: T.WARN_C,
                 LC.O_UNVERIFIED: T.WARN_C}

C.REMINDERS.setdefault("pat", ["You called? I'm right here 🐶", "Pat pat! You're doing amazing today 🐾",
                               "I'm guarding your files. No bugs allowed! 🐕", "Woof woof! That means 'keep smiling' 🐾"])
TITLES.setdefault("pat", "Woof!")
TITLES.setdefault("done", "All done!")


def open_path(p: str):
    try:
        if sys.platform.startswith("win"):
            os.startfile(p)                                   # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", p])
        else:
            subprocess.Popen(["xdg-open", p])
    except Exception as e:
        QMessageBox.critical(None, APP_TITLE, f"Cannot open:\n{p}\n\n{e}")


def guess_roles(paths_):
    """Which dropped/picked file is which: by name and extension."""
    def live_score(p):
        n = Path(p).name.casefold()
        s = 0
        s += 3 if n.endswith(".xls") else 0
        s += sum(2 for k in ("live", "link report", "link_report", "microwave", "nms") if k in n)
        s -= sum(2 for k in ("database", "design", "livecheck", "_db", " db") if k in n)
        return s
    ps = [p for p in paths_ if p.lower().endswith(EXCEL_EXT)][:2]
    if not ps:
        return {}
    if len(ps) == 1:
        return {LC.ROLE_LIVE if live_score(ps[0]) > 0 else LC.ROLE_DB: ps[0]}
    a, b = ps
    return {LC.ROLE_LIVE: a, LC.ROLE_DB: b} if live_score(a) >= live_score(b) else {LC.ROLE_LIVE: b, LC.ROLE_DB: a}


# ---------------------------------------------------------------------------------------------- small widgets
class ElideLabel(QLabel):
    def __init__(self, text="", parent=None, mode=Qt.TextElideMode.ElideMiddle, max_hint=900):
        super().__init__(parent)
        self._full = text
        self.mode = mode
        self.max_hint = max_hint
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def sizeHint(self):
        h = super().sizeHint().height()
        return QSize(min(self.max_hint, int(self.fontMetrics().horizontalAdvance(self._full)) + 8), h)

    def minimumSizeHint(self):
        return QSize(60, super().minimumSizeHint().height())

    def setText(self, t):
        self._full = t
        self.setToolTip(t if t else "")
        self.updateGeometry()
        self._apply()

    def resizeEvent(self, e):
        self._apply()
        super().resizeEvent(e)

    def _apply(self):
        super().setText(self.fontMetrics().elidedText(self._full, self.mode, max(20, self.width() - 4)))


class SectionTitle(QWidget):
    def __init__(self, num, title, hint="", parent=None):
        super().__init__(parent)
        self.num, self.title, self.hint = num, title, hint
        self.setFixedHeight(46 if hint else 32)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setRenderHint(TEXT_AA)
        badge = QRectF(0, 2, 28, 28)
        g = QLinearGradient(badge.topLeft(), badge.bottomRight())
        g.setColorAt(0, qc(T.ROYAL_L))
        g.setColorAt(1, qc(T.MAROON))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(badge)
        p.setPen(qc(T.IVORY))
        p.setFont(T.font(10, QFont.Weight.Bold, T.DISPLAY_FAMILY))
        p.drawText(badge, flags(Qt.AlignmentFlag.AlignCenter), str(self.num))
        p.setFont(T.font(12.5, QFont.Weight.DemiBold, T.DISPLAY_FAMILY))
        p.drawText(QRectF(40, 0, self.width() - 40, 32), flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter),
                   self.title)
        if self.hint:
            p.setPen(qc(T.GREY))
            p.setFont(T.font(9.2))
            p.drawText(QRectF(40, 28, self.width() - 40, 18), flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter),
                       self.hint)
        p.end()


def label(text="", color=T.IVORY2, size=9.8, weight=QFont.Weight.Normal, wrap=True):
    lb = QLabel(text)
    lb.setFont(T.font(size, weight))
    lb.setStyleSheet(f"color: {color};")
    lb.setWordWrap(wrap)
    return lb


def set_color(lb: QLabel, color):
    lb.setStyleSheet(f"color: {color};")


class Dot(QWidget):
    """Status light that softly pulses."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(14, 14)
        self.color = T.PASS_C
        self.busy = False
        Ticker.get().tick.connect(lambda t: self.busy and alive(self) and due(self, t, 30) and self.update())

    def paintEvent(self, _e):
        import math
        p = QPainter(self)
        p.setRenderHint(AA)
        k = 0.5 + 0.5 * math.sin(time.monotonic() * 3) if self.busy else 0.6
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(self.color, 0.25 * k))
        p.drawEllipse(QPointF(7, 7), 6.5, 6.5)
        p.setBrush(qc(self.color))
        p.drawEllipse(QPointF(7, 7), 3.5, 3.5)
        p.end()


# ---------------------------------------------------------------------------------------------- file card (drop zone)
class FileCard(GlassCard):
    browse = pyqtSignal()
    dropped = pyqtSignal(list)
    sheetChosen = pyqtSignal(str)

    def __init__(self, role, parent=None):
        super().__init__(parent, radius=16, alpha=0.70)
        self.role = role
        self.setAcceptDrops(True)
        self.dragging = False
        self.t0 = time.monotonic()
        g = QGridLayout(self)
        g.setContentsMargins(18, 16, 18, 16)
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(6)
        self.icon = DocIcon(ROLE_TAG[role])
        g.addWidget(self.icon, 0, 0, 2, 1, Qt.AlignmentFlag.AlignTop)
        self.lb_title = label(ROLE_TITLE[role], T.IVORY, 11.5, QFont.Weight.DemiBold, wrap=False)
        g.addWidget(self.lb_title, 0, 1)
        self.b_browse = FancyButton("Browse", kind="ghost", icon="open")
        self.b_browse.clicked.connect(self.browse.emit)
        g.addWidget(self.b_browse, 0, 2, Qt.AlignmentFlag.AlignRight)
        self.lb_path = ElideLabel("Drop the file here, or press Browse", max_hint=150)
        self.lb_path.setFont(T.font(9.4))
        self.lb_path.setStyleSheet(f"color: {T.GREY};")
        g.addWidget(self.lb_path, 1, 1, 1, 2)
        self.lb_status = label("Not selected yet", T.GREY, 9.4)
        self.lb_status.setMinimumHeight(36)
        self.lb_status.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        g.addWidget(self.lb_status, 2, 0, 1, 3)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label("Sheet", T.GREY, 9.4, wrap=False))
        self.cb_sheet = QComboBox()
        self.cb_sheet.setEnabled(False)
        self.cb_sheet.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.cb_sheet.setMinimumWidth(150)
        self.cb_sheet.activated.connect(lambda _i: self.sheetChosen.emit(self.cb_sheet.currentText()))
        row.addWidget(self.cb_sheet, 1)
        g.addLayout(row, 3, 0, 1, 3)
        g.setColumnStretch(1, 1)
        Ticker.get().tick.connect(lambda t: self.dragging and due(self, t, 60) and self.update())

    def set_status(self, text, color):
        self.lb_status.setText(text)
        set_color(self.lb_status, color)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith(EXCEL_EXT) for u in e.mimeData().urls()):
            e.acceptProposedAction()
            self.dragging = True
            self.update()

    def dragLeaveEvent(self, _e):
        self.dragging = False
        self.update()

    def dropEvent(self, e):
        self.dragging = False
        self.update()
        files = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(EXCEL_EXT)]
        if files:
            e.acceptProposedAction()
            self.dropped.emit(files)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.dragging:
            p = QPainter(self)
            p.setRenderHint(AA)
            r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
            p.fillPath(rounded(r, 14), qc(T.ROYAL, 0.12))
            pen = QPen(qc(T.ROYAL_L), 2, Qt.PenStyle.DashLine)
            pen.setDashOffset(-(time.monotonic() - self.t0) * 16)
            p.setPen(pen)
            p.drawPath(rounded(r, 14))
            p.setPen(qc(T.IVORY))
            p.setFont(T.font(12, QFont.Weight.DemiBold))
            p.drawText(r, flags(Qt.AlignmentFlag.AlignCenter), "Drop to read it")
            p.end()


# ---------------------------------------------------------------------------------------------- table model
class TableModel(QAbstractTableModel):
    def __init__(self, headers=(), parent=None):
        super().__init__(parent)
        self.headers = list(headers)
        self.rows = []          # list of lists
        self.keys = []          # per row: tag (overall) or None
        self.bold_cols = set()
        self.sep_rows = set()

    def set(self, headers, rows, keys=None, bold_cols=(), sep_rows=()):
        self.beginResetModel()
        self.headers = list(headers)
        self.rows = rows
        self.keys = keys or [None] * len(rows)
        self.bold_cols = set(bold_cols)
        self.sep_rows = set(sep_rows)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, s, o, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and o == Qt.Orientation.Horizontal and s < len(self.headers):
            return self.headers[s]
        return None

    def data(self, ix, role=Qt.ItemDataRole.DisplayRole):
        if not ix.isValid():
            return None
        r, c = ix.row(), ix.column()
        v = self.rows[r][c]
        if role == Qt.ItemDataRole.DisplayRole:
            return "" if v is None else str(v)
        if role == Qt.ItemDataRole.ForegroundRole:
            s = "" if v is None else str(v)
            if s in VERDICT_COLOR:
                return QColor(VERDICT_COLOR[s])
            if s.startswith("PASS"):
                return QColor(T.PASS_C)
            if s.startswith("FAIL"):
                return QColor(T.FAIL_C)
            if r in self.sep_rows:
                return QColor(T.ROYAL_L)
            return None
        if role == Qt.ItemDataRole.FontRole and (c in self.bold_cols or r in self.sep_rows):
            f = T.font(9.8, QFont.Weight.Bold)
            return f
        if role == Qt.ItemDataRole.BackgroundRole and r in self.sep_rows:
            return QColor(T.CARD2)
        return None


def make_table(model, stretch_last=True):
    t = QTableView()
    t.setModel(model)
    t.setAlternatingRowColors(True)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(30)
    t.setShowGrid(False)
    t.setWordWrap(False)
    t.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    t.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    h = t.horizontalHeader()
    h.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    h.setStretchLastSection(stretch_last)
    h.setHighlightSections(False)
    t.setFont(T.font(9.8))
    return t


# ---------------------------------------------------------------------------------------------- thread -> GUI messages
class Bridge(QObject):
    msg = pyqtSignal(object)


def fade_in(w: QWidget, ms=450, delay=0):
    eff = QGraphicsOpacityEffect(w)
    eff.setOpacity(0.0)
    w.setGraphicsEffect(eff)
    a = QPropertyAnimation(eff, b"opacity", w)
    a.setDuration(ms)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve(QEasingCurve.Type.OutCubic))
    a.finished.connect(lambda: w.setGraphicsEffect(None))
    QTimer.singleShot(delay, a.start)
    w._fade_anim = a


# ---------------------------------------------------------------------------------------------- the window
class MainWindow(QMainWindow):
    HERO_TALL, HERO_SHORT = 156, 136          # greeting + ayah row: compact so the work area stays in view
    def __init__(self):
        super().__init__()
        paths.prepare()
        self.settings = paths.load_settings()
        self.output_dir = self.settings.get("output_dir") or str(paths.DEFAULT_OUTPUT_DIR)
        try:
            self.cfg, _ = LC.load_config(paths.LIVE_CHECK_DEFAULT, paths.LIVE_CHECK_USER)
            self.cfg_error = ""
        except Exception as e:
            self.cfg, self.cfg_error = LC.LiveConfig(), str(e)
        self.files = {LC.ROLE_DB: "", LC.ROLE_LIVE: ""}
        self.sheets, self.schemas, self.sheet_names = {}, {}, {}
        self.reading = {}                 # role -> (token, start time)
        self._tokens = itertools.count(1)
        self.running = False
        self.result = None
        self.report_path = ""
        self.cancel_evt = threading.Event()
        self.bridge = Bridge()
        self.bridge.msg.connect(self._on_msg)
        self.rows_shown = []              # result row index per table row

        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(app_icon())
        self._build()
        self._place()
        self._refresh()
        self.read_timer = QTimer(self)
        self.read_timer.timeout.connect(self._read_ticks)
        self.read_timer.start(250)
        if self.cfg_error:
            QTimer.singleShot(400, lambda: QMessageBox.critical(self, APP_TITLE, self.cfg_error))

    # ------------------------------------------------------------------------------------------ layout
    def _place(self):
        scr = self.screen().availableGeometry()
        w, h = min(1440, int(scr.width() * 0.92)), min(940, int(scr.height() * 0.92))
        self.resize(w, h)
        self.setMinimumSize(min(1080, scr.width()), min(700, scr.height()))
        self.move(scr.center().x() - w // 2, scr.center().y() - h // 2)

    def _build(self):
        from .fx import Backdrop
        root = Backdrop()
        self.setCentralWidget(root)
        self.root = root
        v = QVBoxLayout(root)
        v.setContentsMargins(20, 10, 20, 8)
        v.setSpacing(10)

        # ---- header: emblem + name | Bismillah | controls + clock
        head = QWidget()
        hg = QGridLayout(head)
        hg.setContentsMargins(0, 0, 0, 0)
        left = QWidget()
        lh = QHBoxLayout(left)
        lh.setContentsMargins(0, 0, 0, 0)
        lh.setSpacing(12)
        lh.addWidget(Emblem(42))
        names = QVBoxLayout()
        names.setSpacing(0)
        t1 = label(APP_TITLE, T.IVORY, 13, QFont.Weight.Bold, wrap=False)
        t1.setFont(T.font(13, QFont.Weight.Bold, T.DISPLAY_FAMILY))
        names.addWidget(t1)
        names.addWidget(label("Database  ⇄  Live Report verifier", T.GREY, 9.2, wrap=False))
        lh.addLayout(names)
        lh.addStretch(1)
        hg.addWidget(left, 0, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.bismillah = BismillahBanner()
        hg.addWidget(self.bismillah, 0, 1)
        right = QWidget()
        rh = QHBoxLayout(right)
        rh.setContentsMargins(0, 0, 0, 0)
        rh.setSpacing(8)
        rh.addStretch(1)
        icons = QVBoxLayout()
        icons.setSpacing(6)
        self.b_bell = FancyButton(kind="icon", icon="bell", small=True)
        self.b_bell.clicked.connect(self._toggle_reminders)
        self.b_paw = FancyButton(kind="icon", icon="heart", tooltip="Say hi to CupCake", small=True)
        self.b_paw.clicked.connect(lambda: self._puppy("pat", TITLES["pat"], C.REMINDERS["pat"]))
        icons.addWidget(self.b_bell)
        icons.addWidget(self.b_paw)
        rh.addLayout(icons)
        self.clock = ClockWidget()
        rh.addWidget(self.clock)
        hg.addWidget(right, 0, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        side = max(left.sizeHint().width(), right.sizeHint().width())
        left.setMinimumWidth(side)                       # equal sides keep the Bismillah exactly centred
        right.setMinimumWidth(side)
        self.bismillah.setMinimumWidth(200)
        hg.setColumnStretch(0, 0)
        hg.setColumnStretch(1, 1)
        hg.setColumnStretch(2, 0)
        v.addWidget(head)
        self.head = head

        # ---- hero: sky greeting + ayah/hadith
        self.hero = QWidget()
        hh = QHBoxLayout(self.hero)
        hh.setContentsMargins(0, 0, 0, 0)
        hh.setSpacing(10)
        self.sky = SkyGreeting()
        self.sky.set_name(self.settings.get("display_name", ""))
        self.sky.nameClicked.connect(self._edit_name)
        hh.addWidget(self.sky, 3)
        self.insp = InspirationCard()
        hh.addWidget(self.insp, 2)
        self.HERO_H = self.HERO_TALL
        self.hero.setFixedHeight(self.HERO_H)
        v.addWidget(self.hero)

        # ---- quotes
        self.quotes = QuoteStrip()
        v.addWidget(self.quotes)

        # ---- tabs row
        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(10)
        self.tabs = SegmentedTabs(["Live Check", "Results"])
        self.tabs.resize(self.tabs.sizeHint())
        self.tabs.setFixedSize(self.tabs.sizeHint())
        self.tabs.changed.connect(self._tab_changed)
        tabs_row.addWidget(self.tabs)
        self.b_focus = FancyButton(kind="icon", icon="up", tooltip="Hide the greeting area (more room)")
        self.b_focus.clicked.connect(lambda: self._set_hero(self.hero.maximumHeight() == 0))
        tabs_row.addWidget(self.b_focus)
        tabs_row.addStretch(1)
        self.dot = Dot()
        tabs_row.addWidget(self.dot)
        self.status = ElideLabel("Ready")
        self.status.setFont(T.font(9.6))
        self.status.setStyleSheet(f"color: {T.IVORY2};")
        tabs_row.addWidget(self.status)
        v.addLayout(tabs_row)

        # ---- pages
        self.stack = QStackedWidget()
        self.page_check = QScrollArea()
        self.page_check.setWidgetResizable(True)
        self.page_check.setFrameShape(QScrollArea.Shape.NoFrame)
        body = QWidget()
        body.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.page_check.setWidget(body)
        self._build_check(body)
        self.page_res = QWidget()
        self._build_results(self.page_res)
        self.stack.addWidget(self.page_check)
        self.stack.addWidget(self.page_res)
        v.addWidget(self.stack, 1)

        foot = QHBoxLayout()
        self.foot_l = label(f"Both files are only read — the result is saved as a new Excel file.", T.GREY2, 8.6, wrap=False)
        foot.addWidget(self.foot_l)
        foot.addStretch(1)
        foot.addWidget(label(f"v{VERSION}  ·  made with care", T.GREY2, 8.6, wrap=False))
        v.addLayout(foot)

        # ---- overlays
        self.confetti = Confetti(root)
        self.puppy = PuppyPopup(root)
        self.reminders = ReminderScheduler(self.settings, lambda: paths.save_settings(self.settings), self)
        self.reminders.busy = lambda: self.puppy.isVisible() or self.running
        self.reminders.show.connect(lambda k, t, m: self._puppy(k, t, m))
        self.puppy.answered.connect(self.reminders.answered)
        self._bell_look()
        self.hero_anim = QPropertyAnimation(self.hero, b"maximumHeight", self)
        self.hero_anim.setDuration(420)
        self.hero_anim.setEasingCurve(QEasingCurve(QEasingCurve.Type.InOutCubic))
        self.hero.setMinimumHeight(0)
        self.hero.setMaximumHeight(self.HERO_H)
        self.quotes.setFixedHeight(QuoteStrip.HEIGHT)
        self.quotes.setMinimumHeight(0)
        self.quote_anim = QPropertyAnimation(self.quotes, b"maximumHeight", self)
        self.quote_anim.setDuration(420)
        self.quote_anim.setEasingCurve(QEasingCurve(QEasingCurve.Type.InOutCubic))

    def _card_section(self, num, title, hint=""):
        card = GlassCard(radius=18, alpha=0.80)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 14, 20, 16)
        lay.setSpacing(10)
        self._title_row = QHBoxLayout()
        self._title_row.addWidget(SectionTitle(num, title, hint), 1)
        lay.addLayout(self._title_row)
        return card, lay

    def _build_check(self, page):
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 2, 8, 10)
        v.setSpacing(12)
        # ---- files
        card, lay = self._card_section(1, "Select the two files",
                                       "Each file is read on its own, at the same time — drop or pick one, then the other right away.")
        self.b_both = FancyButton("Pick both at once", kind="ghost", icon="both",
                                  tooltip="Select the database and the Live Report together — each goes to its own card")
        self.b_both.clicked.connect(self.pick_both)
        self._title_row.addWidget(self.b_both, 0, Qt.AlignmentFlag.AlignTop)
        row = QHBoxLayout()
        row.setSpacing(14)
        self.cards = {}
        for role in (LC.ROLE_DB, LC.ROLE_LIVE):
            fc = FileCard(role)
            fc.browse.connect(lambda ro=role: self.browse(ro))
            fc.dropped.connect(lambda fs, ro=role: self._dropped(ro, fs))
            fc.sheetChosen.connect(lambda s, ro=role: self._sheet_changed(ro, s))
            self.cards[role] = fc
            row.addWidget(fc, 1)
        lay.addLayout(row)
        v.addWidget(card)
        # ---- output + run side by side
        both = QHBoxLayout()
        both.setSpacing(14)
        card, lay = self._card_section(2, "Where to save the result")
        self.e_out = QLineEdit(self.output_dir)
        self.e_out.setReadOnly(True)
        lay.addWidget(self.e_out)
        br = QHBoxLayout()
        self.b_out = FancyButton("Change", kind="ghost", icon="folder")
        self.b_out.clicked.connect(self.choose_output)
        self.b_open_dir = FancyButton("Open folder", kind="ghost", icon="excel")
        self.b_open_dir.clicked.connect(lambda: self._open_dir(self.output_dir))
        br.addWidget(self.b_out)
        br.addWidget(self.b_open_dir)
        br.addStretch(1)
        lay.addLayout(br)
        lay.addStretch(1)
        both.addWidget(card, 2)
        card, lay = self._card_section(3, "Run the check")
        rr = QHBoxLayout()
        rr.setSpacing(10)
        self.b_run = FancyButton("Run the check", kind="primary", icon="play", big=True)
        self.b_run.clicked.connect(self.run)
        self.b_cancel = FancyButton("Cancel", kind="danger", icon="stop")
        self.b_cancel.clicked.connect(self.cancel)
        rr.addWidget(self.b_run)
        rr.addWidget(self.b_cancel)
        self.pbar = GlowProgress()
        rr.addWidget(self.pbar, 1)
        self.lb_pct = label("", T.IVORY, 11, QFont.Weight.Bold, wrap=False)
        self.lb_pct.setFont(T.font(11.5, QFont.Weight.Bold, T.DISPLAY_FAMILY))
        self.lb_pct.setMinimumWidth(48)
        rr.addWidget(self.lb_pct)
        lay.addLayout(rr)
        self.lb_run = label("", T.GREY, 9.6)
        lay.addWidget(self.lb_run)
        lay.addStretch(1)
        both.addWidget(card, 3)
        v.addLayout(both)
        # ---- summary
        card, lay = self._card_section(4, "Summary")
        self.tiles = {}
        specs = [("LAYER 1", [("rows", "Rows checked", T.IVORY2), ("p1", "PASS", T.PASS_C), ("f1", "FAIL", T.FAIL_C),
                              ("nf", "Link not found", T.WARN_C), ("cv", "Cannot verify", T.WARN_C)]),
                 ("LAYER 2  ·  EXTRA VERIFICATION", [("p2", "PASS", T.PASS_C), ("f2", "FAIL", T.FAIL_C),
                                                     ("x", "Layer 1 FAIL but Layer 2 PASS", T.ROYAL_L),
                                                     ("b", "FAIL in both layers", T.MAROON_L)])]
        for cap, tiles in specs:
            c = label(cap, T.GREY, 8.4, QFont.Weight.Bold, wrap=False)
            c.setFont(T.font(8.4, QFont.Weight.Bold, spacing=115))
            lay.addWidget(c)
            tr = QHBoxLayout()
            tr.setSpacing(10)
            for key, text, col in tiles:
                st = StatTile(text, col)
                self.tiles[key] = st
                tr.addWidget(st, 1)
            if len(tiles) < 5:
                tr.addStretch(1)
            lay.addLayout(tr)
        self.lb_sum = label("Run the check to see the outcome here.", T.GREY, 9.6)
        self.lb_sum.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.lb_sum)
        bb = QHBoxLayout()
        self.b_xlsx = FancyButton("Open result Excel", kind="primary", icon="excel")
        self.b_xlsx.clicked.connect(lambda: self.report_path and open_path(self.report_path))
        self.b_view = FancyButton("View results", kind="ghost", icon="chart")
        self.b_view.clicked.connect(lambda: self.tabs.set_index(1))
        bb.addWidget(self.b_xlsx)
        bb.addWidget(self.b_view)
        bb.addStretch(1)
        lay.addLayout(bb)
        v.addWidget(card)
        v.addStretch(1)

    def _build_results(self, page):
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        card = GlassCard(radius=18, alpha=0.82)
        outer.addWidget(card)
        v = QVBoxLayout(card)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(10)
        top = QHBoxLayout()
        self.lb_res = label("No results yet — run the check on the Live Check page.", T.IVORY2, 10)
        top.addWidget(self.lb_res, 1)
        self.b_xlsx2 = FancyButton("Open result Excel", kind="primary", icon="excel")
        self.b_xlsx2.clicked.connect(lambda: self.report_path and open_path(self.report_path))
        top.addWidget(self.b_xlsx2, 0, Qt.AlignmentFlag.AlignTop)
        v.addLayout(top)
        bar = QHBoxLayout()
        bar.setSpacing(10)
        bar.addWidget(label("Show", T.GREY, 9.6, wrap=False))
        self.cb_filter = QComboBox()
        self.cb_filter.addItems(FILTERS)
        self.cb_filter.setMinimumWidth(260)
        self.cb_filter.currentIndexChanged.connect(lambda _i: self._render())
        bar.addWidget(self.cb_filter)
        bar.addSpacing(10)
        self.e_search = QLineEdit()
        self.e_search.setPlaceholderText("Search link or site …")
        self.e_search.setClearButtonEnabled(True)
        self.e_search.setMinimumWidth(240)
        self.e_search.textChanged.connect(lambda _t: self._render_later())
        bar.addWidget(self.e_search)
        bar.addSpacing(10)
        self.lb_count = label("", T.GREY, 9.6, wrap=False)
        bar.addWidget(self.lb_count)
        bar.addStretch(1)
        v.addLayout(bar)
        split = QSplitter(Qt.Orientation.Vertical)
        split.setChildrenCollapsible(False)
        self.model = TableModel()
        self.table = make_table(self.model, stretch_last=False)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._detail())
        split.addWidget(self.table)
        det = QWidget()
        dv = QVBoxLayout(det)
        dv.setContentsMargins(0, 6, 0, 0)
        dv.setSpacing(6)
        self.lb_det = label("Select a row above to see the database value next to the Live Report value.", T.GREY, 9.4)
        dv.addWidget(self.lb_det)
        self.dmodel = TableModel(("Check", "Database", "Live Report", "Live column", "Result"))
        self.dtable = make_table(self.dmodel)
        self.dtable.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for i, w in enumerate((180, 160, 170, 280)):
            self.dtable.setColumnWidth(i, w)
        dv.addWidget(self.dtable, 1)
        split.addWidget(det)
        self.table.setMinimumHeight(150)
        self.dtable.setMinimumHeight(110)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([480, 300])
        v.addWidget(split, 1)
        self._make_cols([c.name for c in self.cfg.active()], [L2_SHORT.get(n, n) for n in self.cfg.l2_names()])
        self._render_job = QTimer(self, singleShot=True)
        self._render_job.timeout.connect(self._render)

    # ------------------------------------------------------------------------------------------ chrome
    def showEvent(self, e):
        super().showEvent(e)
        dark_title_bar(self)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "puppy"):
            self.puppy.reposition()
            self.confetti.setGeometry(self.root.rect())
            want = self.HERO_TALL if self.height() >= 860 else self.HERO_SHORT
            if want != self.HERO_H:
                self.HERO_H = want
                if self.hero.maximumHeight() > 0 and self.hero_anim.state() != QPropertyAnimation.State.Running:
                    self.hero.setFixedHeight(want)
                    self.hero.setMinimumHeight(0)

    def entrance(self):
        for i, w in enumerate((self.head, self.hero, self.quotes, self.tabs, self.stack)):
            fade_in(w, 650, 80 + i * 130)

    def _tab_changed(self, i):
        self.stack.setCurrentIndex(i)
        fade_in(self.stack.currentWidget(), 380)
        self._set_hero(i == 0)

    def _set_hero(self, show):
        self.hero_anim.stop()
        self.hero.setMinimumHeight(0)
        self.hero_anim.setStartValue(self.hero.height())
        self.hero_anim.setEndValue(self.HERO_H if show else 0)
        self.hero_anim.start()
        self.quote_anim.stop()
        self.quotes.setMinimumHeight(0)
        self.quote_anim.setStartValue(self.quotes.height())
        self.quote_anim.setEndValue(QuoteStrip.HEIGHT if show else 0)
        self.quote_anim.start()
        self.b_focus.icon = "up" if show else "down"
        self.b_focus.setToolTip("Hide the greeting area (more room)" if show else "Show the greeting area")
        self.b_focus.update()

    def _edit_name(self):
        name, ok = QInputDialog.getText(self, "Your name", "What should the greeting call you?",
                                       text=self.settings.get("display_name", ""))
        if ok:
            self.settings["display_name"] = name.strip()
            paths.save_settings(self.settings)
            self.sky.set_name(name)

    def _bell_look(self):
        on = self.reminders.enabled
        self.b_bell.icon = "bell" if on else "bell_off"
        self.b_bell.setToolTip("CupCake's reminders are ON (water, meals, breaks) — click to turn off" if on
                               else "CupCake's reminders are OFF — click to turn on")
        self.b_bell.update()

    def _toggle_reminders(self):
        self.reminders.set_enabled(not self.reminders.enabled)
        self._bell_look()
        self._set_status("Reminders on — CupCake will look after you 🐾" if self.reminders.enabled else "Reminders off",
                         T.IVORY2)

    def _puppy(self, kind, title, msg):
        import random
        if isinstance(msg, list):
            msg = random.choice(msg)
        if self.puppy.isVisible() and kind not in ("pat",):
            return
        self.puppy.pop(kind, title, msg)

    def say_hello(self):
        if self.reminders.enabled:
            self._puppy("hello", TITLES["hello"], C.REMINDERS["hello"])

    def _set_status(self, text, color=T.IVORY2, dot=None):
        self.status.setText(text)
        set_color(self.status, color)
        self.dot.color = dot or (T.WARN_C if (self.reading or self.running) else T.PASS_C)

    # ------------------------------------------------------------------------------------------ background work
    def _thread(self, fn):
        threading.Thread(target=fn, daemon=True).start()

    def _on_msg(self, m):
        kind = m[0]
        if kind == "read":
            self._read_done(*m[1:])
        elif kind == "progress":
            _, p, text = m
            if self.running:
                self.pbar.set_value(p)
                self.lb_pct.setText(f"{int(p)}%")
                self.lb_run.setText(f"{text}   ({time.time() - self.t0:,.0f} s)")
                set_color(self.lb_run, T.IVORY2)
                self._set_status(text, T.IVORY2)
        elif kind == "run":
            self._run_done(*m[1:])

    def _read_ticks(self):
        for role, (tok, t0) in self.reading.items():
            fc = self.cards[role]
            fc.set_status(f"Reading the file …  {time.time() - t0:,.0f} s", T.WARN_C)

    # ------------------------------------------------------------------------------------------ files
    def browse(self, role):
        start = str(Path(self.files[role]).parent) if self.files[role] else self.settings.get("last_folder", "")
        p, _ = QFileDialog.getOpenFileName(self, f"Select the {ROLE_TITLE[role]}", start or "", FILE_FILTER)
        if p:
            self._remember_folder(p)
            self.read(role, p, None)

    def pick_both(self):
        ps, _ = QFileDialog.getOpenFileNames(self, "Select both files (database + Live Report)",
                                             self.settings.get("last_folder", ""), FILE_FILTER)
        if ps:
            self._remember_folder(ps[0])
            self._assign(ps, None)

    def _dropped(self, role, files):
        if len(files) == 1:
            self._remember_folder(files[0])
            self.read(role, files[0], None)
        else:
            self._remember_folder(files[0])
            self._assign(files, role)

    def _assign(self, files, preferred_role):
        roles = guess_roles(files)
        if len(files) == 1 and preferred_role:
            roles = {preferred_role: files[0]}
        for role, p in roles.items():
            self.read(role, p, None)

    def _remember_folder(self, p):
        self.settings["last_folder"] = str(Path(p).parent)
        paths.save_settings(self.settings)

    def _sheet_changed(self, role, sheet):
        if self.files[role] and sheet and sheet != getattr(self.schemas.get(role), "sheet", None):
            self.read(role, self.files[role], sheet)

    def _pick_sheet(self, role, path):
        tops = read_top_rows(path, 12, allow_xls=True)
        names = list(tops)
        hint = self.cfg.db_sheet_hint if role == LC.ROLE_DB else self.cfg.live_sheet_hint
        want = {label_key(x) for x in self.cfg.labels()[role]}
        best, score = names[0], (-1, 0)
        for n in names:
            seen = {label_key(str(v)) for row in tops[n] for v in row if v not in (None, "")}
            sc = (len(want & seen), 1 if hint and hint.casefold() == n.casefold() else 0)
            if sc > score:
                best, score = n, sc
        return best, names

    def read(self, role, path, sheet):
        """Starts reading one file on its own thread. The other file can be picked and read at the same time."""
        if self.running:
            return
        tok = next(self._tokens)
        self.reading[role] = (tok, time.time())
        self.files[role] = path
        self.result = None
        fc = self.cards[role]
        fc.lb_path.setText(path)
        set_color(fc.lb_path, T.IVORY2)
        fc.icon.set_state(DocIcon.BUSY)
        fc.set_status("Reading the file …", T.WARN_C)
        self._set_status(f"Reading {Path(path).name} …", T.WARN_C)
        known = self.sheet_names.get(role)

        def work():
            try:
                sh, names = (sheet, None) if sheet else self._pick_sheet(role, path)
                if names is None:
                    names = known or [sh]
                sd = load_sheet(path, sh, allow_xls=True)
                schema = make_schema(role, sd, is_template=(role == LC.ROLE_DB))
                self.bridge.msg.emit(("read", role, tok, (path, sh, names, sd, schema), None))
            except BaseException as e:                       # noqa - shown on the card
                self.bridge.msg.emit(("read", role, tok, None, e))

        self._thread(work)
        self._refresh()

    def _read_done(self, role, tok, out, err):
        if self.reading.get(role, (None,))[0] != tok:
            return                                            # a newer file was chosen for this slot meanwhile
        secs = time.time() - self.reading.pop(role)[1]
        fc = self.cards[role]
        if err is not None:
            self.sheets.pop(role, None)
            self.schemas.pop(role, None)
            fc.icon.set_state(DocIcon.ERR)
            fc.set_status(f"Cannot read this file: {err}", T.FAIL_C)
            self._set_status("Could not read a file", T.FAIL_C, T.FAIL_C)
        else:
            path, sh, names, sd, schema = out
            self.sheets[role], self.schemas[role], self.sheet_names[role] = sd, schema, names
            self._set_status(f"Read {Path(path).name} in {secs:,.1f} s", T.IVORY2)
        self._refresh()

    def _file_status(self, role):
        sch = self.schemas.get(role)
        fc = self.cards[role]
        if sch is None or role in self.reading:
            return
        sd = self.sheets[role]
        have = {label_key(c.label_id) for c in sch.columns}
        missing = [l for l in self.cfg.labels()[role] if label_key(l) not in have]
        last = sd.last_data_row()
        n = max(0, last - sch.data_first + 1) if last >= sch.data_first else 0
        names = self.sheet_names.get(role) or [sch.sheet]
        if [fc.cb_sheet.itemText(i) for i in range(fc.cb_sheet.count())] != names:
            fc.cb_sheet.clear()
            fc.cb_sheet.addItems(names)
        fc.cb_sheet.setCurrentText(sch.sheet)
        if missing:
            fc.icon.set_state(DocIcon.ERR)
            fc.set_status(f"This sheet does not have the column(s) the check needs: {', '.join(missing[:6])}"
                          f"{' …' if len(missing) > 6 else ''}. Choose the right file or sheet.", T.FAIL_C)
        else:
            extra = ""
            if role == LC.ROLE_DB and sd.uncached_formulas:
                extra = (f"  Note: {sd.uncached_formulas:,} formula cells have no saved value — open the file in Excel, "
                         "save it, and select it again.")
            fc.icon.set_state(DocIcon.OK)
            fc.set_status(f"✓  {n:,} rows  ·  header on row {sch.header_last}  ·  all needed columns found.{extra}",
                          T.WARN_C if extra else T.PASS_C)

    def choose_output(self):
        p = QFileDialog.getExistingDirectory(self, "Save the result in", self.output_dir)
        if p:
            self.output_dir = p
            self.e_out.setText(p)
            self.settings["output_dir"] = p
            paths.save_settings(self.settings)

    def _open_dir(self, d):
        Path(d).mkdir(parents=True, exist_ok=True)
        open_path(d)

    def _ready(self):
        if self.cfg_error:
            return False, "The built-in logic could not be read (see the message)."
        if self.reading:
            return False, "Reading " + " and ".join(ROLE_TITLE[r].lower() for r in self.reading) + " …"
        if not all(r in self.schemas for r in (LC.ROLE_DB, LC.ROLE_LIVE)):
            return False, "Select both files to begin."
        miss = LC.missing_labels(self.cfg, self.schemas[LC.ROLE_DB], self.schemas[LC.ROLE_LIVE])
        if miss[LC.ROLE_DB] or miss[LC.ROLE_LIVE]:
            return False, "A file is missing columns the check needs (see above)."
        return True, "Ready — press Run the check."

    def _refresh(self):
        run = self.running
        for role, fc in self.cards.items():
            fc.b_browse.setEnabled(not run)
            fc.cb_sheet.setEnabled(not run and role in self.schemas and role not in self.reading)
            self._file_status(role)
        self.b_both.setEnabled(not run)
        self.b_out.setEnabled(not run)
        ok, msg = self._ready()
        self.b_run.setEnabled(ok and not run)
        self.b_cancel.setEnabled(run)
        if not run and not (self.result and self.lb_run.text().startswith("Done")):
            self.lb_run.setText(msg)
            set_color(self.lb_run, T.PASS_C if ok else (T.WARN_C if self.reading else T.GREY))
        has = bool(self.report_path) and not run
        self.b_xlsx.setEnabled(has)
        self.b_xlsx2.setEnabled(has)
        self.b_view.setEnabled(bool(self.result) and not run)
        if not self.reading and not run and self.status.text().startswith("Reading"):
            self._set_status("Ready", T.IVORY2)
        self.dot.color = T.WARN_C if (self.reading or run) else T.PASS_C
        self.dot.busy = bool(self.reading or run)
        self.dot.update()

    # ------------------------------------------------------------------------------------------ run
    def run(self):
        ok, msg = self._ready()
        if not ok or self.running:
            QMessageBox.information(self, APP_TITLE, msg)
            return
        self.running = True
        self.cancel_evt.clear()
        self.t0 = time.time()
        self.pbar.busy = True
        self.pbar.set_value(0, instant=True)
        self.lb_pct.setText("0%")
        self.report_path = ""
        for t in self.tiles.values():
            t.set_value(None)
        cfg, out_dir = self.cfg.copy(), self.output_dir
        s, d = dict(self.schemas), dict(self.sheets)
        cancel = self.cancel_evt.is_set

        def work():
            try:
                out = LC.run_and_report(cfg, s[LC.ROLE_DB], d[LC.ROLE_DB], s[LC.ROLE_LIVE], d[LC.ROLE_LIVE], out_dir, True,
                                        lambda p, m: self.bridge.msg.emit(("progress", p, m)), cancel)
                self.bridge.msg.emit(("run", out, None))
            except BaseException as e:                       # noqa
                self.bridge.msg.emit(("run", None, e))

        self._set_status("Checking …", T.WARN_C)
        self._thread(work)
        self._refresh()

    def cancel(self):
        self.cancel_evt.set()
        self.lb_run.setText("Cancelling …")
        set_color(self.lb_run, T.WARN_C)

    def _run_done(self, out, err):
        self.running = False
        self.pbar.busy = False
        if err is not None:
            self.pbar.set_value(0)
            self.lb_pct.setText("")
            if isinstance(err, Cancelled):
                self.lb_run.setText("Cancelled — nothing was saved.")
                set_color(self.lb_run, T.WARN_C)
            else:
                self.lb_run.setText("Stopped — see the message.")
                set_color(self.lb_run, T.FAIL_C)
                QMessageBox.critical(self, APP_TITLE, str(err))
            self._set_status("Ready", T.IVORY2)
            self._refresh()
            return
        res, path = out
        self.result, self.report_path = res, path
        self.pbar.set_value(100)
        self.lb_pct.setText("100%")
        secs = time.time() - self.t0
        o, o2 = res.overall, res.overall2
        vals = {"rows": len(res.rows), "p1": o[LC.O_PASS], "f1": o[LC.O_FAIL], "nf": o[LC.O_NOT_FOUND],
                "cv": o[LC.O_UNVERIFIED], "p2": o2[LC.O_PASS], "f2": o2[LC.O_FAIL], "x": res.cross[(LC.O_FAIL, LC.O_PASS)],
                "b": res.cross[(LC.O_FAIL, LC.O_FAIL)]}
        for i, (k, val) in enumerate(vals.items()):
            show = res.l2_names or k in ("rows", "p1", "f1", "nf", "cv")
            QTimer.singleShot(90 * i, lambda k=k, val=val, show=show: self.tiles[k].set_value(val if show else None))
        per = "    ".join(f"{n}: {c[LC.PASS]:,} pass / {c[LC.FAIL]:,} fail" for n, c in res.per_check.items())
        self.lb_sum.setText(f"{per}\n{res.links_found:,} of {res.links_db:,} database links were found in the Live Report."
                            + ("\n" + "\n".join(res.notes) if res.notes else "") + f"\nSaved: {path}")
        self.lb_run.setText(f"Done in {secs:,.0f} s.  The result is saved.")
        set_color(self.lb_run, T.PASS_C)
        self._set_status(f"Result saved: {path}", T.IVORY2)
        self._make_cols([c.name for c in res.checks], [L2_SHORT.get(n, n) for n in res.l2_names])
        l1 = (f"<b>Layer 1</b>&nbsp;&nbsp; <span style='color:{T.PASS_C}'>{o[LC.O_PASS]:,} PASS</span> &nbsp;·&nbsp; "
              f"<span style='color:{T.FAIL_C}'>{o[LC.O_FAIL]:,} FAIL</span> &nbsp;·&nbsp; "
              f"<span style='color:{T.WARN_C}'>{o[LC.O_NOT_FOUND]:,} not found &nbsp;·&nbsp; "
              f"{o[LC.O_UNVERIFIED]:,} cannot verify</span> &nbsp;&nbsp;<span style='color:{T.GREY}'>({len(res.rows):,} rows)</span>")
        l2 = (f"<b>Layer 2</b>&nbsp;&nbsp; <span style='color:{T.PASS_C}'>{o2[LC.O_PASS]:,} PASS</span> &nbsp;·&nbsp; "
              f"<span style='color:{T.FAIL_C}'>{o2[LC.O_FAIL]:,} FAIL</span> &nbsp;&nbsp;<span style='color:{T.GREY}'>"
              f"(Layer 1 FAIL but Layer 2 PASS: {res.cross[(LC.O_FAIL, LC.O_PASS)]:,})</span>") if res.l2_names else ""
        self.lb_res.setTextFormat(Qt.TextFormat.RichText)
        self.lb_res.setText(l1 + ("<br>" + l2 if l2 else ""))
        issues = o[LC.O_FAIL] + o[LC.O_NOT_FOUND] + o[LC.O_UNVERIFIED]
        self.cb_filter.blockSignals(True)
        self.cb_filter.setCurrentText(FILTERS[0] if issues else "All rows")
        self.cb_filter.blockSignals(False)
        self._render()
        self.tabs.set_badge(1, f"{issues:,}" if issues else "✓")
        self.tabs.setFixedSize(self.tabs.sizeHint())
        self._refresh()
        c = self.b_run.mapTo(self.root, self.b_run.rect().center())
        self.confetti.burst(QPointF(c))
        QTimer.singleShot(200, lambda: self.page_check.verticalScrollBar().setValue(self.page_check.verticalScrollBar().maximum()))
        if self.reminders.enabled and not self.puppy.isVisible():
            msg = (f"Woof! The check is finished — {len(res.rows):,} rows in {secs:,.0f} s. "
                   + ("Everything passed! 🎉" if not issues else f"{issues:,} rows need a look. You've got this 🐾"))
            QTimer.singleShot(900, lambda: self._puppy("done", TITLES["done"], msg))

    # ------------------------------------------------------------------------------------------ results
    def _make_cols(self, names1, names2):
        self.cols = ["DB row", "Link", "Near End", "Far End", "Found in", "NE is"] + list(names1) + ["Layer 1"] + \
                    list(names2) + (["Layer 2"] if names2 else [])
        self.col_w = [76, 160, 100, 100, 100, 70] + [170] * len(names1) + [110] + [110] * len(names2) + ([110] if names2 else [])
        self.bold = {6 + len(names1)} | ({len(self.cols) - 1} if names2 else set())
        self.model.set(self.cols, [], bold_cols=self.bold)
        for i, w in enumerate(self.col_w):
            self.table.setColumnWidth(i, w)

    def _render_later(self):
        self._render_job.start(220)

    def _keep(self, rr) -> bool:
        f = self.cb_filter.currentText()
        o1, o2 = rr.overall, rr.overall2
        return {"All rows": True, "Everything that is not PASS": not (o1 == LC.O_PASS and o2 in (LC.O_PASS, "")),
                "Layer 1 FAIL": o1 == LC.O_FAIL, "Layer 1 PASS": o1 == LC.O_PASS, "Link not found": o1 == LC.O_NOT_FOUND,
                "Cannot verify": o1 == LC.O_UNVERIFIED, "Layer 2 FAIL": o2 == LC.O_FAIL, "Layer 2 PASS": o2 == LC.O_PASS,
                "Layer 1 FAIL but Layer 2 PASS": o1 == LC.O_FAIL and o2 == LC.O_PASS,
                "FAIL in both layers": o1 == LC.O_FAIL and o2 == LC.O_FAIL}.get(f, True)

    def _render(self):
        res = self.result
        if not res:
            return
        q = self.e_search.text().strip().casefold()
        rows, keys, idx = [], [], []
        for i, rr in enumerate(res.rows):
            if not self._keep(rr) or (q and q not in f"{rr.name} {rr.ne} {rr.fe}".casefold()):
                continue
            c1 = ["PASS" if c.verdict == LC.PASS else (c.message.replace("FAIL - correct is ", "FAIL → ") if c.verdict else "")
                  for c in rr.cells]
            c2 = [c.verdict for c in rr.cells2]
            found = f"{res.letter(LC.ROLE_LIVE, rr.found_in)} ({rr.found_in})" if rr.found_in else ""
            rows.append([rr.db_row, rr.name, rr.ne, rr.fe, found, rr.side] + c1 + [rr.overall] + c2
                        + ([rr.overall2] if res.l2_names else []))
            keys.append(rr.overall)
            idx.append(i)
        self.rows_shown = idx
        self.model.set(self.cols, rows, keys, bold_cols=self.bold)
        for i, w in enumerate(self.col_w):
            self.table.setColumnWidth(i, w)
        self.lb_count.setText(f"{len(rows):,} row(s)")
        self.dmodel.set(self.dmodel.headers, [])
        self.lb_det.setText("Select a row above to see the database value next to the Live Report value.")
        set_color(self.lb_det, T.GREY)

    def _detail(self):
        sel = self.table.selectionModel().selectedRows()
        if not sel or not self.result:
            return
        res = self.result
        rr = res.rows[self.rows_shown[sel[0].row()]]

        def colname(lbl):
            if not lbl:
                return ""
            let = res.letter(LC.ROLE_LIVE, lbl)
            return f"{let} - {lbl}" if let else lbl

        rows, seps = [], []

        def add(name, c):
            rows.append([name, "" if c.db_raw is None else c.db_raw, "" if c.live_raw is None else c.live_raw,
                         colname(c.live_label), c.message])
        seps.append(len(rows))
        rows.append(["Layer 1", "", "", "", rr.overall])
        for chk, c in zip(res.checks, rr.cells):
            add(chk.name, c)
        if res.l2_names:
            seps.append(len(rows))
            rows.append(["Layer 2", "", "", "", rr.overall2])
            for name, c in zip(res.l2_names, rr.cells2):
                add(name, c)
        self.dmodel.set(self.dmodel.headers, rows, sep_rows=seps)
        bits = [f"Database row {rr.db_row}", f"link {rr.name}"]
        if rr.found_in:
            bits.append(f"found in Live column {res.letter(LC.ROLE_LIVE, rr.found_in)} ({rr.found_in}), Live row(s) "
                        f"{', '.join(map(str, rr.live_rows[:8]))}{' …' if len(rr.live_rows) > 8 else ''}")
            bits.append(f"Near End {rr.ne} is the {rr.side} side")
        self.lb_det.setText("    |    ".join(bits) + (f"\nNote: {rr.remark}" if rr.remark else ""))
        set_color(self.lb_det, T.WARN_C if rr.remark else T.IVORY2)

    # ------------------------------------------------------------------------------------------ close
    def closeEvent(self, e):
        if self.running and QMessageBox.question(self, APP_TITLE, "The check is still running. Stop it and close?") \
                != QMessageBox.StandardButton.Yes:
            e.ignore()
            return
        self.cancel_evt.set()
        e.accept()


# ---------------------------------------------------------------------------------------------- helpers
def app_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(s, s)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        paint_emblem(p, QRectF(0.5, 0.5, s - 1, s - 1), 0.6)
        p.end()
        ic.addPixmap(pm)
    return ic


def dark_title_bar(w: QWidget):
    """Windows 10/11: dark caption with the app's black and a maroon border."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        hwnd = int(w.winId())
        dwm = ctypes.windll.dwmapi
        one = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(one), ctypes.sizeof(one))
        cap = ctypes.c_int(0x00110C0A)            # COLORREF 0x00BBGGRR -> #0A0C11
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap), ctypes.sizeof(cap))
        brd = ctypes.c_int(0x00311F7D)            # #7D1F31 maroon
        dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(brd), ctypes.sizeof(brd))
        txt = ctypes.c_int(0x00E6EFF4)            # ivory
        dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(txt), ctypes.sizeof(txt))
    except Exception:
        pass


def _excepthook(exc, val, tb):
    traceback.print_exception(exc, val, tb)
    try:
        QMessageBox.critical(None, APP_TITLE, f"Unexpected error:\n{val}")
    except Exception:
        pass


def create_app(argv=None):
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MW.LiveReportCheck.2")
        except Exception:
            pass
    app = QApplication.instance() or QApplication(argv or sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName(APP_TITLE)
    T.init_fonts(Path(paths.BUNDLE_DIR) / "assets" / "fonts")
    app.setFont(T.font(10))
    app.setStyleSheet(T.stylesheet())
    app.setWindowIcon(app_icon())
    return app


def main():
    sys.excepthook = _excepthook
    app = create_app()
    win = MainWindow()

    def reveal():
        win.setWindowOpacity(0.0)
        win.show()
        win.raise_()
        win.activateWindow()
        a = QVariantAnimation(win, duration=600, startValue=0.0, endValue=1.0)
        a.valueChanged.connect(lambda v: win.setWindowOpacity(float(v)))
        a.start()
        win._show_anim = a
        win.entrance()
        QTimer.singleShot(1800, win.say_hello)

    if os.environ.get("MWLC_NO_SPLASH"):
        reveal()
    else:
        sp = Splash()
        sp.finished.connect(reveal)
        sp.show()
        app._splash = sp
    sys.exit(app.exec())
