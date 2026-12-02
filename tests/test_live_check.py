"""Live Report cross-check: link search N then O, Source/Sink side by site id, channel pairing, MHz parsing,
PASS / FAIL - correct is X, output in database order, rules file, inputs untouched."""
import hashlib
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from core import live_check as L
from core.engine import Cancelled
from core.header_detect import make_schema
from core.reader import load_sheet

DB_LABELS = ["Vendor", "Region", "Near End", "Far End", "Unified Link Name", "Frequency Band (GHz)", "BW (MHz)",
             "NE TX Frequency Channel", "FE TX Frequency Channel", "Mobily Link ID"]


def p_of(row):
    """Column P as the customer formula builds it: link_low-high_BW (empty frequencies -> '_-_')."""
    name, bw, f1, f2 = row[4], row[6], row[7], row[8]
    if name is None:
        return None
    fs = sorted(float(x) for x in (f1, f2) if x not in (None, ""))
    fmt = lambda x: format(x, "g")
    return f"{name}_{'-'.join(fmt(x) for x in fs) if len(fs) == 2 else '-'}_{fmt(float(bw)) if bw not in (None, '') else ''}"
LIVE_LABELS = ["Link Name", "Source", None, "A-B", "B-A", "Sink Frequency (GHz)", "Source NE Frequency (MHz)",
               "Sink NE Frequency (MHz)", "Source NE Radio Work Mode"]
DEFAULT = Path(__file__).resolve().parent.parent / "config" / "live_check.yaml"


def make_db(path, rows):
    wb = Workbook(); ws = wb.active; ws.title = "MW Design Database"
    ws.cell(1, 2, "Mobily MW Design Database")
    ws.cell(2, 1, "Connectivity Information"); ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(DB_LABELS))
    for c, l in enumerate(DB_LABELS, 1):
        ws.cell(3, c, l)
        ws.cell(4, c, "Vendor | List")
    for r, row in enumerate(rows, 5):
        row = list(row) + ([p_of(row)] if len(row) < len(DB_LABELS) else [])
        for c, v in enumerate(row, 1):
            ws.cell(r, c, v)
    wb.save(path)


def live_row(a, b, band, f_src, f_snk, mode="0E1,56MHz,1024QAM"):
    return [f"{a}-{b}", a, b, f"{a}-{b}", f"{b}-{a}", band, f_src, f_snk, mode]


def make_live(path, rows):
    wb = Workbook(); ws = wb.active; ws.title = "Sheet1"
    ws.append(["Microwave Link Report"]); ws.append(["Save Time: x"]); ws.append([]); ws.append(["Total 9 Records"]); ws.append([])
    ws.append(LIVE_LABELS)
    for row in rows:
        ws.append(row)
    wb.save(path)


def cfg():
    return L.load_config(DEFAULT, None)[0]


def load(db, live):
    dsd, lsd = load_sheet(str(db), "MW Design Database"), load_sheet(str(live), "Sheet1")
    return make_schema(L.ROLE_DB, dsd, is_template=True), dsd, make_schema(L.ROLE_LIVE, lsd), lsd


@pytest.fixture()
def files(tmp_path):
    db, live = tmp_path / "db.xlsx", tmp_path / "live.xlsx"
    make_db(db, [
        ["Huawei", "South", "S1", "S2", "S1-S2", 13, 56, 12947, 13213],          # 5  found in N, NE=Source, all PASS
        ["Huawei", "South", "S4", "S3", "S3-S4", 18, 56, 19370, 18360],          # 6  found in O (live N = S4-S3), NE=Source
        ["Huawei", "South", "S6", "S5", "S5-S6", 13, 56, 13045, 12779],          # 7  found in N, NE is the SINK -> swapped columns
        ["Huawei", "South", "S7", "S8", "S7-S8", 15, 55, "14935", 14515.0],      # 8  BW 55 vs 56MHz -> FAIL correct is 56
        ["Huawei", "South", "S9", "S10", "S9-S10", 80, 56, 71000, 81000],        # 9  band 80 vs 81
        ["Huawei", "South", "S9", "S10", "S9-S10", 80, 56, 81500, 71500],        # 10 second channel, NE/FE swapped in DB
        ["Huawei", "South", "S11", "S12", "S11-S12", 18, 28, 19000, 18000],      # 11 channel 1 (exact)
        ["Huawei", "South", "S11", "S12", "S11-S12", 18, 28, 19111, 18111],      # 12 wrong channel -> closest unused (19056)
        ["Huawei", "South", "X1", "X2", "X1-X2", 13, 56, 1, 2],                  # 13 not in live
        ["Huawei", "South", "S13", "S14", "S13-S14", 23, 56, None, 22000],       # 14 NE empty in DB
        ["Huawei", "South", "S15", "S16", "S15-S16", 38, 56, 38000, 39000],      # 15 live has "/" -> cannot verify
        ["Huawei", "South", "S17", "S18", None, 13, 56, 1, 2],                   # 16 no link name
    ])
    make_live(live, [
        live_row("S1", "S2", "13", "12947.000", "13213.000"),
        live_row("S1", "S2", "13", "12947.000", "13213.000"),                    # identical (HSB) row = same channel
        live_row("S4", "S3", "18", "19370.000", "18360.000"),
        live_row("S5", "S6", "13", "12779.000", "13045.000"),                    # source S5 = database FE
        live_row("S7", "S8", "15", "14935.00", "14515.000"),
        live_row("S9", "S10", "81", "71000.000", "81000.000"),
        live_row("S9", "S10", "81", "71500.000", "81500.000"),
        live_row("S11", "S12", "18", "19000.000", "18000.000", "0E1,28MHz,256QAM"),
        live_row("S11", "S12", "18", "19056.000", "18056.000", "0E1,28MHz,256QAM"),
        live_row("S11", "S12", "18", "19222.000", "18222.000", "0E1,28MHz,256QAM"),   # extra channel -> "Live only" after pairing? no: used by none
        live_row("S13", "S14", "23", "21000.000", "22000.000"),
        live_row("S15", "S16", "38", "/", "/", "/"),
        live_row("Z1", "Z2", "13", "1.000", "2.000"),                                   # live link not in database
    ])
    return db, live


def by_row(res):
    return {r.db_row: r for r in res.rows}


def msgs(rr):
    return [c.message for c in rr.cells]


def test_rules_and_order(files):
    res = L.compare(cfg(), *load(*files))
    R = by_row(res)
    assert [r.db_row for r in res.rows] == list(range(5, 17))                  # database order, every row
    assert R[5].overall == "PASS" and R[5].found_in == "A-B" and R[5].side == "Source" and R[5].live_rows == [7, 8]
    assert R[6].overall == "PASS" and R[6].found_in == "B-A" and R[6].side == "Source"
    assert R[7].overall == "PASS" and R[7].side == "Sink"                       # NE = Sink: BD vs AU, BE vs AT
    assert R[7].cells[0].live_label == "Sink NE Frequency (MHz)" and R[7].cells[1].live_label == "Source NE Frequency (MHz)"
    assert msgs(R[8]) == ["PASS", "PASS", "PASS", "FAIL - correct is 56"]       # text "14935" and 14515.0 vs "14515.000" pass
    assert R[8].overall == "FAIL"
    assert msgs(R[9])[2] == "FAIL - correct is 81" and msgs(R[9])[:2] == ["PASS", "PASS"]
    assert msgs(R[10])[0].startswith("FAIL - correct is 71500") and "swapped" in msgs(R[10])[0]
    assert R[10].live_rows == [13]                                              # the swapped channel, not channel 1
    assert R[11].overall == "PASS" and R[11].live_rows == [14]
    assert msgs(R[12])[:2] == ["FAIL - correct is 19056", "FAIL - correct is 18056"] and R[12].live_rows == [15]
    assert "closest" in R[12].remark
    assert R[13].overall == "NOT FOUND" and R[16].overall == "NO LINK NAME"
    assert msgs(R[14])[0] == "FAIL - empty in the database; correct is 21000" and msgs(R[14])[1] == "PASS"
    assert R[15].overall == "CANNOT VERIFY" and msgs(R[15])[0].startswith("CANNOT VERIFY")
    assert [x.live_rows for x in res.live_only] == [[16]]                       # 19222 channel no DB row has
    assert res.live_links_not_in_db == 1
    assert res.overall["PASS"] == 4 and res.overall["FAIL"] == 5 and res.overall["NOT FOUND"] == 1


def test_found_in_N_first_then_O(tmp_path):
    db, live = tmp_path / "d.xlsx", tmp_path / "l.xlsx"
    make_db(db, [["H", "S", "A1", "B1", "A1-B1", 13, 56, 100, 200]])
    # the name is in column O of one row and in column N of another: N wins
    make_live(live, [live_row("B1", "A1", "13", "999", "888"), live_row("A1", "B1", "13", "100", "200")])
    R = by_row(L.compare(cfg(), *load(db, live)))
    assert R[5].found_in == "A-B" and R[5].live_rows == [8] and R[5].overall == "PASS"


def test_source_mode(files):
    c = cfg(); c.orient_mode = "source"
    R = by_row(L.compare(c, *load(*files)))
    assert R[7].side == "Source" and R[7].overall == "FAIL" and "swapped" in R[7].cells[0].message


def test_value_parsing():
    assert L.canon("mhz", "0E1,56MHz,1024QAM")[0] == 56 and L.canon("mhz", "-,27.5MHz,QPSK")[0] == 27.5
    assert L.canon("mhz", "56MHz_ACCP")[0] == 56 and L.canon("mhz", 28)[0] == 28 and L.canon("mhz", "/")[0] is None
    assert L.canon("number", "567557.00")[0] == L.canon("number", 567557)[0]
    assert L.canon("number", "abc") == (None, "'abc' is not a number")
    assert L.canon("text", "  Hello   World ")[0] == "hello world"
    assert L.is_blank("/") and L.is_blank(" ") and not L.is_blank("0")


def test_missing_label(files):
    c = cfg(); c.checks[3].live = "Nope"
    with pytest.raises(L.LiveCheckError, match="Nope"):
        L.compare(c, *load(*files))


def test_rules_file_roundtrip(tmp_path):
    c, user = L.load_config(DEFAULT, tmp_path / "u.yaml")
    assert not user and not c.problems() and c.live_names == ["A-B", "B-A"] and c.db_name == "Unified Link Name"
    assert [(x.db, x.live, x.live_swapped, x.kind) for x in c.checks] == [
        ("NE TX Frequency Channel", "Source NE Frequency (MHz)", "Sink NE Frequency (MHz)", "number"),
        ("FE TX Frequency Channel", "Sink NE Frequency (MHz)", "Source NE Frequency (MHz)", "number"),
        ("Frequency Band (GHz)", "Sink Frequency (GHz)", "", "number"), ("BW (MHz)", "Source NE Radio Work Mode", "", "mhz")]
    c.checks[2].live = "Source Frequency (GHz)"
    L.save_user_config(c, tmp_path / "u.yaml", tmp_path / "h"); L.save_user_config(c, tmp_path / "u.yaml", tmp_path / "h")
    assert len(list((tmp_path / "h").glob("*.yaml"))) == 1
    c2, user2 = L.load_config(DEFAULT, tmp_path / "u.yaml")
    assert user2 and c2.checks[2].live == "Source Frequency (GHz)"
    L.reset_user_config(tmp_path / "u.yaml", tmp_path / "h")
    assert not L.load_config(DEFAULT, tmp_path / "u.yaml")[1]
    (tmp_path / "bad.yaml").write_text("::: [", encoding="utf-8")
    assert not L.load_config(DEFAULT, tmp_path / "bad.yaml")[1]


def test_config_validation():
    c = L.LiveConfig(db_name="", live_names=[], checks=[L.Check("x", "", "b", kind="weird")])
    p = " ".join(c.problems())
    assert "link name" in p and "search the link name" in p and "choose the database column" in p and "must be one of" in p


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_excel_output_and_inputs_untouched(files, tmp_path):
    db, live = files
    before = (sha(db), sha(live))
    res, path = L.run_and_report(cfg(), *load(db, live), str(tmp_path / "out"))
    assert (sha(db), sha(live)) == before
    wb = load_workbook(path)
    assert wb.sheetnames == ["Summary", "Cross Check", "Live only channels"]
    ws = wb["Cross Check"]
    h = [c.value for c in ws[2]]
    assert h[:7] == ["DB Row", "E · Unified Link Name", "C · Near End", "D · Far End", "Found in Live column", "Live Report row(s)", "Near End is Live"]
    assert h[7] == "Database\nH · NE TX Frequency Channel" and h[8].startswith("Live Report\nG · Source NE Frequency (MHz)") and h[9] == "Result"
    rows = list(ws.iter_rows(min_row=3, values_only=True))
    assert [r[0] for r in rows] == list(range(5, 17))
    r8 = rows[3]
    assert r8[16] == 55 and r8[17] == "0E1,56MHz,1024QAM" and r8[18] == "FAIL - correct is 56" and r8[19] == "FAIL"
    assert rows[0][19] == "PASS" and rows[8][19] == "NOT FOUND"


def test_cancel(files):
    with pytest.raises(Cancelled):
        L.compare(cfg(), *load(*files), cancel=lambda: True)


def test_xls_only_for_tab4(tmp_path):
    """Tabs 1-3 keep refusing .xls exactly as before; the Live Report check may read it."""
    from core.reader import ReaderError
    p = tmp_path / "old.xls"
    p.write_bytes(b"not really xls")
    with pytest.raises(ReaderError, match="not supported"):
        load_sheet(str(p))
    with pytest.raises(ReaderError, match="Cannot open"):
        load_sheet(str(p), allow_xls=True)


def test_layer2(files):
    res = L.compare(cfg(), *load(*files))
    R = by_row(res)
    assert res.l2_names == [L.L2_NE, L.L2_FE, L.L2_PDB, L.L2_PLIVE]
    m = lambda r: [c.message for c in R[r].cells2]
    # row 7: NE S6 is the Sink -> NE freq found in Sink, FE in Source of the same row (column named)
    assert m(7)[0] == "PASS - found in H \u00b7 Sink NE Frequency (MHz) (Sink), Live row 10"
    assert m(7)[1].startswith("PASS - found in G \u00b7 Source NE Frequency (MHz) (Source), Live row 10")
    assert R[7].overall2 == "PASS"
    # row 10: NE/FE swapped in the database -> layer 1 FAIL, layer 2 PASS (found in Sink / Source)
    assert R[10].overall == "FAIL" and R[10].overall2 == "PASS" and "(Sink)" in m(10)[0]
    # row 9: band 80 vs 81 fails layer 1 only; layer 2 PASS
    assert R[9].overall == "FAIL" and R[9].overall2 == "PASS"
    # row 8: BW 55 vs 56 -> P vs Live fails on BW only
    assert m(8)[3] == "FAIL - frequencies match Live row 11, but BW correct is 56" and m(8)[2].startswith("PASS")
    # row 12: frequencies not on the link -> correct P is suggested from the paired Live row
    assert m(12)[0].startswith("FAIL - not in G") and m(12)[3] == ("FAIL - these frequencies are not on this link; correct is "
                                                                    "S11-S12_18056-19056_28 (from Live row 15)")
    # row 14: NE empty -> fails; FE found in the Sink
    assert m(14)[0] == "FAIL - NE frequency empty in the database" and m(14)[1].startswith("PASS - found in H")
    # not found link
    assert R[13].overall2 == "NOT FOUND" and m(13)[0].startswith("NOT FOUND") and m(13)[2].startswith("PASS")
    assert R[16].overall2 == "NO LINK NAME"
    assert res.cross[("FAIL", "PASS")] >= 2


def test_layer2_only_own_link(tmp_path):
    """The NE frequency exists on ANOTHER link only -> must FAIL (never compared with other links)."""
    db, live = tmp_path / "d.xlsx", tmp_path / "l.xlsx"
    make_db(db, [["H", "S", "A1", "B1", "A1-B1", 13, 56, 100, 200]])
    make_live(live, [live_row("A1", "B1", "13", "300", "400"), live_row("Q1", "Q2", "13", "100", "200")])
    R = by_row(L.compare(cfg(), *load(db, live)))
    assert R[5].cells2[0].verdict == "FAIL" and R[5].cells2[1].verdict == "FAIL" and R[5].overall2 == "FAIL"


def test_column_p_problems(tmp_path):
    db, live = tmp_path / "d.xlsx", tmp_path / "l.xlsx"
    make_db(db, [["H", "S", "A1", "B1", "A1-B1", 13, 56, 100, 200, "A1-B1_100-250_56"],      # P frequency differs from BE
                 ["H", "S", "A1", "B1", "A1-B1", 13, 56, 100, 200, "A1-B1_100-200_28"],      # P BW differs from BB
                 ["H", "S", "A1", "B1", "A1-B1", 13, 56, 100, 200, "garbage"],               # not readable
                 ["H", "S", "A1", "B1", "A1-B1", 13, 56, 100, 200, "X9-Y9_100-200_56"]])     # other link name
    make_live(live, [live_row("A1", "B1", "13", "100", "200")])
    R = by_row(L.compare(cfg(), *load(db, live)))
    assert R[5].cells2[2].message.startswith("FAIL - frequencies 100-250 but") and R[5].cells2[3].verdict == "FAIL"
    assert R[6].cells2[2].message.startswith("FAIL - BW 28 but") and R[6].cells2[3].message.endswith("BW correct is 56")
    assert R[7].cells2[2].message == "FAIL - column P is not in the form LINK_FREQ-FREQ_BW"
    assert "link 'X9-Y9' but" in R[8].cells2[2].message


def test_layer2_switches_and_fe_mode(files):
    c = cfg(); c.l2_enabled = False
    res = L.compare(c, *load(*files))
    assert res.l2_names == [L.L2_PDB, L.L2_PLIVE]
    c = cfg(); c.l2_enabled = c.p_enabled = False
    res = L.compare(c, *load(*files))
    assert res.l2_names == [] and all(r.overall2 == "" for r in res.rows)
    c = cfg(); c.l2_fe_mode = "sink"                     # FE always in the Sink column -> row 7 (NE = Sink) FE fails
    R = by_row(L.compare(c, *load(*files)))
    assert R[7].cells2[1].verdict == "FAIL"


def test_old_rules_file_gets_layer2_defaults(tmp_path):
    import yaml
    d = cfg().to_dict(); d.pop("layer2")
    (tmp_path / "u.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
    c, user = L.load_config(DEFAULT, tmp_path / "u.yaml")
    assert user and c.l2_enabled and c.p_enabled and c.p_column == "Mobily Link ID" and c.l2_fe_mode == "opposite"


def test_excel_layer2_columns(files, tmp_path):
    res, path = L.run_and_report(cfg(), *load(*files), str(tmp_path / "o"))
    ws = load_workbook(path)["Cross Check"]
    h1, h2 = [c.value for c in ws[1]], [c.value for c in ws[2]]
    assert h2[19] == "Overall" and h1[20] == "Layer 2 \u00b7 NE freq (Source or Sink)" and h2[20] == "Database\nH \u00b7 NE TX Frequency Channel"
    assert h2[32] == "Layer 2 Overall" and h2[33] == "Remarks"
    rows = list(ws.iter_rows(min_row=3, values_only=True))
    r7 = rows[2]
    assert r7[22].startswith("PASS - found in H") and r7[32] == "PASS"
