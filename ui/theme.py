"""Colours, fonts and the style sheet: black, graphite greys, ivory, royal blue and maroon."""
from pathlib import Path

from PyQt6.QtGui import QColor, QFont, QFontDatabase

# ---------------------------------------------------------------------------------------------- palette
INK = "#06070A"        # deepest black
BG0 = "#0A0C11"        # window
BG1 = "#10131A"
CARD = "#141821"       # cards
CARD2 = "#1A1F2A"      # raised parts
FIELD = "#0F1219"      # inputs
LINE = "#262C38"       # borders
LINE2 = "#343B4A"
GREY = "#8C94A3"       # muted text
GREY2 = "#5D6573"
IVORY = "#F4EFE6"      # off-white text
IVORY2 = "#D8D1C4"
ROYAL = "#2F56D9"      # royal blue
ROYAL_L = "#5E82FF"
ROYAL_D = "#1B3699"
MAROON = "#7D1F31"     # maroon
MAROON_L = "#B0435A"
MAROON_D = "#4A1120"
GOLD = "#D9B776"       # tiny accents only (sun, stars)

PASS_C = "#59C79A"
FAIL_C = "#F06A80"
WARN_C = "#E9B163"
MUTED_C = GREY


def qc(hex_or_color, alpha=None) -> QColor:
    c = QColor(hex_or_color)
    if alpha is not None:
        c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def mix(a, b, t: float) -> QColor:
    a, b = QColor(a), QColor(b)
    t = max(0.0, min(1.0, t))
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t), int(a.alpha() + (b.alpha() - a.alpha()) * t))


# ---------------------------------------------------------------------------------------------- fonts
UI_FAMILY = "Segoe UI"
DISPLAY_FAMILY = "Segoe UI"
TITLE_FAMILY = "Segoe UI"
ARABIC_FAMILY = "Times New Roman"
HAS_AMIRI = False


def _first(cands, have):
    for c in cands:
        if c in have:
            return c
    return None


def init_fonts(assets_dir: Path = None):
    """Loads any fonts shipped in assets/fonts (e.g. Amiri) and picks the best installed families."""
    global UI_FAMILY, DISPLAY_FAMILY, TITLE_FAMILY, ARABIC_FAMILY, HAS_AMIRI
    if assets_dir and assets_dir.exists():
        for f in list(assets_dir.glob("*.ttf")) + list(assets_dir.glob("*.otf")):
            QFontDatabase.addApplicationFont(str(f))
    have = set(QFontDatabase.families())
    UI_FAMILY = _first(["Segoe UI Variable Text", "Segoe UI", "Helvetica Neue", "Arial"], have) or "Arial"
    DISPLAY_FAMILY = _first(["Segoe UI Variable Display", "Segoe UI Semibold", "Segoe UI", "Arial"], have) or UI_FAMILY
    TITLE_FAMILY = _first(["Cinzel Decorative", "Cinzel", "Copperplate Gothic Bold", "Bahnschrift", "Segoe UI Black",
                           "Arial Black"], have) or DISPLAY_FAMILY
    amiri = _first(["Amiri Quran", "Amiri"], have)
    HAS_AMIRI = bool(amiri)
    ARABIC_FAMILY = amiri or _first(["Arabic Typesetting", "Sakkal Majalla", "Traditional Arabic", "Times New Roman",
                                     "Arial"], have) or "Arial"


_FONTS = {}


def font(size: float, weight=QFont.Weight.Normal, family=None, italic=False, spacing=None) -> QFont:
    """Fonts are cached: painting code asks for them every frame."""
    key = (round(size, 2), weight, family or UI_FAMILY, italic, spacing)
    f = _FONTS.get(key)
    if f is not None:
        return f
    f = QFont(family or UI_FAMILY)
    f.setPointSizeF(size)
    f.setWeight(weight)
    f.setItalic(italic)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    if spacing is not None:
        f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, spacing)
    _FONTS[key] = f
    return f


# ---------------------------------------------------------------------------------------------- style sheet
def _arrow_png() -> str:
    """A small chevron for combo boxes (style sheets need an image file)."""
    import tempfile
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QPainter, QPainterPath, QPen, QPixmap
    path = Path(tempfile.gettempdir()) / "mw_live_check_chevron.png"
    pm = QPixmap(24, 24)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(qc(IVORY2), 2.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    pp = QPainterPath()
    pp.moveTo(QPointF(6, 9))
    pp.lineTo(QPointF(12, 15))
    pp.lineTo(QPointF(18, 9))
    p.drawPath(pp)
    p.end()
    pm.save(str(path))
    return path.as_posix()


def stylesheet() -> str:
    arrow = _arrow_png()
    return f"""
    QWidget {{ color: {IVORY}; font-family: "{UI_FAMILY}"; font-size: 10pt; }}
    QToolTip {{ background: {CARD2}; color: {IVORY}; border: 1px solid {LINE2}; padding: 6px 9px; border-radius: 6px; }}
    QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
    QLabel {{ background: transparent; }}

    QScrollBar:vertical {{ background: transparent; width: 11px; margin: 4px 2px 4px 0; }}
    QScrollBar::handle:vertical {{ background: {LINE2}; border-radius: 4px; min-height: 36px; }}
    QScrollBar::handle:vertical:hover {{ background: {ROYAL}; }}
    QScrollBar:horizontal {{ background: transparent; height: 11px; margin: 0 4px 2px 4px; }}
    QScrollBar::handle:horizontal {{ background: {LINE2}; border-radius: 4px; min-width: 36px; }}
    QScrollBar::handle:horizontal:hover {{ background: {ROYAL}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QLineEdit {{ background: {FIELD}; border: 1px solid {LINE}; border-radius: 9px; padding: 7px 11px;
                selection-background-color: {ROYAL}; color: {IVORY}; }}
    QLineEdit:hover {{ border-color: {LINE2}; }}
    QLineEdit:focus {{ border-color: {ROYAL_L}; }}
    QLineEdit[readOnly="true"] {{ color: {IVORY2}; }}

    QComboBox {{ background: {FIELD}; border: 1px solid {LINE}; border-radius: 9px; padding: 6px 30px 6px 11px; color: {IVORY}; }}
    QComboBox:hover {{ border-color: {ROYAL_L}; }}
    QComboBox:disabled {{ color: {GREY2}; border-color: {LINE}; }}
    QComboBox::drop-down {{ border: none; width: 26px; }}
    QComboBox::down-arrow {{ image: url("{arrow}"); width: 14px; height: 14px; margin-right: 10px; }}
    QComboBox QAbstractItemView {{ background: {CARD2}; border: 1px solid {LINE2}; border-radius: 8px; padding: 4px; outline: none;
                                  selection-background-color: {ROYAL}; selection-color: {IVORY}; }}

    QTableView {{ background: {FIELD}; alternate-background-color: #131722; border: 1px solid {LINE}; border-radius: 10px;
                 gridline-color: {LINE}; selection-background-color: rgba(47, 86, 217, 0.45); selection-color: {IVORY}; }}
    QTableView::item {{ padding: 2px 8px; border: none; }}
    QHeaderView {{ background: transparent; }}
    QHeaderView::section {{ background: {CARD2}; color: {IVORY2}; border: none; border-right: 1px solid {LINE};
                           border-bottom: 2px solid {MAROON}; padding: 7px 8px; font-weight: 600; }}
    QHeaderView::section:hover {{ background: #232a38; }}
    QTableCornerButton::section {{ background: {CARD2}; border: none; }}

    QSplitter::handle {{ background: transparent; }}
    QSplitter::handle:vertical {{ height: 12px; image: none; }}

    QMessageBox, QInputDialog {{ background: {CARD}; }}
    QMessageBox QLabel, QInputDialog QLabel {{ color: {IVORY}; }}
    QMessageBox QPushButton, QInputDialog QPushButton {{ background: {ROYAL}; color: {IVORY}; border: none; border-radius: 8px;
                                                        padding: 7px 18px; min-width: 70px; }}
    QMessageBox QPushButton:hover, QInputDialog QPushButton:hover {{ background: {ROYAL_L}; }}
    QMenu {{ background: {CARD2}; border: 1px solid {LINE2}; border-radius: 8px; padding: 5px; }}
    QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {ROYAL}; }}
    """
