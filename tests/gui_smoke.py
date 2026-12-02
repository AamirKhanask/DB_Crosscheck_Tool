"""Drives the real window: both files read AT THE SAME TIME, run, results, filters, detail, sizes, puppy.
   python tests/gui_smoke.py <filled_database.xlsx> <live_report.xls>        (screenshots -> $SHOTS or a temp folder)"""
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("MWLC_NO_SPLASH", "1")

from PyQt6.QtWidgets import QMessageBox

shown = []
for n in ("information", "warning", "critical"):
    setattr(QMessageBox, n, staticmethod(lambda *a, _n=n, **k: shown.append((_n, a))))

import paths

tmp = Path(tempfile.mkdtemp())
paths.SETTINGS_FILE = tmp / "settings.json"
paths.DEFAULT_OUTPUT_DIR = tmp / "Results"
from ui import app as A
from core import live_check as LC

OUT = Path(os.environ.get("SHOTS", tmp / "shots"))
OUT.mkdir(parents=True, exist_ok=True)
DB, LIVE = sys.argv[1], sys.argv[2]
qapp = A.create_app()
w = A.MainWindow()
w.reminders.enabled = False


def pump(s=0.3):
    e = time.time() + s
    while time.time() < e:
        qapp.processEvents()
        time.sleep(0.01)


def until(c, t=300):
    e = time.time() + t
    while time.time() < e:
        qapp.processEvents()
        if c():
            return True
        time.sleep(0.02)
    return False


def shot(name):
    pump(0.4)
    w.grab().save(str(OUT / f"{name}.png"))


try:
    w.resize(1440, 900)
    w.show()
    pump(1.0)
    assert not w.b_run.isEnabled()
    shot("a_start")
    # ---- both files at once: the second read starts while the first is still running
    w.read(LC.ROLE_LIVE, LIVE, None)
    w.read(LC.ROLE_DB, DB, None)
    assert set(w.reading) == {LC.ROLE_DB, LC.ROLE_LIVE}, w.reading
    assert w.cards[LC.ROLE_LIVE].b_browse.isEnabled() and w.cards[LC.ROLE_DB].b_browse.isEnabled()
    assert not w.b_run.isEnabled()
    pump(1.2)
    shot("b_reading_both")
    t0 = time.time()
    assert until(lambda: not w.reading, 300), "reading did not finish"
    print(f"both files read concurrently in {time.time() - t0 + 1.2:,.1f} s")
    pump(0.5)
    for r in (LC.ROLE_DB, LC.ROLE_LIVE):
        txt = w.cards[r].lb_status.text()
        assert txt.startswith("✓"), txt
    assert w.b_run.isEnabled()
    shot("c_files_ready")
    # ---- run
    w.run()
    pump(1.0)
    shot("d_running")
    assert until(lambda: not w.running and w.result is not None, 400), shown
    R = w.result
    print(R.summary())
    print(R.summary2())
    print("saved", w.report_path)
    assert Path(w.report_path).exists()
    pump(2.0)
    assert w.tiles["p1"].value == R.overall["PASS"] and w.tiles["p2"].value == R.overall2["PASS"]
    shot("e_run_done")
    # ---- results
    w.tabs.set_index(1)
    pump(1.0)
    assert w.model.rowCount() > 0
    w.table.selectRow(0)
    pump(0.4)
    assert w.dmodel.rowCount() == 2 + len(R.checks) + len(R.l2_names), w.dmodel.rowCount()
    shot("f_results")
    for f in ("All rows", "Layer 1 FAIL but Layer 2 PASS", "Layer 2 FAIL"):
        w.cb_filter.setCurrentText(f)
        pump(0.2)
        print(f"  filter {f!r}: {w.model.rowCount()} rows")
    w.cb_filter.setCurrentText("All rows")
    pump(0.2)
    assert w.model.rowCount() == len(R.rows)
    w.e_search.setText("S6385")
    w._render()
    assert w.model.rowCount() > 0
    w.table.selectRow(0)
    shot("g_search")
    # ---- sizes
    for geo in ((1080, 700), (1440, 900), (1920, 1080)):
        w.resize(*geo)
        pump(0.8)
        w.tabs.set_index(0)
        pump(0.8)
        shot(f"h_check_{geo[0]}")
        w.tabs.set_index(1)
        pump(0.8)
        shot(f"i_results_{geo[0]}")
        assert w.table.height() > 150, w.table.height()
    # ---- puppy
    w.reminders.enabled = True
    w.tabs.set_index(0)
    w._puppy("lunch", "Lunch time", "Woof! It's lunchtime — the spreadsheet will wait, I promise 🍱")
    pump(3.0)
    shot("j_puppy")
    w.puppy.b_done.click()
    pump(1.6)
    assert not w.puppy.isVisible()
    assert not shown, shown
    print("GUI SMOKE PASSED ->", OUT)
except Exception:
    traceback.print_exc()
    shot("zz_failure")
    print("DIALOGS", shown)
    sys.exit(1)
finally:
    w.close()
