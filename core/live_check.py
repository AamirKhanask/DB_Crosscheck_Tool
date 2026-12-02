"""Cross-check a filled customer database against the MW (Microwave Link) Live Report.

Rules (all editable, see config/live_check.yaml):
  1. Link: the database "Unified Link Name" (col O) is searched in Live Report "A-B" (col N); only when it is not found
     there, in "B-A" (col O). Exact name, spaces / upper-lower case ignored. All Live Report rows with that name are the
     link's rows (one row per radio channel; repeated identical rows are one channel).
  2. Side: the Live Report "A-B" value is "<Source site>-<Sink site>". The database Near End (col C) is normally the Source;
     when the Near End site is the Sink site, Source and Sink columns are swapped for that row (mode "site").
  3. Checks: NE TX Frequency (BD) vs Source NE Frequency (AT), FE TX Frequency (BE) vs Sink NE Frequency (AU),
     Frequency Band (BA) vs Sink Frequency (AM), BW (BB) vs the MHz part of Source NE Radio Work Mode (AV).
     Numbers are compared as numbers (567557 = 567557.00).
  4. Several channels of one link: every database row is paired with ONE Live Report channel - the one whose channel
     values (both TX frequencies) match exactly; otherwise the closest channel no other database row of the link uses.
  5. Each value: PASS, or FAIL - correct is <Live Report value>. Nothing is written to either input file.
"""
import copy
import math
import re
import shutil
from collections import Counter, OrderedDict, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import yaml

from .engine import Cancelled, Source, file_sha256
from .models import FileSchema
from .normalize import label_key, to_text
from .reader import SheetData

ROLE_DB, ROLE_LIVE = "Filled DB", "Live Report"
KINDS = ("number", "mhz", "text")
KIND_HELP = {"number": "number (567557 = 567557.00)", "mhz": "MHz part of a text (0E1,56MHz,1024QAM -> 56)",
             "text": "text (spaces / case ignored)"}
ORIENT_MODES = ("site", "source")
PASS, FAIL, NO_LIVE, EMPTY, NOT_FOUND = "PASS", "FAIL", "CANNOT VERIFY", "EMPTY", "NOT FOUND"
FE_MODES = ("opposite", "sink")
L2_NE, L2_FE, L2_PDB, L2_PLIVE = "NE freq (Source or Sink)", "FE freq", "Column P vs Database", "Column P vs Live Report"
O_PASS, O_FAIL, O_NOT_FOUND, O_UNVERIFIED, O_NO_NAME = "PASS", "FAIL", "NOT FOUND", "CANNOT VERIFY", "NO LINK NAME"
BLANK_TOKENS = {"", "/", "-", "--", "n/a", "na", "null", "none", "nan", "#n/a"}     # "no value" in the exports
SOURCE, SINK = "Source", "Sink"


class LiveCheckError(Exception):
    pass


# ================================================================================================ rules
@dataclass
class Check:
    name: str
    db: str                        # database label
    live: str                      # Live Report label used when the Near End is the Source side
    live_swapped: str = ""         # label used when the Near End is the Sink side ("" = always `live`)
    kind: str = "number"
    channel: bool = False          # identifies the radio channel (used to pair channels of one link)
    enabled: bool = True
    tolerance: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        d = {"name": self.name, "db": self.db, "live": self.live, "live_swapped": self.live_swapped, "kind": self.kind,
             "channel": self.channel, "enabled": self.enabled}
        if self.tolerance:
            d["tolerance"] = self.tolerance
        return d

    def live_for(self, side: str) -> str:
        return self.live_swapped if (side == SINK and self.live_swapped.strip()) else self.live


@dataclass
class LiveConfig:
    db_name: str = "Unified Link Name"
    live_names: List[str] = field(default_factory=lambda: ["A-B", "B-A"])
    compare: str = "exact"
    orient_mode: str = "site"
    db_ne: str = "Near End"
    db_fe: str = "Far End"
    live_name: str = "A-B"
    separator: str = "-"
    db_sheet_hint: str = "MW Design Database"
    live_sheet_hint: str = ""
    checks: List[Check] = field(default_factory=list)
    # ---- layer 2 (extra verification)
    l2_enabled: bool = True                       # NE frequency in Source OR Sink, FE frequency in the other side
    l2_ne_freq: str = "NE TX Frequency Channel"   # database BD
    l2_fe_freq: str = "FE TX Frequency Channel"   # database BE
    l2_live_source: str = "Source NE Frequency (MHz)"   # Live AT
    l2_live_sink: str = "Sink NE Frequency (MHz)"       # Live AU
    l2_fe_mode: str = "opposite"                  # opposite = the other column of the Live row where the NE frequency was found
                                                  # sink     = always the Sink column of the link
    p_enabled: bool = True                        # column P  "LINK_FREQ-FREQ_BW"
    p_column: str = "Mobily Link ID"              # database P
    p_db_bw: str = "BW (MHz)"                     # database BB
    p_live_bw: str = "Source NE Radio Work Mode"  # Live AV (MHz part)

    def to_dict(self) -> Dict[str, Any]:
        return {"sheet_hints": {"db": self.db_sheet_hint, "live": self.live_sheet_hint},
                "link": {"db_name": self.db_name, "live_names": list(self.live_names), "compare": self.compare},
                "orientation": {"mode": self.orient_mode, "db_ne": self.db_ne, "db_fe": self.db_fe,
                                "live_name": self.live_name, "separator": self.separator},
                "checks": [c.to_dict() for c in self.checks],
                "layer2": {"enabled": self.l2_enabled, "ne_freq": self.l2_ne_freq, "fe_freq": self.l2_fe_freq,
                           "live_source": self.l2_live_source, "live_sink": self.l2_live_sink, "fe_mode": self.l2_fe_mode,
                           "p_enabled": self.p_enabled, "p_column": self.p_column, "p_db_bw": self.p_db_bw,
                           "p_live_bw": self.p_live_bw}}

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "LiveConfig":
        h, ln, o = d.get("sheet_hints") or {}, d.get("link") or {}, d.get("orientation") or {}
        cfg = LiveConfig(db_name=str(ln.get("db_name", "Unified Link Name") or ""),
                         live_names=[str(x) for x in (ln.get("live_names") or []) if str(x).strip()],
                         compare=str(ln.get("compare", "exact") or "exact"),
                         orient_mode=str(o.get("mode", "site") or "site"), db_ne=str(o.get("db_ne", "") or ""),
                         db_fe=str(o.get("db_fe", "") or ""), live_name=str(o.get("live_name", "") or ""),
                         separator=str(o.get("separator", "-") if o.get("separator") is not None else "-"),
                         db_sheet_hint=str(h.get("db", "") or ""), live_sheet_hint=str(h.get("live", "") or ""))
        for c in d.get("checks") or []:
            cfg.checks.append(Check(name=str(c.get("name", "")), db=str(c.get("db", "") or ""), live=str(c.get("live", "") or ""),
                                    live_swapped=str(c.get("live_swapped", "") or ""), kind=str(c.get("kind", "number")),
                                    channel=bool(c.get("channel", False)), enabled=bool(c.get("enabled", True)),
                                    tolerance=float(c.get("tolerance", 0) or 0)))
        l2 = d.get("layer2")
        if isinstance(l2, dict):                     # (older rule files have no layer 2 -> the defaults above are used)
            dft = LiveConfig()
            g = lambda k, attr: str(l2.get(k, getattr(dft, attr)) or "")
            cfg.l2_enabled = bool(l2.get("enabled", True))
            cfg.l2_ne_freq, cfg.l2_fe_freq = g("ne_freq", "l2_ne_freq"), g("fe_freq", "l2_fe_freq")
            cfg.l2_live_source, cfg.l2_live_sink = g("live_source", "l2_live_source"), g("live_sink", "l2_live_sink")
            cfg.l2_fe_mode = g("fe_mode", "l2_fe_mode") or "opposite"
            cfg.p_enabled = bool(l2.get("p_enabled", True))
            cfg.p_column, cfg.p_db_bw, cfg.p_live_bw = g("p_column", "p_column"), g("p_db_bw", "p_db_bw"), g("p_live_bw", "p_live_bw")
        return cfg

    def copy(self) -> "LiveConfig":
        return copy.deepcopy(self)

    def active(self) -> List[Check]:
        return [c for c in self.checks if c.enabled]

    def problems(self) -> List[str]:
        out: List[str] = []
        if not self.db_name.strip():
            out.append("Choose the database column that holds the link name.")
        if not self.live_names:
            out.append("Choose at least one Live Report column to search the link name in.")
        if self.compare not in ("exact",):
            out.append(f"Unknown name compare '{self.compare}'.")
        if self.orient_mode not in ORIENT_MODES:
            out.append(f"Unknown side mode '{self.orient_mode}'.")
        if self.orient_mode == "site":
            if not self.db_ne.strip() or not self.live_name.strip():
                out.append("Side by site id: choose the database Near End column and the Live Report 'A-B' column.")
            if not self.separator:
                out.append("Side by site id: the separator between the two site ids is empty.")
        seen = set()
        for c in self.checks:
            if not c.name.strip():
                out.append("A check has no name.")
            elif c.name.strip().casefold() in seen:
                out.append(f"Check name '{c.name}' is used twice.")
            seen.add(c.name.strip().casefold())
            if c.enabled and (not c.db.strip() or not c.live.strip()):
                out.append(f"Check '{c.name}': choose the database column and the Live Report column.")
            if c.kind not in KINDS:
                out.append(f"Check '{c.name}': 'compare as' must be one of {', '.join(KINDS)}.")
            if c.tolerance < 0:
                out.append(f"Check '{c.name}': tolerance cannot be negative.")
        if not self.active():
            out.append("No check is switched on.")
        if self.l2_enabled:
            if not all(x.strip() for x in (self.l2_ne_freq, self.l2_fe_freq, self.l2_live_source, self.l2_live_sink)):
                out.append("Layer 2: choose the NE / FE frequency columns and the Live Report Source / Sink frequency columns.")
            if self.l2_fe_mode not in FE_MODES:
                out.append(f"Layer 2: unknown FE mode '{self.l2_fe_mode}'.")
        if self.p_enabled:
            if not all(x.strip() for x in (self.p_column, self.l2_ne_freq, self.l2_fe_freq, self.l2_live_source, self.l2_live_sink)):
                out.append("Column P check: choose column P and the frequency columns.")
        return out

    def l2_names(self) -> List[str]:
        return ([L2_NE, L2_FE] if self.l2_enabled else []) + ([L2_PDB, L2_PLIVE] if self.p_enabled else [])

    def labels(self) -> Dict[str, List[str]]:
        """Labels each file must contain for these rules."""
        db = [self.db_name] + [c.db for c in self.active()]
        live = list(self.live_names) + [c.live for c in self.active()] + [c.live_swapped for c in self.active()]
        if self.orient_mode == "site":
            db.append(self.db_ne)
            live.append(self.live_name)
        if self.db_fe:
            db.append(self.db_fe)
        if self.l2_enabled or self.p_enabled:
            db += [self.l2_ne_freq, self.l2_fe_freq]
            live += [self.l2_live_source, self.l2_live_sink]
        if self.p_enabled:
            db += [self.p_column, self.p_db_bw]
            live.append(self.p_live_bw)
        return {ROLE_DB: sorted({x for x in db if x and x.strip()}), ROLE_LIVE: sorted({x for x in live if x and x.strip()})}


def load_config(default_path: Path, user_path: Optional[Path] = None) -> Tuple[LiveConfig, bool]:
    """(config, is_user_version). An unreadable user file falls back to the shipped one."""
    if user_path is not None and Path(user_path).exists():
        try:
            d = yaml.safe_load(Path(user_path).read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("link"), dict) and isinstance(d.get("checks"), list):
                return LiveConfig.from_dict(d), True
        except Exception:
            pass
    try:
        d = yaml.safe_load(Path(default_path).read_text(encoding="utf-8")) or {}
        return LiveConfig.from_dict(d), False
    except Exception as e:
        raise LiveCheckError(f"Cannot read the Live Report rules ({default_path}): {e}")


def _backup(user_path: Path, history_dir: Optional[Path]):
    if user_path.exists() and history_dir is not None:
        Path(history_dir).mkdir(parents=True, exist_ok=True)
        shutil.copy2(user_path, Path(history_dir) / f"live_check_user_{datetime.now():%Y%m%d_%H%M%S_%f}.yaml")


def save_user_config(cfg: LiveConfig, user_path: Path, history_dir: Optional[Path] = None):
    user_path = Path(user_path)
    _backup(user_path, history_dir)
    user_path.parent.mkdir(parents=True, exist_ok=True)
    user_path.write_text(yaml.safe_dump(cfg.to_dict(), sort_keys=False, allow_unicode=True), encoding="utf-8")


def reset_user_config(user_path: Path, history_dir: Optional[Path] = None):
    user_path = Path(user_path)
    if user_path.exists():
        _backup(user_path, history_dir)
        user_path.unlink()


# ================================================================================================ values
_MHZ = re.compile(r"(\d+(?:\.\d+)?)\s*MHz", re.I)
_THOUSANDS = re.compile(r"^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$")


def name_key(v: Any) -> str:
    return re.sub(r"\s+", "", to_text(v)).casefold()


def is_blank(v: Any) -> bool:
    return v is None or (isinstance(v, str) and v.strip().casefold() in BLANK_TOKENS)


def parse_number(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else float(v)
    s = str(v).strip()
    if _THOUSANDS.match(s):
        s = s.replace(",", "")
    try:
        n = float(s)
    except ValueError:
        return None
    return None if (math.isnan(n) or math.isinf(n)) else n


def canon(kind: str, v: Any):
    """Comparable form of a cell: a float for number/mhz, folded text for text; None = no usable value.
    Returns (canonical, problem) - problem is set when a value is present but cannot be read as the kind."""
    if is_blank(v):
        return None, ""
    if kind == "text":
        return re.sub(r"\s+", " ", to_text(v)).strip().casefold(), ""
    if kind == "mhz":
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return round(float(v), 6), ""
        m = _MHZ.search(str(v))
        if m:
            return round(float(m.group(1)), 6), ""
        n = parse_number(v)
        return (round(n, 6), "") if n is not None else (None, f"no MHz value in '{to_text(v)}'")
    n = parse_number(v)
    return (round(n, 6), "") if n is not None else (None, f"'{to_text(v)}' is not a number")


def show(kind: str, c) -> str:
    if c is None:
        return ""
    if kind == "text":
        return str(c)
    return format(c, ".10g")


def same(chk: Check, a, b) -> bool:
    if a is None or b is None:
        return False
    if chk.kind == "text":
        return a == b
    return math.isclose(a, b, rel_tol=0.0, abs_tol=max(chk.tolerance, 1e-6))


# ================================================================================================ result model
@dataclass
class Cell:
    db_raw: Any
    live_raw: Any
    live_label: str               # the Live Report column actually used for this row
    verdict: str                  # PASS | FAIL | CANNOT VERIFY | EMPTY
    message: str                  # "PASS" or "FAIL - correct is 56" ...
    correct: str = ""


@dataclass
class RowResult:
    db_row: int
    name: str
    ne: str
    fe: str
    found_in: str = ""             # Live Report label where the name was found
    live_rows: List[int] = field(default_factory=list)       # rows of the paired channel
    side: str = ""                 # Source | Sink  (side of the Live Report the Near End is on)
    cells: List[Cell] = field(default_factory=list)
    overall: str = ""
    remark: str = ""
    cells2: List[Cell] = field(default_factory=list)          # layer 2 (same order as LiveResult.l2_names)
    overall2: str = ""


@dataclass
class LiveOnly:
    name: str
    live_rows: List[int]
    values: List[Tuple[str, Any]]  # (label, raw)
    reason: str


@dataclass
class LiveResult:
    rows: List[RowResult] = field(default_factory=list)
    checks: List[Check] = field(default_factory=list)
    live_only: List[LiveOnly] = field(default_factory=list)
    overall: Counter = field(default_factory=Counter)
    per_check: Dict[str, Counter] = field(default_factory=dict)
    top_fail: Dict[str, Counter] = field(default_factory=dict)     # check -> Counter((db, correct))
    found_by: Counter = field(default_factory=Counter)
    links_db: int = 0
    links_found: int = 0
    live_links_not_in_db: int = 0
    notes: List[str] = field(default_factory=list)
    cfg: Optional[LiveConfig] = None
    db_path: str = ""
    live_path: str = ""
    db_sheet: str = ""
    live_sheet: str = ""
    letters: Dict[Tuple[str, str], str] = field(default_factory=dict)   # (role, label) -> column letter
    started: str = ""
    l2_names: List[str] = field(default_factory=list)
    overall2: Counter = field(default_factory=Counter)
    per_check2: Dict[str, Counter] = field(default_factory=dict)
    cross: Counter = field(default_factory=Counter)                   # (layer-1 overall, layer-2 overall) -> rows

    def fails(self) -> int:
        return self.overall[O_FAIL]

    def summary(self) -> str:
        c = self.overall
        bits = [f"{c[O_PASS]:,} PASS", f"{c[O_FAIL]:,} FAIL", f"{c[O_NOT_FOUND]:,} link not found"]
        if c[O_UNVERIFIED]:
            bits.append(f"{c[O_UNVERIFIED]:,} cannot verify")
        if c[O_NO_NAME]:
            bits.append(f"{c[O_NO_NAME]:,} without link name")
        return f"{len(self.rows):,} database rows  |  " + "  |  ".join(bits)

    def summary2(self) -> str:
        if not self.l2_names:
            return ""
        c = self.overall2
        bits = [f"{c[O_PASS]:,} PASS", f"{c[O_FAIL]:,} FAIL", f"{c[O_NOT_FOUND]:,} link not found"]
        if c[O_UNVERIFIED]:
            bits.append(f"{c[O_UNVERIFIED]:,} cannot verify")
        return "Layer 2:  " + "  |  ".join(bits) + f"   (layer 1 FAIL but layer 2 PASS: {self.cross[(O_FAIL, O_PASS)]:,})"

    def letter(self, role: str, label: str) -> str:
        return self.letters.get((role, label), "")


def missing_labels(cfg: LiveConfig, db_schema: FileSchema, live_schema: FileSchema) -> Dict[str, List[str]]:
    have = {ROLE_DB: {label_key(c.label_id) for c in db_schema.columns},
            ROLE_LIVE: {label_key(c.label_id) for c in live_schema.columns}}
    need = cfg.labels()
    return {r: [l for l in need[r] if label_key(l) not in have[r]] for r in (ROLE_DB, ROLE_LIVE)}


# ================================================================================================ comparison
class _Channel:
    """Distinct radio channel of a link in the Live Report (identical rows collapse into one channel)."""
    __slots__ = ("rows", "first", "used")

    def __init__(self, r: int):
        self.rows, self.first, self.used = [r], r, False


def compare(cfg: LiveConfig, db_schema: FileSchema, db_sd: SheetData, live_schema: FileSchema, live_sd: SheetData,
            progress: Callable[[float, str], None] = lambda p, m: None,
            cancel: Callable[[], bool] = lambda: False) -> LiveResult:
    probs = cfg.problems()
    if probs:
        raise LiveCheckError("The comparison rules are not complete:\n- " + "\n- ".join(probs))
    miss = missing_labels(cfg, db_schema, live_schema)
    if miss[ROLE_DB] or miss[ROLE_LIVE]:
        lines = ([f"Customer database: {'; '.join(miss[ROLE_DB])}"] if miss[ROLE_DB] else []) + \
                ([f"Live Report: {'; '.join(miss[ROLE_LIVE])}"] if miss[ROLE_LIVE] else [])
        raise LiveCheckError("These columns were not found:\n- " + "\n- ".join(lines) + "\n\nFix the column names in the Logic tab, "
                             "or correct the header rows with 'View labels...'.")
    db, live = Source(db_schema, db_sd), Source(live_schema, live_sd)

    def need(src: Source, role: str, label: str) -> int:
        c = src.col(label)
        if c is None:
            raise LiveCheckError(f"{'Customer database' if role == ROLE_DB else 'Live Report'}: column '{label}' is missing or "
                                 "appears twice - choose it again in the Logic tab.")
        return c

    checks = cfg.active()
    c_name = need(db, ROLE_DB, cfg.db_name)
    c_ne = need(db, ROLE_DB, cfg.db_ne) if cfg.db_ne else None
    c_fe = need(db, ROLE_DB, cfg.db_fe) if cfg.db_fe else None
    c_lnames = [need(live, ROLE_LIVE, l) for l in cfg.live_names]
    c_lorient = need(live, ROLE_LIVE, cfg.live_name) if cfg.orient_mode == "site" else None
    c_db = [need(db, ROLE_DB, c.db) for c in checks]
    c_live = {(i, side): need(live, ROLE_LIVE, c.live_for(side)) for i, c in enumerate(checks) for side in (SOURCE, SINK)}
    res = LiveResult(checks=[Check(**c.__dict__) for c in checks], cfg=cfg.copy(), db_path=db_schema.path, live_path=live_schema.path,
                     db_sheet=db_schema.sheet, live_sheet=live_schema.sheet, started=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    for role, sch in ((ROLE_DB, db_schema), (ROLE_LIVE, live_schema)):
        for col in sch.columns:
            res.letters[(role, col.label_id)] = col.letter
    res.per_check = {c.name: Counter() for c in checks}
    res.top_fail = {c.name: Counter() for c in checks}
    res.l2_names = cfg.l2_names()
    res.per_check2 = {n: Counter() for n in res.l2_names}
    use2 = bool(res.l2_names)
    if use2:
        c2_ne, c2_fe = need(db, ROLE_DB, cfg.l2_ne_freq), need(db, ROLE_DB, cfg.l2_fe_freq)
        c2_src, c2_snk = need(live, ROLE_LIVE, cfg.l2_live_source), need(live, ROLE_LIVE, cfg.l2_live_sink)
    if cfg.p_enabled:
        c_p, c_pbw, c_plbw = need(db, ROLE_DB, cfg.p_column), need(db, ROLE_DB, cfg.p_db_bw), need(live, ROLE_LIVE, cfg.p_live_bw)

    def colname(role: str, label: str) -> str:
        let = res.letters.get((role, label), "")
        return f"{let} \u00b7 {label}" if let else label

    def fnum(v):
        return canon("number", v)[0]

    NUM = Check("n", "", "", kind="number")

    def layer2(r: int, hits: List[int], pref: List[int]) -> List[Cell]:
        """Extra verification of one database row against the rows of ITS link only (hits)."""
        cells: List[Cell] = []
        order = list(pref) + [h for h in hits if h not in pref]          # the layer-1 channel first
        side_lab = {SOURCE: cfg.l2_live_source, SINK: cfg.l2_live_sink}
        side_col = {SOURCE: c2_src, SINK: c2_snk} if use2 else {}

        def pairs_text() -> str:
            seen = []
            for h in order:
                t = f"{show('number', fnum(live.value(h, c2_src))) or '-'}/{show('number', fnum(live.value(h, c2_snk))) or '-'}"
                if t not in seen:
                    seen.append(t)
            return ", ".join(seen[:6]) + (" ..." if len(seen) > 6 else "")

        ne_raw, fe_raw = db.value(r, c2_ne), db.value(r, c2_fe)
        ne_c, fe_c = fnum(ne_raw), fnum(fe_raw)
        ne_hits = [(h, sd) for h in order for sd in (SOURCE, SINK) if ne_c is not None and same(NUM, ne_c, fnum(live.value(h, side_col[sd])))]
        if cfg.l2_enabled:
            # ---- NE frequency: in Source OR Sink of this link
            if not hits:
                cells.append(Cell(ne_raw, None, "", NOT_FOUND, "NOT FOUND - link not in the Live Report"))
            elif ne_c is None:
                cells.append(Cell(ne_raw, None, "", FAIL, "FAIL - NE frequency empty in the database"))
            elif ne_hits:
                h, sd = ne_hits[0]
                cells.append(Cell(ne_raw, live.value(h, side_col[sd]), side_lab[sd], PASS,
                                  f"PASS - found in {colname(ROLE_LIVE, side_lab[sd])} ({sd}), Live row {h}"))
            else:
                cells.append(Cell(ne_raw, None, "", FAIL, f"FAIL - not in {colname(ROLE_LIVE, cfg.l2_live_source)} or "
                                  f"{colname(ROLE_LIVE, cfg.l2_live_sink)} of this link (Source/Sink there: {pairs_text()})"))
            # ---- FE frequency: the other column of the NE row (or the Sink column)
            if not hits:
                cells.append(Cell(fe_raw, None, "", NOT_FOUND, "NOT FOUND - link not in the Live Report"))
            elif fe_c is None:
                cells.append(Cell(fe_raw, None, "", FAIL, "FAIL - FE frequency empty in the database"))
            elif cfg.l2_fe_mode == "opposite" and ne_hits:
                hit = None
                for h, sd in ne_hits:
                    od = SINK if sd == SOURCE else SOURCE
                    if same(NUM, fe_c, fnum(live.value(h, side_col[od]))):
                        hit = (h, od)
                        break
                if hit:
                    h, od = hit
                    cells.append(Cell(fe_raw, live.value(h, side_col[od]), side_lab[od], PASS,
                                      f"PASS - found in {colname(ROLE_LIVE, side_lab[od])} ({od}), Live row {h} (same row as the NE frequency)"))
                else:
                    h, sd = ne_hits[0]
                    od = SINK if sd == SOURCE else SOURCE
                    v = live.value(h, side_col[od])
                    cv = fnum(v)
                    if cv is None:
                        cells.append(Cell(fe_raw, v, side_lab[od], NO_LIVE, f"CANNOT VERIFY - {colname(ROLE_LIVE, side_lab[od])} of Live row {h} is empty"))
                    else:
                        cells.append(Cell(fe_raw, v, side_lab[od], FAIL, f"FAIL - correct is {show('number', cv)} "
                                          f"({colname(ROLE_LIVE, side_lab[od])}, Live row {h} where the NE frequency was found)", show('number', cv)))
            else:
                hs = [h for h in order if same(NUM, fe_c, fnum(live.value(h, c2_snk)))]
                if hs:
                    cells.append(Cell(fe_raw, live.value(hs[0], c2_snk), cfg.l2_live_sink, PASS,
                                      f"PASS - found in {colname(ROLE_LIVE, cfg.l2_live_sink)} (Sink), Live row {hs[0]}"))
                else:
                    sinks = list(dict.fromkeys(show('number', fnum(live.value(h, c2_snk))) for h in order))
                    cells.append(Cell(fe_raw, None, cfg.l2_live_sink, FAIL, f"FAIL - not in {colname(ROLE_LIVE, cfg.l2_live_sink)} of this link "
                                      f"(Sink there: {', '.join(x for x in sinks[:6] if x) or 'empty'})"))
        if cfg.p_enabled:
            p_raw = db.value(r, c_p)
            pt = to_text(p_raw).strip()
            parts = pt.rsplit("_", 2) if pt else []
            dbs = f"{to_text(db.value(r, c_name))} | {show('number', ne_c)}/{show('number', fe_c)} | {show('number', canon('mhz', db.value(r, c_pbw))[0])}"
            if not pt:
                cells += [Cell(p_raw, dbs, "", EMPTY, "EMPTY - column P is empty"),
                          Cell(p_raw, None, "", NOT_FOUND if not hits else NO_LIVE,
                               "NOT FOUND - link not in the Live Report" if not hits else "CANNOT VERIFY - column P is empty")]
                return cells
            if len(parts) != 3 or "-" not in parts[1]:
                msg = "FAIL - column P is not in the form LINK_FREQ-FREQ_BW"
                cells += [Cell(p_raw, dbs, "", FAIL, msg),
                          Cell(p_raw, None, "", NOT_FOUND if not hits else NO_LIVE,
                               "NOT FOUND - link not in the Live Report" if not hits else "CANNOT VERIFY - column P cannot be read")]
                return cells
            p_name, fr, p_bw = parts
            f1, _, f2 = fr.partition("-")
            pf = [fnum(f1), fnum(f2)]
            pbw = canon("mhz", p_bw)[0]
            has_f = None not in pf
            # ---- P vs the database row itself (P holds the two frequencies low-high, not per site)
            diffs = []
            if name_key(p_name) != name_key(db.value(r, c_name)):
                diffs.append(f"link '{p_name}' but {colname(ROLE_DB, cfg.db_name)} is '{to_text(db.value(r, c_name))}'")
            dpair = sorted(x for x in (ne_c, fe_c) if x is not None)
            if not has_f and not dpair:
                pdb = Cell(p_raw, dbs, "", EMPTY, "EMPTY - no frequencies in column P or the database")
            else:
                if not has_f or len(dpair) != 2 or not all(same(NUM, a, b) for a, b in zip(sorted(pf) if has_f else [], dpair)):
                    diffs.append(f"frequencies {fr or '-'} but {colname(ROLE_DB, cfg.l2_ne_freq).split(' ')[0]}/"
                                 f"{colname(ROLE_DB, cfg.l2_fe_freq).split(' ')[0]} are {show('number', ne_c) or '-'}/{show('number', fe_c) or '-'}")
                dbw = canon("mhz", db.value(r, c_pbw))[0]
                if not same(NUM, pbw, dbw) and not (pbw is None and dbw is None):
                    diffs.append(f"BW {p_bw or '-'} but {colname(ROLE_DB, cfg.p_db_bw)} is {show('number', dbw) or '-'}")
                pdb = Cell(p_raw, dbs, "", FAIL if diffs else PASS, ("FAIL - " + "; ".join(diffs)) if diffs else
                           "PASS - link name, both frequencies and BW agree with the database row")
            cells.append(pdb)
            # ---- P vs the Live Report rows of this link
            if not hits:
                cells.append(Cell(p_raw, None, "", NOT_FOUND, "NOT FOUND - link not in the Live Report"))
            elif not has_f:
                cells.append(Cell(p_raw, None, "", NO_LIVE, "CANNOT VERIFY - column P has no frequencies"))
            else:
                want = sorted(pf)
                fmatch = [h for h in order if None not in (fnum(live.value(h, c2_src)), fnum(live.value(h, c2_snk)))
                          and all(same(NUM, a, b) for a, b in zip(want, sorted([fnum(live.value(h, c2_src)), fnum(live.value(h, c2_snk))])))]
                bw_of = lambda h: canon("mhz", live.value(h, c_plbw))[0]
                desc = lambda h: (f"Live row {h}: {show('number', fnum(live.value(h, c2_src)))}/{show('number', fnum(live.value(h, c2_snk)))}, "
                                  f"{to_text(live.value(h, c_plbw))}")
                good = [h for h in fmatch if same(NUM, pbw, bw_of(h))]
                if good:
                    cells.append(Cell(p_raw, desc(good[0]), cfg.l2_live_source, PASS, f"PASS - frequencies and BW match {desc(good[0])}"))
                elif fmatch:
                    h = fmatch[0]
                    b = bw_of(h)
                    cells.append(Cell(p_raw, desc(h), cfg.p_live_bw, FAIL if b is not None else NO_LIVE,
                                      (f"FAIL - frequencies match Live row {h}, but BW correct is {show('number', b)}" if b is not None
                                       else f"CANNOT VERIFY - frequencies match Live row {h}, Live BW is empty"), show('number', b)))
                else:
                    h = order[0]
                    lo_hi = sorted(x for x in (fnum(live.value(h, c2_src)), fnum(live.value(h, c2_snk))) if x is not None)
                    corr = f"{p_name}_{'-'.join(show('number', x) for x in lo_hi)}_{show('number', bw_of(h))}"
                    cells.append(Cell(p_raw, desc(h), cfg.l2_live_source, FAIL,
                                      f"FAIL - these frequencies are not on this link; correct is {corr} (from Live row {h})", corr))
        return cells

    def overall2(cells: List[Cell], found: bool) -> str:
        if not cells:
            return ""
        if not found:
            return O_NOT_FOUND
        vs = [c.verdict for c in cells]
        return O_FAIL if FAIL in vs else (O_UNVERIFIED if NO_LIVE in vs or PASS not in vs else O_PASS)

    # ---------------------------------------------------------------- Live Report index
    progress(3, "Indexing the Live Report ...")
    lrows = live.rows()
    index: List[Dict[str, List[int]]] = [defaultdict(list) for _ in c_lnames]
    for r in lrows:
        for k, c in enumerate(c_lnames):
            key = name_key(live.value(r, c))
            if key:
                index[k][key].append(r)
    live_cache: Dict[Tuple[int, int], Tuple[Any, Any, str]] = {}

    def lval(r: int, col: int, kind: str):
        key = (r, col)
        if key not in live_cache:
            raw = live.value(r, col)
            cv, prob = canon(kind, raw)
            live_cache[key] = (raw, cv, prob)
        return live_cache[key]

    sig_cols = sorted({c for c in c_live.values()} | ({c_lorient} if c_lorient else set()))

    def signature(r: int):
        return tuple(name_key(live.value(r, c)) for c in sig_cols)

    # ---------------------------------------------------------------- database rows, grouped by link
    drows = db.rows()
    groups: "OrderedDict[str, List[int]]" = OrderedDict()
    meta: Dict[int, Tuple[str, str, str]] = {}
    for r in drows:
        name = to_text(db.value(r, c_name)).strip()
        ne = to_text(db.value(r, c_ne)).strip() if c_ne else ""
        fe = to_text(db.value(r, c_fe)).strip() if c_fe else ""
        meta[r] = (name, ne, fe)
        if name:
            groups.setdefault(name_key(name), []).append(r)
    out: Dict[int, RowResult] = {}
    matched_live: set = set()
    res.links_db = len(groups)
    total = max(1, len(groups))
    for gi, (key, members) in enumerate(groups.items()):
        if gi % 200 == 0:
            if cancel():
                raise Cancelled()
            progress(5 + 85 * gi / total, f"Checking link {gi + 1:,} of {len(groups):,} ...")
        found_k, hits = -1, []
        for k in range(len(c_lnames)):                          # N first, then O (first column with a hit wins)
            if index[k].get(key):
                found_k, hits = k, index[k][key]
                break
        if not hits:
            for r in members:
                name, ne, fe = meta[r]
                rr = RowResult(r, name, ne, fe, overall=O_NOT_FOUND,
                               remark=f"'{name}' is not in the Live Report ({' / '.join(cfg.live_names)})")
                rr.cells = [Cell(db.value(r, c_db[i]), None, "", "", "") for i in range(len(checks))]
                if use2:
                    rr.cells2 = layer2(r, [], [])
                    rr.overall2 = overall2(rr.cells2, False)
                out[r] = rr
            continue
        res.links_found += 1
        res.found_by[cfg.live_names[found_k]] += len(members)
        matched_live.update(hits)
        chans: "OrderedDict[tuple, _Channel]" = OrderedDict()
        for r in hits:
            s = signature(r)
            if s in chans:
                chans[s].rows.append(r)
            else:
                chans[s] = _Channel(r)
        channels = list(chans.values())

        def side_of(db_r: int, ch: _Channel) -> Tuple[str, str]:
            if cfg.orient_mode != "site":
                return SOURCE, ""
            parts = [p.strip() for p in to_text(live.value(ch.first, c_lorient)).split(cfg.separator)]
            ne_k = name_key(meta[db_r][1])
            if len(parts) == 2 and ne_k:
                if ne_k == name_key(parts[0]):
                    return SOURCE, ""
                if ne_k == name_key(parts[1]):
                    return SINK, ""
            return SOURCE, (f"Near End '{meta[db_r][1]}' is not one of the sites in "
                            f"'{to_text(live.value(ch.first, c_lorient))}' - compared as Source")

        def evaluate(db_r: int, ch: _Channel):
            side, warn = side_of(db_r, ch)
            vals = []
            for i, chk in enumerate(checks):
                draw = db.value(db_r, c_db[i])
                dc, dprob = canon(chk.kind, draw)
                lraw, lc, lprob = lval(ch.first, c_live[(i, side)], chk.kind)
                vals.append((draw, dc, dprob, lraw, lc, lprob, chk.live_for(side)))
            score = sum((10 if chk.channel else 1) for chk, v in zip(checks, vals) if same(chk, v[1], v[4]))
            ch_idx = [i for i, c in enumerate(checks) if c.channel]
            if len(ch_idx) == 2:                                # NE/FE swapped in the database is still "this channel"
                a, b = ch_idx
                if same(checks[a], vals[a][1], vals[b][4]) and same(checks[b], vals[b][1], vals[a][4]):
                    score += 15
            exact = any(c.channel for c in checks) and all(same(c, v[1], v[4]) for c, v in zip(checks, vals) if c.channel)
            return side, warn, vals, score, exact

        evals = {(r, id(ch)): evaluate(r, ch) for r in members for ch in channels}
        choice: Dict[int, _Channel] = {}
        claimed = set()
        for r in members:                                       # 1) exact channel matches
            ex = [ch for ch in channels if evals[(r, id(ch))][4]]
            if ex:
                best = max(ex, key=lambda ch: (evals[(r, id(ch))][3], id(ch) not in claimed, -channels.index(ch)))
                choice[r] = best
                claimed.add(id(best))
        used_inexact = set()
        for r in members:                                       # 2) the rest: closest channel nobody else uses
            if r in choice:
                continue
            pool = [ch for ch in channels if id(ch) not in claimed and id(ch) not in used_inexact] or \
                   [ch for ch in channels if id(ch) not in claimed] or channels
            best = max(pool, key=lambda ch: (evals[(r, id(ch))][3], -channels.index(ch)))
            choice[r] = best
            used_inexact.add(id(best))
        for ch in channels:
            ch.used = any(choice[r] is ch for r in members)
        for r in members:
            ch = choice[r]
            side, warn, vals, score, exact = evals[(r, id(ch))]
            name, ne, fe = meta[r]
            rr = RowResult(r, name, ne, fe, found_in=cfg.live_names[found_k], live_rows=list(ch.rows), side=side)
            remarks = [warn] if warn else []
            if len(channels) > 1 and not exact and any(c.channel for c in checks):
                remarks.append(f"no Live Report channel of this link has these TX frequencies - compared with the closest channel "
                               f"(row {ch.first})")
            for i, chk in enumerate(checks):
                draw, dc, dprob, lraw, lc, lprob, llabel = vals[i]
                if lc is None and dc is None:
                    if lprob or dprob:
                        verdict, msg = (NO_LIVE, f"CANNOT VERIFY - {lprob}") if lprob else (FAIL, f"FAIL - {dprob}")
                    else:
                        verdict, msg = EMPTY, "EMPTY - no value in either file"
                    correct = ""
                elif lc is None:
                    verdict = NO_LIVE
                    msg = f"CANNOT VERIFY - {lprob}" if lprob else "CANNOT VERIFY - the Live Report has no value"
                    correct = ""
                elif dc is None:
                    verdict, correct = FAIL, show(chk.kind, lc)
                    msg = (f"FAIL - {dprob}; correct is {correct}" if dprob else f"FAIL - empty in the database; correct is {correct}")
                elif same(chk, dc, lc):
                    verdict, msg, correct = PASS, "PASS", ""
                else:
                    verdict, correct = FAIL, show(chk.kind, lc)
                    msg = f"FAIL - correct is {correct}"
                    if chk.channel:                              # NE / FE swapped?
                        for j, other in enumerate(checks):
                            if j != i and other.channel and same(chk, dc, vals[j][4]):
                                msg += f"  (the database value is the Live Report {other.name} - NE/FE swapped?)"
                                break
                    res.top_fail[chk.name][(show(chk.kind, dc), correct)] += 1
                res.per_check[chk.name][verdict] += 1
                rr.cells.append(Cell(draw, lraw, llabel, verdict, msg, correct))
            vs = [c.verdict for c in rr.cells]
            rr.overall = O_FAIL if FAIL in vs else (O_UNVERIFIED if NO_LIVE in vs else O_PASS)
            rr.remark = "; ".join(remarks)
            if use2:
                rr.cells2 = layer2(r, hits, list(ch.rows))
                rr.overall2 = overall2(rr.cells2, True)
            out[r] = rr
        for ch in channels:                                     # channels in the Live Report that no database row has
            if not ch.used:
                vals = []
                for i, chk in enumerate(checks):
                    for lab in dict.fromkeys([chk.live, chk.live_swapped]):
                        if lab:
                            vals.append((lab, live.value(ch.first, live.col(lab))))
                res.live_only.append(LiveOnly(meta[members[0]][0], list(ch.rows), vals,
                                              "channel of a database link that no database row has"))

    # ---------------------------------------------------------------- rows without a name, final order
    for r in drows:
        if r not in out:
            name, ne, fe = meta[r]
            rr = RowResult(r, name, ne, fe, overall=O_NO_NAME, remark="the link name cell is empty")
            rr.cells = [Cell(db.value(r, c_db[i]), None, "", "", "") for i in range(len(checks))]
            if use2:
                rr.cells2 = [Cell(None, None, "", "", "") for _ in res.l2_names]
                rr.overall2 = O_NO_NAME
            out[r] = rr
    res.rows = [out[r] for r in drows]
    for rr in res.rows:
        res.overall[rr.overall] += 1
        if use2:
            res.overall2[rr.overall2] += 1
            res.cross[(rr.overall, rr.overall2)] += 1
            for n, c in zip(res.l2_names, rr.cells2):
                if c.verdict:
                    res.per_check2[n][c.verdict] += 1
    # Live Report links that are not in the database at all
    seen_names = set()
    for r in lrows:
        if r in matched_live:
            continue
        nm = to_text(live.value(r, c_lnames[0])).strip()
        if nm and name_key(nm) not in seen_names:
            seen_names.add(name_key(nm))
    res.live_links_not_in_db = len(seen_names)
    if db_sd.uncached_formulas:
        res.notes.append(f"{db_sd.uncached_formulas:,} formula cell(s) of the customer database have no stored result (file never "
                         "calculated by Excel) - they count as empty. Open it in Excel, save, and check again.")
    res.notes.extend(db.notes + live.notes)
    progress(92, "Comparison finished")
    return res


# ================================================================================================ Excel output (new file)
def write_report(res: LiveResult, out_dir: str, progress: Callable[[float, str], None] = lambda p, m: None) -> str:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{Path(res.db_path).stem}_LiveCheck_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    F = lambda c: PatternFill("solid", fgColor=c)
    fill = {PASS: F("C6EFCE"), FAIL: F("FFC7CE"), NO_LIVE: F("FFEB9C"), EMPTY: F("EDEDED"), NOT_FOUND: F("FFEB9C"),
            O_NOT_FOUND: F("FFEB9C"), O_UNVERIFIED: F("FFEB9C"), O_NO_NAME: F("EDEDED")}
    font_v = {PASS: Font(color="006100", bold=True), FAIL: Font(color="9C0006", bold=True)}
    h_fill, h_font = F("CF0A2C"), Font(bold=True, color="FFFFFF")
    g_fill = [F("D9E1F2"), F("FCE4D6")]
    db_fill, live_fill = F("F2F2F2"), F("E2EFDA")
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="center")
    L = lambda role, label: (f"{res.letter(role, label)} · " if res.letter(role, label) else "") + label

    wb = Workbook()
    ws = wb.active
    ws.title = "Cross Check"
    ids = ["DB Row", L(ROLE_DB, res.cfg.db_name), L(ROLE_DB, res.cfg.db_ne) if res.cfg.db_ne else "Near End",
           L(ROLE_DB, res.cfg.db_fe) if res.cfg.db_fe else "Far End", "Found in Live column", "Live Report row(s)", "Near End is Live"]
    head1, head2 = ["Link (database)"] + [""] * (len(ids) - 1), list(ids)
    for chk in res.checks:
        lv = L(ROLE_LIVE, chk.live) + (f"   (when Near End is Sink: {L(ROLE_LIVE, chk.live_swapped)})" if chk.live_swapped else "")
        head1 += [chk.name, "", ""]
        head2 += [f"Database\n{L(ROLE_DB, chk.db)}", f"Live Report\n{lv}", "Result"]
    head1 += ["Layer 1"]
    head2 += ["Overall"]
    cfg = res.cfg
    l2_heads = {
        L2_NE: (f"Database\n{L(ROLE_DB, cfg.l2_ne_freq)}",
                f"Live Report value found\n{L(ROLE_LIVE, cfg.l2_live_source)}  or  {L(ROLE_LIVE, cfg.l2_live_sink)}  (this link only)"),
        L2_FE: (f"Database\n{L(ROLE_DB, cfg.l2_fe_freq)}",
                ("Live Report value\nother column of the Live row where the NE frequency was found" if cfg.l2_fe_mode == "opposite"
                 else f"Live Report value\n{L(ROLE_LIVE, cfg.l2_live_sink)}  (this link only)")),
        L2_PDB: (f"Database\n{L(ROLE_DB, cfg.p_column)}",
                 f"Database row\n{L(ROLE_DB, cfg.db_name)} | {res.letter(ROLE_DB, cfg.l2_ne_freq)}/{res.letter(ROLE_DB, cfg.l2_fe_freq)} | "
                 f"{res.letter(ROLE_DB, cfg.p_db_bw)}"),
        L2_PLIVE: (f"Database\n{L(ROLE_DB, cfg.p_column)}",
                   f"Live Report row\n{res.letter(ROLE_LIVE, cfg.l2_live_source)}/{res.letter(ROLE_LIVE, cfg.l2_live_sink)}, "
                   f"{L(ROLE_LIVE, cfg.p_live_bw)}")}
    for nm in res.l2_names:
        head1 += [f"Layer 2 \u00b7 {nm}", "", ""]
        head2 += [l2_heads[nm][0], l2_heads[nm][1], "Result"]
    if res.l2_names:
        head1 += ["Layer 2"]
        head2 += ["Layer 2 Overall"]
    head1 += [""]
    head2 += ["Remarks"]
    ws.append(head1)
    ws.append(head2)
    for c in range(1, len(head2) + 1):
        for r in (1, 2):
            cell = ws.cell(r, c)
            cell.fill, cell.font, cell.alignment, cell.border = h_fill, h_font, Alignment(wrap_text=True, vertical="center", horizontal="center"), box
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(ids))
    col = len(ids) + 1
    for k, _ in enumerate(res.checks):
        ws.merge_cells(start_row=1, start_column=col, end_row=1, end_column=col + 2)
        for c in range(col, col + 3):
            ws.cell(1, c).fill = g_fill[k % 2]
            ws.cell(1, c).font = Font(bold=True, color="000000")
        col += 3
    col += 1                                                   # layer-1 overall
    l2_fill = [F("E4DFEC"), F("DDEBF7")]
    for k, _ in enumerate(res.l2_names):
        ws.merge_cells(start_row=1, start_column=col, end_row=1, end_column=col + 2)
        for c in range(col, col + 3):
            ws.cell(1, c).fill = l2_fill[k % 2]
            ws.cell(1, c).font = Font(bold=True, color="000000")
        col += 3
    ws.row_dimensions[2].height = 72
    n = len(res.rows)
    for i, rr in enumerate(res.rows):
        if i % 1000 == 0:
            progress(92 + 6 * i / max(1, n), f"Writing the Excel result ({i:,} of {n:,}) ...")
        line = [rr.db_row, rr.name, rr.ne, rr.fe, L(ROLE_LIVE, rr.found_in) if rr.found_in else "",
                ", ".join(map(str, rr.live_rows[:12])) + (" ..." if len(rr.live_rows) > 12 else ""), rr.side]
        for cell in rr.cells:
            line += [cell.db_raw, cell.live_raw, cell.message or ("" if rr.overall in (O_NOT_FOUND, O_NO_NAME) else "")]
        line += [rr.overall]
        for cell in rr.cells2:
            line += [cell.db_raw, cell.live_raw, cell.message]
        if res.l2_names:
            line += [rr.overall2]
        line += [rr.remark]
        ws.append(line)
        r = ws.max_row
        col = len(ids) + 1
        for cell in rr.cells:
            ws.cell(r, col).fill = db_fill
            ws.cell(r, col + 1).fill = live_fill
            if cell.verdict:
                ws.cell(r, col + 2).fill = fill[cell.verdict]
                if cell.verdict in font_v:
                    ws.cell(r, col + 2).font = font_v[cell.verdict]
            col += 3
        ws.cell(r, col).fill = fill.get(rr.overall, fill[PASS] if rr.overall == O_PASS else fill[FAIL])
        ws.cell(r, col).font = font_v.get(rr.overall, Font(bold=True))
        col += 1
        for cell in rr.cells2:
            ws.cell(r, col).fill = db_fill
            ws.cell(r, col + 1).fill = live_fill
            if cell.verdict:
                ws.cell(r, col + 2).fill = fill[cell.verdict]
                if cell.verdict in font_v:
                    ws.cell(r, col + 2).font = font_v[cell.verdict]
            col += 3
        if res.l2_names and rr.overall2:
            ws.cell(r, col).fill = fill.get(rr.overall2, fill[PASS] if rr.overall2 == O_PASS else fill[FAIL])
            ws.cell(r, col).font = font_v.get(rr.overall2, Font(bold=True))
    ws.freeze_panes = ws.cell(3, 3)
    ws.auto_filter.ref = f"A2:{get_column_letter(len(head2))}{max(3, ws.max_row)}"
    widths = [8, 22, 11, 11, 17, 16, 11] + [16, 26, 30] * len(res.checks) + [14] + [26, 30, 48] * len(res.l2_names) \
        + ([16] if res.l2_names else []) + [60]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # ---------------------------------------------------------------- Summary
    sm = wb.create_sheet("Summary", 0)
    sm.append(["Live Report cross-check"])
    sm["A1"].font = Font(bold=True, size=14)
    for k, v in (("Checked at", res.started), ("Customer database", f"{res.db_path}   [sheet {res.db_sheet}]"),
                 ("Live Report", f"{res.live_path}   [sheet {res.live_sheet}]"), ("", ""),
                 ("Database rows", len(res.rows)), ("PASS (every value matches)", res.overall[O_PASS]),
                 ("FAIL (at least one value differs - see Result columns)", res.overall[O_FAIL]),
                 ("Link not found in the Live Report", res.overall[O_NOT_FOUND]),
                 ("Cannot verify (Live Report has no value)", res.overall[O_UNVERIFIED]),
                 ("Rows without a link name", res.overall[O_NO_NAME]), ("", ""),
                 *([("LAYER 2 - extra verification", ""),
                    ("Layer 2 PASS", res.overall2[O_PASS]), ("Layer 2 FAIL", res.overall2[O_FAIL]),
                    ("Layer 2 cannot verify", res.overall2[O_UNVERIFIED]),
                    ("Layer 1 FAIL but layer 2 PASS", res.cross[(O_FAIL, O_PASS)]),
                    ("Layer 1 PASS but layer 2 FAIL", res.cross[(O_PASS, O_FAIL)]),
                    ("Both layers FAIL", res.cross[(O_FAIL, O_FAIL)]), ("", "")] if res.l2_names else []),
                 ("Database links", res.links_db), ("Database links found in the Live Report", res.links_found),
                 *[(f"   rows found in column {L(ROLE_LIVE, k)}", v) for k, v in res.found_by.items()],
                 ("Live Report channels of database links that no database row has", len(res.live_only)),
                 ("Live Report links that are not in the database", res.live_links_not_in_db)):
        sm.append([k, v])
    sm.append([])
    sm.append(["Per value", "PASS", "FAIL", "Cannot verify", "Empty in both"])
    hr = sm.max_row
    for name, c in res.per_check.items():
        sm.append([name, c[PASS], c[FAIL], c[NO_LIVE], c[EMPTY]])
    for name, c in res.per_check2.items():
        sm.append([f"Layer 2 \u00b7 {name}", c[PASS], c[FAIL], c[NO_LIVE], c[EMPTY], f"not found: {c[NOT_FOUND]:,}"])
    for c in sm[hr]:
        c.font = Font(bold=True)
    sm.append([])
    sm.append(["Most frequent differences", "Database", "Live Report (correct)", "Rows"])
    for c in sm[sm.max_row]:
        c.font = Font(bold=True)
    for name, cnt in res.top_fail.items():
        for (d, l), k in cnt.most_common(8):
            sm.append([name, d, l, k])
    sm.append([])
    sm.append(["Rules used"])
    sm.cell(sm.max_row, 1).font = Font(bold=True)
    sm.append(["Link", f"{L(ROLE_DB, cfg.db_name)} searched in " + ", then ".join(L(ROLE_LIVE, x) for x in cfg.live_names)
               + "  (exact name, spaces / case ignored)"])
    sm.append(["Near End side", ("by site id: Near End " + L(ROLE_DB, cfg.db_ne) + " compared with the two sites of "
                                 + L(ROLE_LIVE, cfg.live_name) + f" ('Source{cfg.separator}Sink')") if cfg.orient_mode == "site"
               else "the Near End is always the Source side"])
    for chk in res.checks:
        sm.append([chk.name, f"{L(ROLE_DB, chk.db)}  vs  {L(ROLE_LIVE, chk.live)}"
                   + (f"  (Near End on Sink side: {L(ROLE_LIVE, chk.live_swapped)})" if chk.live_swapped else ""),
                   "compare as " + KIND_HELP.get(chk.kind, chk.kind) + (f", tolerance {chk.tolerance:g}" if chk.tolerance else "")
                   + ("  [channel key]" if chk.channel else "")])
    if cfg.l2_enabled:
        sm.append([f"Layer 2 \u00b7 {L2_NE}", f"{L(ROLE_DB, cfg.l2_ne_freq)} found in {L(ROLE_LIVE, cfg.l2_live_source)} OR "
                   f"{L(ROLE_LIVE, cfg.l2_live_sink)} - only the Live rows of the same link", "the matched column is named in the result"])
        sm.append([f"Layer 2 \u00b7 {L2_FE}", f"{L(ROLE_DB, cfg.l2_fe_freq)} " + (
            "found in the OTHER column of the Live row where the NE frequency was found (Sink when the NE is in Source); "
            f"if the NE frequency was not found: {L(ROLE_LIVE, cfg.l2_live_sink)} of the link" if cfg.l2_fe_mode == "opposite"
            else f"found in {L(ROLE_LIVE, cfg.l2_live_sink)} of the link")])
    if cfg.p_enabled:
        sm.append([f"Layer 2 \u00b7 {L2_PDB}", f"{L(ROLE_DB, cfg.p_column)} = LINK_FREQ-FREQ_BW: link = {L(ROLE_DB, cfg.db_name)}, the two "
                   f"frequencies = {res.letter(ROLE_DB, cfg.l2_ne_freq)} and {res.letter(ROLE_DB, cfg.l2_fe_freq)} (in any order - P lists them "
                   f"low to high), BW = {L(ROLE_DB, cfg.p_db_bw)}"])
        sm.append([f"Layer 2 \u00b7 {L2_PLIVE}", f"the two frequencies of {L(ROLE_DB, cfg.p_column)} = {L(ROLE_LIVE, cfg.l2_live_source)} and "
                   f"{L(ROLE_LIVE, cfg.l2_live_sink)} of one Live row of the link, BW = MHz part of {L(ROLE_LIVE, cfg.p_live_bw)}"])
    if res.notes:
        sm.append([])
        sm.append(["Notes"])
        sm.cell(sm.max_row, 1).font = Font(bold=True)
        for t in res.notes:
            sm.append([t])
    sm.column_dimensions["A"].width = 62
    sm.column_dimensions["B"].width = 70
    sm.column_dimensions["C"].width = 40

    # ---------------------------------------------------------------- Live-only channels
    lo = wb.create_sheet("Live only channels")
    labels = list(dict.fromkeys(l for x in res.live_only for l, _ in x.values))
    lo.append(["Link", "Live Report row(s)"] + [L(ROLE_LIVE, l) for l in labels] + ["Why listed"])
    for c in lo[1]:
        c.fill, c.font, c.alignment = h_fill, h_font, wrap
    for x in res.live_only:
        vals = dict(x.values)
        lo.append([x.name, ", ".join(map(str, x.live_rows))] + [vals.get(l) for l in labels] + [x.reason])
    lo.freeze_panes = "A2"
    for i, w in enumerate([22, 16] + [24] * len(labels) + [50], 1):
        lo.column_dimensions[get_column_letter(i)].width = w
    progress(99, "Saving the Excel result ...")
    wb.save(path)
    return str(path)


def run_and_report(cfg: LiveConfig, db_schema: FileSchema, db_sd: SheetData, live_schema: FileSchema, live_sd: SheetData,
                   out_dir: str, write: bool = True, progress: Callable[[float, str], None] = lambda p, m: None,
                   cancel: Callable[[], bool] = lambda: False) -> Tuple[LiveResult, str]:
    """compare() + the Excel result; proves the two input files were not changed."""
    before = (file_sha256(db_schema.path), file_sha256(live_schema.path))
    res = compare(cfg, db_schema, db_sd, live_schema, live_sd, progress, cancel)
    path = write_report(res, out_dir, progress) if write else ""
    if before != (file_sha256(db_schema.path), file_sha256(live_schema.path)):
        raise LiveCheckError("An input file changed while the check was running - the result is not reliable. Run it again.")
    progress(100, "Done")
    return res, path
