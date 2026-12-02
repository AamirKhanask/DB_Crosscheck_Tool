"""MW Live Report Check - a small, simple window: tab 1 "Live Check" (files + run + summary), tab 2 "Results"."""
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import paths
from core import live_check as LC
from core.engine import Cancelled
from core.header_detect import make_schema
from core.normalize import label_key
from core.reader import load_sheet, read_top_rows

APP_TITLE = "MW Live Report Check"
VERSION = "1.0"

# ---------------------------------------------------------------------------------------------- look
BG = "#F3F5F7"          # window
CARD = "#FFFFFF"
BORDER = "#D8DDE3"
TEXT = "#1F2933"
MUTED = "#5F6B7A"
ACCENT = "#1F5F99"
ACCENT_DARK = "#174C7A"
GREEN = "#1E7B34"
RED = "#B42318"
AMBER = "#8A5A00"
SEL = "#D6E6F5"
HEAD = "#EEF1F4"
FONT_CANDIDATES = ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Noto Sans", "DejaVu Sans", "Liberation Sans", "Arial")

ROLE_TITLE = {LC.ROLE_DB: "Filled customer database", LC.ROLE_LIVE: "MW Live Report"}
FILE_TYPES = [("Excel files", "*.xlsx *.xlsm *.xls"), ("All files", "*.*")]
FILTERS = ["Everything that is not PASS", "All rows", "Layer 1 FAIL", "Layer 1 PASS", "Link not found", "Cannot verify",
           "Layer 2 FAIL", "Layer 2 PASS", "Layer 1 FAIL but Layer 2 PASS", "FAIL in both layers"]
L2_SHORT = {LC.L2_NE: "L2 NE freq", LC.L2_FE: "L2 FE freq", LC.L2_PDB: "L2 P vs DB", LC.L2_PLIVE: "L2 P vs Live"}
VERDICT_COLOR = {LC.PASS: GREEN, LC.FAIL: RED, LC.NO_LIVE: AMBER, LC.NOT_FOUND: AMBER, LC.EMPTY: MUTED,
                 LC.O_NO_NAME: MUTED}


def open_path(p: str):
    try:
        if sys.platform.startswith("win"):
            os.startfile(p)                                   # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", p])
        else:
            subprocess.Popen(["xdg-open", p])
    except Exception as e:
        messagebox.showerror(APP_TITLE, f"Cannot open:\n{p}\n\n{e}")


# ---------------------------------------------------------------------------------------------- scrolling page
class ScrollPage(ttk.Frame):
    """A page that scrolls vertically when the window is smaller than its content (and only then)."""

    def __init__(self, parent):
        super().__init__(parent, style="Page.TFrame")
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, borderwidth=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.body = ttk.Frame(self.canvas, style="Page.TFrame")
        self._win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda _e: self._fit())
        self.canvas.bind("<Configure>", lambda _e: self._fit())
        self._bar = False
        for w in (self.canvas, self.body):
            w.bind("<Enter>", lambda _e: self._wheel(True))
            w.bind("<Leave>", lambda _e: self._wheel(False))

    def _fit(self):
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        need = self.body.winfo_reqheight()
        self.canvas.itemconfigure(self._win, width=cw, height=max(ch, need))
        self.canvas.configure(scrollregion=(0, 0, cw, max(ch, need)))
        bar = need > ch + 1
        if bar != self._bar:
            self._bar = bar
            if bar:
                self.vsb.grid(row=0, column=1, sticky="ns")
            else:
                self.vsb.grid_remove()
                self.canvas.yview_moveto(0)

    def _wheel(self, on: bool):
        if on:
            self.bind_all("<MouseWheel>", self._on_wheel)
            self.bind_all("<Button-4>", self._on_wheel)
            self.bind_all("<Button-5>", self._on_wheel)
        else:
            self.unbind_all("<MouseWheel>")
            self.unbind_all("<Button-4>")
            self.unbind_all("<Button-5>")

    def _on_wheel(self, e):
        if not self._bar:
            return
        w = self.winfo_containing(e.x_root, e.y_root)
        if isinstance(w, (ttk.Combobox, ttk.Treeview)):
            return
        n = -1 if getattr(e, "num", 0) == 4 else (1 if getattr(e, "num", 0) == 5 else (-1 if e.delta > 0 else 1))
        self.canvas.yview_scroll(n, "units")


# ---------------------------------------------------------------------------------------------- the app
class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        paths.prepare()
        self.settings = paths.load_settings()
        self.output_dir = self.settings.get("output_dir") or str(paths.DEFAULT_OUTPUT_DIR)
        try:
            self.cfg, _ = LC.load_config(paths.LIVE_CHECK_DEFAULT, paths.LIVE_CHECK_USER)
            self.cfg_error = ""
        except Exception as e:
            self.cfg, self.cfg_error = LC.LiveConfig(), str(e)
        self.files = {LC.ROLE_DB: "", LC.ROLE_LIVE: ""}
        self.sheets = {}           # role -> SheetData
        self.schemas = {}          # role -> FileSchema
        self.sheet_names = {}
        self.result = None
        self.report_path = ""
        self.busy = ""             # "" | "read" | "run"
        self.cancel_evt = threading.Event()
        self.q = queue.Queue()

        self._setup_scaling()
        self._setup_style()
        root.title(APP_TITLE)
        root.configure(bg=BG)
        self._place_window()
        root.report_callback_exception = self._tk_error
        root.protocol("WM_DELETE_WINDOW", self._close)

        root.rowconfigure(1, weight=1)
        root.columnconfigure(0, weight=1)
        self._build_header()
        self.nb = ttk.Notebook(root, style="App.TNotebook")
        self.nb.grid(row=1, column=0, sticky="nsew", padx=self.px(14), pady=(0, self.px(6)))
        self.page_check = ScrollPage(self.nb)
        self.page_res = ttk.Frame(self.nb, style="Page.TFrame", padding=self.px(12))
        self.nb.add(self.page_check, text="  Live Check  ")
        self.nb.add(self.page_res, text="  Results  ")
        self._build_check(self.page_check.body)
        self._build_results(self.page_res)
        self.statusbar = ttk.Label(root, text="Ready", style="Status.TLabel", anchor="w")
        self.statusbar.grid(row=2, column=0, sticky="ew")
        self._refresh()
        root.after(100, self._poll)
        if self.cfg_error:
            root.after(300, lambda: messagebox.showerror(APP_TITLE, self.cfg_error))

    # ------------------------------------------------------------------------------------------ look & size
    def _setup_scaling(self):
        try:
            dpi = self.root.winfo_fpixels("1i")
        except Exception:
            dpi = 96.0
        self.scale = max(1.0, dpi / 96.0)

    def px(self, n) -> int:
        return int(round(n * self.scale))

    def _setup_style(self):
        fams = set(tkfont.families(self.root))
        fam = next((f for f in FONT_CANDIDATES if f in fams), "TkDefaultFont")
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont", "TkTooltipFont"):
            try:
                tkfont.nametofont(name).configure(family=fam, size=10)
            except tk.TclError:
                pass
        self.f_base = tkfont.Font(family=fam, size=10)
        self.f_bold = tkfont.Font(family=fam, size=10, weight="bold")
        self.f_small = tkfont.Font(family=fam, size=9)
        self.f_title = tkfont.Font(family=fam, size=15, weight="bold")
        self.f_section = tkfont.Font(family=fam, size=11, weight="bold")
        self.f_big = tkfont.Font(family=fam, size=17, weight="bold")
        st = ttk.Style(self.root)
        st.theme_use("clam")
        pad = self.px(6)
        st.configure(".", background=BG, foreground=TEXT, font=self.f_base, bordercolor=BORDER, lightcolor=BG, darkcolor=BG,
                     troughcolor="#E6EAEE", focuscolor=SEL, selectbackground=SEL, selectforeground=TEXT)
        st.configure("Page.TFrame", background=BG)
        st.configure("Card.TFrame", background=CARD, bordercolor=BORDER, relief="solid", borderwidth=1)
        st.configure("Card.TLabel", background=CARD, foreground=TEXT)
        st.configure("CardBold.TLabel", background=CARD, foreground=TEXT, font=self.f_bold)
        st.configure("CardMuted.TLabel", background=CARD, foreground=MUTED, font=self.f_small)
        st.configure("Section.TLabel", background=CARD, foreground=TEXT, font=self.f_section)
        st.configure("Title.TLabel", background=BG, foreground=TEXT, font=self.f_title)
        st.configure("Sub.TLabel", background=BG, foreground=MUTED)
        st.configure("Page.TLabel", background=BG, foreground=TEXT)
        st.configure("PageMuted.TLabel", background=BG, foreground=MUTED, font=self.f_small)
        st.configure("Status.TLabel", background="#E6EAEE", foreground=MUTED, font=self.f_small, padding=(self.px(14), self.px(4)))
        st.configure("TButton", background="#F7F9FA", foreground=TEXT, padding=(self.px(12), self.px(5)), bordercolor=BORDER,
                     lightcolor="#F7F9FA", darkcolor="#F7F9FA", focusthickness=1)
        st.map("TButton", background=[("disabled", "#F1F3F5"), ("pressed", "#E3E8ED"), ("active", "#EAEEF2")],
               foreground=[("disabled", "#A0A8B2")])
        st.configure("Accent.TButton", background=ACCENT, foreground="#FFFFFF", bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT,
                     font=self.f_bold, padding=(self.px(18), self.px(7)))
        st.map("Accent.TButton", background=[("disabled", "#A9BCD0"), ("pressed", ACCENT_DARK), ("active", ACCENT_DARK)],
               foreground=[("disabled", "#F4F6F8")], bordercolor=[("active", ACCENT_DARK)])
        st.configure("TEntry", fieldbackground="#FFFFFF", padding=(self.px(6), self.px(4)), bordercolor=BORDER)
        st.map("TEntry", fieldbackground=[("readonly", "#FAFBFC")])
        st.configure("TCombobox", fieldbackground="#FFFFFF", padding=(self.px(6), self.px(3)), arrowsize=self.px(13))
        st.map("TCombobox", fieldbackground=[("readonly", "#FFFFFF")], selectbackground=[("readonly", "#FFFFFF")],
               selectforeground=[("readonly", TEXT)])
        self.root.option_add("*TCombobox*Listbox.font", self.f_base)
        self.root.option_add("*TCombobox*Listbox.selectBackground", SEL)
        self.root.option_add("*TCombobox*Listbox.selectForeground", TEXT)
        st.configure("App.TNotebook", background=BG, borderwidth=0, tabmargins=(0, self.px(4), 0, 0))
        st.configure("App.TNotebook.Tab", padding=(self.px(16), self.px(7)), background="#E4E8EC", foreground=MUTED,
                     font=self.f_bold, bordercolor=BORDER)
        st.map("App.TNotebook.Tab", background=[("selected", BG)], foreground=[("selected", ACCENT)],
               expand=[("selected", (0, 0, 0, 0))])
        st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor="#E6EAEE", bordercolor=BORDER,
                     lightcolor=ACCENT, darkcolor=ACCENT, thickness=self.px(10))
        rh = self.f_base.metrics("linespace") + self.px(8)
        st.configure("Treeview", background="#FFFFFF", fieldbackground="#FFFFFF", foreground=TEXT, rowheight=rh,
                     bordercolor=BORDER, font=self.f_base)
        st.map("Treeview", background=[("selected", SEL)], foreground=[("selected", TEXT)])
        st.configure("Treeview.Heading", background=HEAD, foreground=TEXT, font=self.f_bold, relief="flat",
                     padding=(self.px(6), self.px(5)), bordercolor=BORDER)
        st.map("Treeview.Heading", background=[("active", "#E2E7EC")])
        st.configure("TPanedwindow", background=BG)
        st.configure("Sash", sashthickness=self.px(7), gripcount=8, background="#E1E6EB")

    def _place_window(self):
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w = min(self.px(1080), int(sw * 0.88))
        h = min(self.px(700), int(sh * 0.85))
        self.root.minsize(min(self.px(820), int(sw * 0.9)), min(self.px(600), int(sh * 0.85)))
        self.root.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 3)}")

    def _tk_error(self, exc, val, tb):
        traceback.print_exception(exc, val, tb)
        messagebox.showerror(APP_TITLE, f"Unexpected error:\n{val}")

    # ------------------------------------------------------------------------------------------ header
    def _build_header(self):
        h = ttk.Frame(self.root, style="Page.TFrame", padding=(self.px(16), self.px(12), self.px(16), self.px(6)))
        h.grid(row=0, column=0, sticky="ew")
        h.columnconfigure(0, weight=1)
        ttk.Label(h, text=APP_TITLE, style="Title.TLabel").grid(row=0, column=0, sticky="w")
        sub = ttk.Label(h, text="Cross-checks a filled customer database against the MW Live Report. Both files are only read - "
                                "the result is saved as a new Excel file.", style="Sub.TLabel", justify="left")
        sub.grid(row=1, column=0, sticky="w")
        self._wrap(sub, h, 34)

    # ------------------------------------------------------------------------------------------ tab 1
    def _card(self, parent, title, row):
        outer = ttk.Frame(parent, style="Card.TFrame", padding=(self.px(16), self.px(12)))
        outer.grid(row=row, column=0, sticky="ew", padx=self.px(4), pady=(self.px(8), 0))
        outer.columnconfigure(1, weight=1)
        ttk.Label(outer, text=title, style="Section.TLabel").grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, self.px(8)))
        return outer

    def _wrap(self, label, parent, margin=40):
        """Labels wrap to the width they have (no clipped text at any window size)."""
        parent.bind("<Configure>", lambda e, l=label: l.configure(wraplength=max(self.px(200), e.width - self.px(margin))), add="+")

    def _build_check(self, page):
        page.columnconfigure(0, weight=1)
        page.configure(padding=(self.px(8), 0, self.px(8), self.px(12)))
        # ---- files
        c = self._card(page, "1   Select the two files", 0)
        self.v_path, self.v_sheet, self.cb_sheet, self.b_browse, self.lbl_file = {}, {}, {}, {}, {}
        r = 1
        for role in (LC.ROLE_DB, LC.ROLE_LIVE):
            ttk.Label(c, text=ROLE_TITLE[role], style="CardBold.TLabel").grid(row=r, column=0, columnspan=6, sticky="w")
            self.v_path[role], self.v_sheet[role] = tk.StringVar(), tk.StringVar()
            e = ttk.Entry(c, textvariable=self.v_path[role], state="readonly")
            e.grid(row=r + 1, column=0, columnspan=2, sticky="ew", pady=self.px(4))
            self.b_browse[role] = ttk.Button(c, text="Browse...", command=lambda ro=role: self.browse(ro))
            self.b_browse[role].grid(row=r + 1, column=2, padx=(self.px(8), self.px(14)))
            ttk.Label(c, text="Sheet", style="Card.TLabel").grid(row=r + 1, column=3, padx=(0, self.px(6)))
            cb = ttk.Combobox(c, textvariable=self.v_sheet[role], state="disabled", width=22)
            cb.grid(row=r + 1, column=4, sticky="e")
            cb.bind("<<ComboboxSelected>>", lambda _e, ro=role: self._sheet_changed(ro))
            self.cb_sheet[role] = cb
            self.lbl_file[role] = ttk.Label(c, text="Not selected", style="CardMuted.TLabel", justify="left")
            self.lbl_file[role].grid(row=r + 2, column=0, columnspan=6, sticky="w", pady=(0, self.px(10)))
            self._wrap(self.lbl_file[role], c)
            r += 3
        # ---- output
        c = self._card(page, "2   Where to save the result", 1)
        self.v_out = tk.StringVar(value=self.output_dir)
        ttk.Entry(c, textvariable=self.v_out, state="readonly").grid(row=1, column=0, columnspan=2, sticky="ew")
        self.b_out = ttk.Button(c, text="Change...", command=self.choose_output)
        self.b_out.grid(row=1, column=2, padx=(self.px(8), self.px(4)))
        ttk.Button(c, text="Open folder", command=lambda: self._open_dir(self.output_dir)).grid(row=1, column=3)
        # ---- run
        c = self._card(page, "3   Run the check", 2)
        c.columnconfigure(1, weight=0)
        c.columnconfigure(3, weight=1)
        self.b_run = ttk.Button(c, text="Run the check", style="Accent.TButton", command=self.run)
        self.b_run.grid(row=1, column=0, sticky="w")
        self.b_cancel = ttk.Button(c, text="Cancel", command=self.cancel, state="disabled")
        self.b_cancel.grid(row=1, column=1, padx=self.px(8))
        self.pbar = ttk.Progressbar(c, mode="determinate", maximum=100)
        self.pbar.grid(row=1, column=3, sticky="ew", padx=(self.px(8), self.px(8)))
        self.lbl_pct = ttk.Label(c, text="", style="Card.TLabel", width=5)
        self.lbl_pct.grid(row=1, column=4)
        self.lbl_run = ttk.Label(c, text="", style="CardMuted.TLabel", justify="left")
        self.lbl_run.grid(row=2, column=0, columnspan=6, sticky="w", pady=(self.px(8), 0))
        self._wrap(self.lbl_run, c)
        # ---- summary
        c = self._card(page, "4   Summary", 3)
        for i in range(5):
            c.columnconfigure(i, weight=1, uniform="tiles")
        self.tiles = {}
        specs = [("Layer 1", [("rows", "Rows checked", TEXT), ("p1", "PASS", GREEN), ("f1", "FAIL", RED),
                              ("nf", "Link not found", AMBER), ("cv", "Cannot verify", AMBER)]),
                 ("Layer 2  (extra verification)", [("p2", "PASS", GREEN), ("f2", "FAIL", RED), ("x", "Layer 1 FAIL but Layer 2 PASS", TEXT),
                                                    ("b", "FAIL in both layers", RED)])]
        r = 1
        for title, tiles in specs:
            ttk.Label(c, text=title, style="CardMuted.TLabel").grid(row=r, column=0, columnspan=5, sticky="w", pady=(self.px(4), 0))
            for i, (key, cap, color) in enumerate(tiles):
                t = tk.Frame(c, bg="#F7F9FA", highlightthickness=1, highlightbackground=BORDER)
                t.grid(row=r + 1, column=i, sticky="nsew", padx=(0 if i == 0 else self.px(6), 0), pady=self.px(4))
                v = tk.Label(t, text="-", font=self.f_big, fg=color, bg="#F7F9FA")
                v.pack(anchor="w", padx=self.px(10), pady=(self.px(6), 0))
                cl = tk.Label(t, text=cap, font=self.f_small, fg=MUTED, bg="#F7F9FA", justify="left", anchor="w")
                cl.pack(anchor="w", fill="x", padx=self.px(10), pady=(0, self.px(6)))
                t.bind("<Configure>", lambda e, l=cl: l.configure(wraplength=max(self.px(60), e.width - self.px(20))))
                self.tiles[key] = v
            r += 2
        self.lbl_sum = ttk.Label(c, text="Run the check to see the outcome here.", style="CardMuted.TLabel", justify="left")
        self.lbl_sum.grid(row=r, column=0, columnspan=5, sticky="w", pady=(self.px(6), self.px(8)))
        self._wrap(self.lbl_sum, c)
        bb = ttk.Frame(c, style="Card.TFrame", padding=0)
        bb.configure(style="Plain.TFrame")
        ttk.Style(self.root).configure("Plain.TFrame", background=CARD, borderwidth=0, relief="flat")
        bb.grid(row=r + 1, column=0, columnspan=5, sticky="w")
        self.b_xlsx = ttk.Button(bb, text="Open result Excel", style="Accent.TButton", state="disabled",
                                 command=lambda: self.report_path and open_path(self.report_path))
        self.b_xlsx.pack(side="left")
        self.b_view = ttk.Button(bb, text="View results", state="disabled", command=lambda: self.nb.select(self.page_res))
        self.b_view.pack(side="left", padx=self.px(8))

    # ------------------------------------------------------------------------------------------ tab 2
    def _build_results(self, page):
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)
        self.lbl_res = ttk.Label(page, text="No results yet - run the check on the Live Check tab.", style="Page.TLabel",
                                 font=self.f_small, justify="left")
        self.lbl_res.grid(row=0, column=0, sticky="w")
        self._wrap(self.lbl_res, page, 220)
        self.b_xlsx2 = ttk.Button(page, text="Open result Excel", state="disabled", command=lambda: self.report_path and open_path(self.report_path))
        self.b_xlsx2.grid(row=0, column=0, sticky="ne")
        bar = ttk.Frame(page, style="Page.TFrame")
        bar.grid(row=1, column=0, sticky="ew", pady=(self.px(8), self.px(6)))
        bar.columnconfigure(5, weight=1)
        ttk.Label(bar, text="Show", style="Page.TLabel").grid(row=0, column=0, padx=(0, self.px(6)))
        self.v_filter = tk.StringVar(value=FILTERS[0])
        cb = ttk.Combobox(bar, textvariable=self.v_filter, values=FILTERS, state="readonly", width=30)
        cb.grid(row=0, column=1)
        cb.bind("<<ComboboxSelected>>", lambda _e: self._render())
        ttk.Label(bar, text="Search link / site", style="Page.TLabel").grid(row=0, column=2, padx=(self.px(16), self.px(6)))
        self.v_search = tk.StringVar()
        es = ttk.Entry(bar, textvariable=self.v_search, width=20)
        es.grid(row=0, column=3)
        es.bind("<KeyRelease>", lambda _e: self._render_later())
        self.lbl_count = ttk.Label(bar, text="", style="PageMuted.TLabel")
        self.lbl_count.grid(row=0, column=4, padx=self.px(12))

        pw = ttk.PanedWindow(page, orient="vertical")
        pw.grid(row=2, column=0, sticky="nsew")
        top, bottom = ttk.Frame(pw, style="Page.TFrame"), ttk.Frame(pw, style="Page.TFrame")
        pw.add(top, weight=5)
        pw.add(bottom, weight=2)
        self.tree_wrap = top
        top.rowconfigure(0, weight=1)
        top.columnconfigure(0, weight=1)
        self.tree = None
        self._make_tree([c.name for c in self.cfg.active()], [L2_SHORT.get(n, n) for n in self.cfg.l2_names()])

        bottom.rowconfigure(1, weight=1)
        bottom.columnconfigure(0, weight=1)
        self.lbl_det = ttk.Label(bottom, text="Select a row above to see the database value next to the Live Report value.",
                                 style="PageMuted.TLabel", justify="left")
        self.lbl_det.grid(row=0, column=0, sticky="ew", pady=(self.px(6), self.px(3)))
        self._wrap(self.lbl_det, bottom, 20)
        cols = ("Check", "Database", "Live Report", "Live column", "Result")
        self.det = ttk.Treeview(bottom, columns=cols, show="headings", selectmode="browse", height=5)
        for col, w, st in zip(cols, (170, 150, 170, 270, 420), (False, False, False, False, True)):
            self.det.heading(col, text=col, anchor="w")
            self.det.column(col, width=self.px(w), minwidth=self.px(70), stretch=st, anchor="w")
        vs = ttk.Scrollbar(bottom, orient="vertical", command=self.det.yview)
        hs = ttk.Scrollbar(bottom, orient="horizontal", command=self.det.xview)
        self.det.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        self.det.grid(row=1, column=0, sticky="nsew")
        vs.grid(row=1, column=1, sticky="ns")
        hs.grid(row=2, column=0, sticky="ew")
        for k, col in VERDICT_COLOR.items():
            self.det.tag_configure(k, foreground=col)
        self.det.tag_configure("sep", background=HEAD)
        self._render_job = None

    def _make_tree(self, names1, names2):
        if self.tree is not None:
            for w in self.tree_wrap.winfo_children():
                w.destroy()
        cols = ["DB row", "Link", "Near End", "Far End", "Found in", "NE is"] + list(names1) + ["Layer 1"] + list(names2) + \
               (["Layer 2"] if names2 else [])
        widths = [76, 150, 92, 92, 86, 70] + [150] * len(names1) + [100] + [100] * len(names2) + ([100] if names2 else [])
        t = ttk.Treeview(self.tree_wrap, columns=cols, show="headings", selectmode="browse", height=12)
        for col, w in zip(cols, widths):
            t.heading(col, text=col, anchor="w")
            t.column(col, width=self.px(w), minwidth=self.px(50), stretch=False, anchor="w")
        vs = ttk.Scrollbar(self.tree_wrap, orient="vertical", command=t.yview)
        hs = ttk.Scrollbar(self.tree_wrap, orient="horizontal", command=t.xview)
        t.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        t.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        t.tag_configure(LC.O_FAIL, foreground=RED)
        t.tag_configure(LC.O_PASS, foreground=GREEN)
        t.tag_configure(LC.O_NOT_FOUND, foreground=AMBER)
        t.tag_configure(LC.O_UNVERIFIED, foreground=AMBER)
        t.tag_configure(LC.O_NO_NAME, foreground=MUTED)
        t.bind("<<TreeviewSelect>>", lambda _e: self._detail())
        self.tree = t

    # ------------------------------------------------------------------------------------------ background work
    def _start(self, kind, fn, done):
        self.busy = kind
        self.cancel_evt.clear()
        self._refresh()

        def work():
            try:
                out = fn(lambda p, m: self.q.put(("progress", p, m)), self.cancel_evt.is_set)
                self.q.put(("done", done, out, None))
            except BaseException as e:                    # noqa - reported in the window
                self.q.put(("done", done, None, e))

        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                if msg[0] == "progress":
                    _, p, m = msg
                    if self.busy == "run":
                        self.pbar["value"] = p
                        self.lbl_pct.configure(text=f"{int(p)}%")
                        self.lbl_run.configure(text=f"{m}   ({time.time() - self.t0:,.0f} s)", foreground=MUTED)
                    self.statusbar.configure(text=m)
                else:
                    _, done, out, err = msg
                    self.busy = ""
                    done(out, err)
                    self._refresh()
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    # ------------------------------------------------------------------------------------------ files
    def browse(self, role):
        start = str(Path(self.files[role]).parent) if self.files[role] else self.settings.get("last_folder", "")
        p = filedialog.askopenfilename(parent=self.root, title=f"Select the {ROLE_TITLE[role]}", filetypes=FILE_TYPES,
                                       initialdir=start or None)
        if p:
            self.settings["last_folder"] = str(Path(p).parent)
            paths.save_settings(self.settings)
            self.read(role, p, None)

    def _sheet_changed(self, role):
        if self.files[role] and self.v_sheet[role].get() and self.v_sheet[role].get() != getattr(self.schemas.get(role), "sheet", None):
            self.read(role, self.files[role], self.v_sheet[role].get())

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
        self.files[role] = path
        self.v_path[role].set(path)
        self.lbl_file[role].configure(text="Reading the file ...", foreground=AMBER)
        self.result = None

        def job(progress, cancel):
            progress(0, f"Reading {Path(path).name} ...")
            sh, names = (sheet, None) if sheet else self._pick_sheet(role, path)
            if names is None:
                names = self.sheet_names.get(role) or [sh]
            sd = load_sheet(path, sh, allow_xls=True)
            schema = make_schema(role, sd, is_template=(role == LC.ROLE_DB))
            return role, path, sh, names, sd, schema

        def done(out, err):
            if err is not None:
                self.sheets.pop(role, None)
                self.schemas.pop(role, None)
                self.lbl_file[role].configure(text=f"Cannot read this file: {err}", foreground=RED)
                self.statusbar.configure(text="Ready")
                return
            role_, path_, sh, names, sd, schema = out
            if self.files[role_] != path_:
                return                                   # another file was chosen meanwhile
            self.sheets[role_], self.schemas[role_], self.sheet_names[role_] = sd, schema, names
            self.statusbar.configure(text=f"Read {Path(path_).name}")

        self._start("read", job, done)

    def _file_status(self, role):
        sch = self.schemas.get(role)
        if sch is None:
            return
        sd = self.sheets[role]
        have = {label_key(c.label_id) for c in sch.columns}
        missing = [l for l in self.cfg.labels()[role] if label_key(l) not in have]
        last = sd.last_data_row()
        n = max(0, last - sch.data_first + 1) if last >= sch.data_first else 0
        self.cb_sheet[role].configure(values=self.sheet_names.get(role) or [sch.sheet])
        self.v_sheet[role].set(sch.sheet)
        if missing:
            self.lbl_file[role].configure(foreground=RED, text=(
                f"This sheet does not have the column(s) the check needs: {', '.join(missing[:6])}{' ...' if len(missing) > 6 else ''}. "
                "Choose the right file or sheet."))
        else:
            extra = ""
            if role == LC.ROLE_DB and sd.uncached_formulas:
                extra = (f"   Note: {sd.uncached_formulas:,} formula cells have no saved value - open the file in Excel, save it, "
                         "and select it again.")
            self.lbl_file[role].configure(foreground=GREEN if not extra else AMBER,
                                          text=f"OK  -  {n:,} rows, header on row {sch.header_last}, all needed columns found.{extra}")

    def choose_output(self):
        p = filedialog.askdirectory(parent=self.root, title="Save the result in", initialdir=self.output_dir)
        if p:
            self.output_dir = p
            self.v_out.set(p)
            self.settings["output_dir"] = p
            paths.save_settings(self.settings)

    def _open_dir(self, d):
        Path(d).mkdir(parents=True, exist_ok=True)
        open_path(d)

    def _ready(self):
        if self.cfg_error:
            return False, "The built-in logic could not be read (see the message)."
        if not all(r in self.schemas for r in (LC.ROLE_DB, LC.ROLE_LIVE)):
            return False, "Select both files."
        miss = LC.missing_labels(self.cfg, self.schemas[LC.ROLE_DB], self.schemas[LC.ROLE_LIVE])
        if miss[LC.ROLE_DB] or miss[LC.ROLE_LIVE]:
            return False, "A file is missing columns the check needs (see above)."
        return True, "Ready - press Run the check."

    def _refresh(self):
        busy = bool(self.busy)
        for role in (LC.ROLE_DB, LC.ROLE_LIVE):
            self.b_browse[role].configure(state="disabled" if busy else "normal")
            self.cb_sheet[role].configure(state="disabled" if (busy or role not in self.schemas) else "readonly")
            if role in self.schemas and not (busy and self.lbl_file[role].cget("text").startswith("Reading")):
                self._file_status(role)
        self.b_out.configure(state="disabled" if busy else "normal")
        ok, msg = self._ready()
        self.b_run.configure(state="normal" if (ok and not busy) else "disabled")
        self.b_cancel.configure(state="normal" if self.busy == "run" else "disabled")
        if self.busy != "run" and not (self.result and not busy and self.lbl_run.cget("text").startswith("Done")):
            self.lbl_run.configure(text=("Reading a file ..." if self.busy == "read" else msg),
                                   foreground=(GREEN if ok else MUTED) if not busy else AMBER)
        has = bool(self.report_path) and not busy
        for b in (self.b_xlsx, self.b_xlsx2):
            b.configure(state="normal" if has else "disabled")
        self.b_view.configure(state="normal" if (self.result and not busy) else "disabled")

    # ------------------------------------------------------------------------------------------ run
    def run(self):
        ok, msg = self._ready()
        if not ok:
            messagebox.showinfo(APP_TITLE, msg)
            return
        self.t0 = time.time()
        self.pbar["value"] = 0
        self.lbl_pct.configure(text="0%")
        self.report_path = ""
        cfg, out_dir = self.cfg.copy(), self.output_dir
        s, d = self.schemas, self.sheets

        def job(progress, cancel):
            return LC.run_and_report(cfg, s[LC.ROLE_DB], d[LC.ROLE_DB], s[LC.ROLE_LIVE], d[LC.ROLE_LIVE], out_dir, True, progress, cancel)

        self._start("run", job, self._run_done)

    def cancel(self):
        self.cancel_evt.set()
        self.lbl_run.configure(text="Cancelling ...", foreground=AMBER)

    def _run_done(self, out, err):
        if err is not None:
            self.pbar["value"] = 0
            self.lbl_pct.configure(text="")
            if isinstance(err, Cancelled):
                self.lbl_run.configure(text="Cancelled - nothing was saved.", foreground=AMBER)
            else:
                self.lbl_run.configure(text="Stopped - see the message.", foreground=RED)
                messagebox.showerror(APP_TITLE, str(err))
            self.statusbar.configure(text="Ready")
            return
        res, path = out
        self.result, self.report_path = res, path
        self.pbar["value"] = 100
        self.lbl_pct.configure(text="100%")
        secs = time.time() - self.t0
        o, o2 = res.overall, res.overall2
        vals = {"rows": len(res.rows), "p1": o[LC.O_PASS], "f1": o[LC.O_FAIL], "nf": o[LC.O_NOT_FOUND], "cv": o[LC.O_UNVERIFIED],
                "p2": o2[LC.O_PASS], "f2": o2[LC.O_FAIL], "x": res.cross[(LC.O_FAIL, LC.O_PASS)], "b": res.cross[(LC.O_FAIL, LC.O_FAIL)]}
        for k, v in vals.items():
            self.tiles[k].configure(text=f"{v:,}" if (res.l2_names or k in ("rows", "p1", "f1", "nf", "cv")) else "-")
        per = "    ".join(f"{n}: {c[LC.PASS]:,} pass / {c[LC.FAIL]:,} fail" for n, c in res.per_check.items())
        self.lbl_sum.configure(text=f"{per}\n{res.links_found:,} of {res.links_db:,} database links were found in the Live Report."
                                    + ("\n" + "\n".join(res.notes) if res.notes else "") + f"\nSaved: {path}", foreground=MUTED)
        self.lbl_run.configure(text=f"Done in {secs:,.0f} s.", foreground=GREEN)
        self.root.after(150, lambda: self.page_check.canvas.yview_moveto(1.0))      # bring the summary into view
        self.statusbar.configure(text=f"Result saved: {path}")
        self._make_tree([c.name for c in res.checks], [L2_SHORT.get(n, n) for n in res.l2_names])
        o2 = res.overall2
        l1 = (f"Layer 1:  {o[LC.O_PASS]:,} PASS   {o[LC.O_FAIL]:,} FAIL   {o[LC.O_NOT_FOUND]:,} not found   "
              f"{o[LC.O_UNVERIFIED]:,} cannot verify   ({len(res.rows):,} rows)")
        l2 = (f"Layer 2:  {o2[LC.O_PASS]:,} PASS   {o2[LC.O_FAIL]:,} FAIL   "
              f"(Layer 1 FAIL but Layer 2 PASS: {res.cross[(LC.O_FAIL, LC.O_PASS)]:,})") if res.l2_names else ""
        self.lbl_res.configure(text=l1 + ("\n" + l2 if l2 else ""))
        self.v_filter.set(FILTERS[0] if (o[LC.O_FAIL] or o[LC.O_NOT_FOUND] or o[LC.O_UNVERIFIED]) else "All rows")
        self._render()

    # ------------------------------------------------------------------------------------------ results
    def _render_later(self):
        if self._render_job:
            self.root.after_cancel(self._render_job)
        self._render_job = self.root.after(250, self._render)

    def _keep(self, rr) -> bool:
        f = self.v_filter.get()
        o1, o2 = rr.overall, rr.overall2
        return {"All rows": True, "Everything that is not PASS": not (o1 == LC.O_PASS and o2 in (LC.O_PASS, "")),
                "Layer 1 FAIL": o1 == LC.O_FAIL, "Layer 1 PASS": o1 == LC.O_PASS, "Link not found": o1 == LC.O_NOT_FOUND,
                "Cannot verify": o1 == LC.O_UNVERIFIED, "Layer 2 FAIL": o2 == LC.O_FAIL, "Layer 2 PASS": o2 == LC.O_PASS,
                "Layer 1 FAIL but Layer 2 PASS": o1 == LC.O_FAIL and o2 == LC.O_PASS,
                "FAIL in both layers": o1 == LC.O_FAIL and o2 == LC.O_FAIL}.get(f, True)

    def _render(self):
        self._render_job = None
        res = self.result
        if not res or self.tree is None:
            return
        self.tree.delete(*self.tree.get_children())
        q = self.v_search.get().strip().casefold()
        n = 0
        for i, rr in enumerate(res.rows):
            if not self._keep(rr) or (q and q not in f"{rr.name} {rr.ne} {rr.fe}".casefold()):
                continue
            n += 1
            c1 = ["PASS" if c.verdict == LC.PASS else (c.message.replace("FAIL - correct is ", "FAIL -> ") if c.verdict else "")
                  for c in rr.cells]
            c2 = [c.verdict for c in rr.cells2]
            found = f"{res.letter(LC.ROLE_LIVE, rr.found_in)} ({rr.found_in})" if rr.found_in else ""
            self.tree.insert("", "end", iid=str(i), tags=(rr.overall,),
                             values=[rr.db_row, rr.name, rr.ne, rr.fe, found, rr.side] + c1 + [rr.overall] + c2
                             + ([rr.overall2] if res.l2_names else []))
        self.lbl_count.configure(text=f"{n:,} row(s)")
        self.det.delete(*self.det.get_children())
        self.lbl_det.configure(text="Select a row above to see the database value next to the Live Report value.", foreground=MUTED)

    def _detail(self):
        sel = self.tree.selection()
        if not sel or not self.result:
            return
        res = self.result
        rr = res.rows[int(sel[0])]
        self.det.delete(*self.det.get_children())

        def colname(label):
            if not label:
                return ""
            let = res.letter(LC.ROLE_LIVE, label)
            return f"{let} - {label}" if let else label

        def add(name, c):
            self.det.insert("", "end", tags=(c.verdict,), values=(name, "" if c.db_raw is None else c.db_raw,
                                                                  "" if c.live_raw is None else c.live_raw, colname(c.live_label), c.message))
        self.det.insert("", "end", tags=("sep",), values=("Layer 1", "", "", "", rr.overall))
        for chk, c in zip(res.checks, rr.cells):
            add(chk.name, c)
        if res.l2_names:
            self.det.insert("", "end", tags=("sep",), values=("Layer 2", "", "", "", rr.overall2))
            for name, c in zip(res.l2_names, rr.cells2):
                add(name, c)
        bits = [f"Database row {rr.db_row}", f"link {rr.name}"]
        if rr.found_in:
            bits.append(f"found in Live column {res.letter(LC.ROLE_LIVE, rr.found_in)} ({rr.found_in}), Live row(s) "
                        f"{', '.join(map(str, rr.live_rows[:8]))}{' ...' if len(rr.live_rows) > 8 else ''}")
            bits.append(f"Near End {rr.ne} is the {rr.side} side")
        self.lbl_det.configure(text="    |    ".join(bits) + (f"\nNote: {rr.remark}" if rr.remark else ""),
                               foreground=AMBER if rr.remark else MUTED)

    # ------------------------------------------------------------------------------------------ close
    def _close(self):
        if self.busy == "run" and not messagebox.askyesno(APP_TITLE, "The check is still running. Stop it and close?"):
            return
        self.cancel_evt.set()
        self.root.destroy()


def main():
    if sys.platform.startswith("win"):
        try:                                               # sharp text on high-DPI screens
            import ctypes
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()
