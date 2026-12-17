"""Shared UI pieces: light/dark palettes, ttk styling, canvas charts, helper widgets."""
import math
import tkinter as tk
from tkinter import ttk

THEMES = {
    "light": dict(bg="#eef2f4", surface="#ffffff", surface2="#f5f8f9", fg="#14232b", muted="#5d727d",
                  line="#d9e2e7", accent="#0b7a75", accent_fg="#ffffff", good="#1b8a4b", warn="#b7791f", bad="#c53030",
                  series=["#0b7a75", "#e08a1e", "#4f6fd8", "#c2467a", "#7a9a1f", "#8a5cc4", "#d9534f", "#3a8fb7"]),
    "dark": dict(bg="#0e171b", surface="#16232a", surface2="#1b2b33", fg="#e6eef1", muted="#93a8b2",
                 line="#2a3d47", accent="#3cc1b8", accent_fg="#062624", good="#4cc784", warn="#e5b04f", bad="#f07575",
                 series=["#3cc1b8", "#f0a54a", "#8aa3f2", "#e774a5", "#a9c752", "#b48ae6", "#f08a85", "#6fb8dc"]),
}
FONT = ("Segoe UI", 10)
FONT_B = ("Segoe UI", 10, "bold")
FONT_H = ("Segoe UI", 16, "bold")
FONT_BIG = ("Segoe UI", 18, "bold")


def apply_theme(root, name):
    t = THEMES.get(name, THEMES["light"])
    root.configure(bg=t["bg"])
    s = ttk.Style(root)
    try:
        s.theme_use("clam")
    except tk.TclError:
        pass
    s.configure(".", background=t["bg"], foreground=t["fg"], font=FONT, fieldbackground=t["surface"], bordercolor=t["line"])
    s.configure("TFrame", background=t["bg"])
    s.configure("Panel.TFrame", background=t["surface"])
    s.configure("TLabel", background=t["bg"], foreground=t["fg"])
    s.configure("Panel.TLabel", background=t["surface"], foreground=t["fg"])
    s.configure("Muted.TLabel", background=t["surface"], foreground=t["muted"])
    s.configure("Title.TLabel", background=t["bg"], foreground=t["fg"], font=FONT_H)
    s.configure("Big.TLabel", background=t["surface"], foreground=t["fg"], font=FONT_BIG)
    s.configure("Err.TLabel", background=t["surface"], foreground=t["bad"])
    s.configure("TButton", background=t["surface2"], foreground=t["fg"], padding=(10, 5), borderwidth=1)
    s.map("TButton", background=[("active", t["line"])])
    s.configure("Accent.TButton", background=t["accent"], foreground=t["accent_fg"], font=FONT_B)
    s.map("Accent.TButton", background=[("active", t["accent"])])
    s.configure("Danger.TButton", background=t["bad"], foreground="#ffffff")
    s.configure("Nav.TButton", background=t["bg"], foreground=t["muted"], anchor="w", borderwidth=0, padding=(12, 7))
    s.map("Nav.TButton", background=[("active", t["surface2"])], foreground=[("active", t["fg"])])
    s.configure("NavOn.TButton", background=t["surface2"], foreground=t["accent"], anchor="w", borderwidth=0,
                padding=(12, 7), font=FONT_B)
    s.configure("TEntry", fieldbackground=t["surface"], foreground=t["fg"], insertcolor=t["fg"])
    s.configure("TCombobox", fieldbackground=t["surface"], foreground=t["fg"], arrowcolor=t["fg"])
    s.map("TCombobox", fieldbackground=[("readonly", t["surface"])])
    s.configure("TCheckbutton", background=t["surface"], foreground=t["fg"])
    s.configure("Treeview", background=t["surface"], fieldbackground=t["surface"], foreground=t["fg"], rowheight=26,
                bordercolor=t["line"])
    s.configure("Treeview.Heading", background=t["surface2"], foreground=t["muted"], font=FONT_B)
    s.map("Treeview", background=[("selected", t["accent"])], foreground=[("selected", t["accent_fg"])])
    s.configure("TProgressbar", troughcolor=t["surface2"], background=t["accent"], bordercolor=t["line"])
    s.configure("Warn.Horizontal.TProgressbar", troughcolor=t["surface2"], background=t["warn"])
    s.configure("Bad.Horizontal.TProgressbar", troughcolor=t["surface2"], background=t["bad"])
    s.configure("Good.Horizontal.TProgressbar", troughcolor=t["surface2"], background=t["good"])
    return t


class Panel(ttk.Frame):
    """A white card with padding."""

    def __init__(self, parent, **kw):
        super().__init__(parent, style="Panel.TFrame", padding=14, **kw)


class Scrolled(ttk.Frame):
    """Vertically scrollable container. Put children into `.body`."""

    def __init__(self, parent, theme):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, bg=theme["bg"], highlightthickness=0)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.body = ttk.Frame(self.canvas)
        self.win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self._bind_wheel())
        self.canvas.bind("<Leave>", lambda e: self._unbind_wheel())

    def _bind_wheel(self):
        self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units"))
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))

    def _unbind_wheel(self):
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.unbind_all(ev)


def labeled_entry(parent, label, row, col=0, width=22, var=None, show=None):
    f = ttk.Frame(parent, style="Panel.TFrame")
    f.grid(row=row, column=col, sticky="ew", padx=6, pady=4)
    ttk.Label(f, text=label, style="Muted.TLabel").pack(anchor="w")
    e = ttk.Entry(f, width=width, textvariable=var, show=show)
    e.pack(fill="x")
    return e


def labeled_combo(parent, label, values, row, col=0, width=20, var=None, state="readonly"):
    f = ttk.Frame(parent, style="Panel.TFrame")
    f.grid(row=row, column=col, sticky="ew", padx=6, pady=4)
    ttk.Label(f, text=label, style="Muted.TLabel").pack(anchor="w")
    c = ttk.Combobox(f, values=values, width=width, textvariable=var, state=state)
    c.pack(fill="x")
    return c


def make_table(parent, columns, widths=None, height=10, anchors=None):
    """Treeview with a vertical scrollbar. columns = list of header strings."""
    wrap = ttk.Frame(parent, style="Panel.TFrame")
    tree = ttk.Treeview(wrap, columns=columns, show="headings", height=height, selectmode="browse")
    for i, c in enumerate(columns):
        tree.heading(c, text=c)
        tree.column(c, width=(widths[i] if widths else 110), anchor=(anchors[i] if anchors else "w"), stretch=True)
    bar = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    tree.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")
    return wrap, tree


# ---------------- charts drawn on a tk.Canvas ----------------
def nice_max(m):
    if m <= 0:
        return 1
    p = 10 ** math.floor(math.log10(m))
    n = m / p
    return (1 if n <= 1 else 2 if n <= 2 else 5 if n <= 5 else 10) * p


def short(v):
    return f"{v / 1000:g}k" if v >= 1000 else f"{v:g}"


class Chart(tk.Canvas):
    """Pie, bar and line charts with hover tooltips. Call set_theme() after a theme change."""

    def __init__(self, parent, theme, width=420, height=240, money=lambda v: f"{v:,.2f}"):
        super().__init__(parent, width=width, height=height, bg=theme["surface"], highlightthickness=0)
        self.t, self.money = theme, money
        self._tip = None
        self._hover = {}

    def _clear(self):
        self.delete("all")
        self._hover = {}

    def _attach_tip(self, item, text):
        self._hover[item] = text
        self.tag_bind(item, "<Enter>", lambda e, i=item: self._show_tip(e, i))
        self.tag_bind(item, "<Leave>", lambda e: self.delete("tip"))

    def _show_tip(self, e, item):
        self.delete("tip")
        x, y = e.x + 12, max(14, e.y - 12)
        t = self.create_text(x, y, text=self._hover[item], anchor="w", fill=self.t["accent_fg"], font=FONT, tags="tip")
        x1, y1, x2, y2 = self.bbox(t)
        r = self.create_rectangle(x1 - 5, y1 - 3, x2 + 5, y2 + 3, fill=self.t["fg"], outline="", tags="tip")
        self.tag_lower(r, t)
        self.itemconfigure(t, fill=self.t["bg"])

    def empty(self, text="No data yet."):
        self._clear()
        self.create_text(int(self["width"]) / 2, int(self["height"]) / 2, text=text, fill=self.t["muted"], font=FONT)

    def pie(self, data):
        self._clear()
        tot = sum(v for _, v in data)
        if not tot:
            return self.empty()
        w, h = int(self["width"]), int(self["height"])
        r = min(h - 20, w * 0.45) / 2
        cx, cy = r + 14, h / 2
        start = 90.0
        for i, (name, v) in enumerate(data):
            ext = -v / tot * 360
            col = self.t["series"][i % 8]
            if abs(ext) >= 359.99:
                it = self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=col, outline=self.t["surface"])
            else:
                it = self.create_arc(cx - r, cy - r, cx + r, cy + r, start=start, extent=ext, fill=col,
                                     outline=self.t["surface"], width=2, style="pieslice")
            self._attach_tip(it, f"{name}: {self.money(v)} ({v / tot * 100:.1f}%)")
            start += ext
        lx, ly = cx + r + 22, max(14, cy - min(len(data), 9) * 11)
        for i, (name, v) in enumerate(data[:9]):
            self.create_rectangle(lx, ly + i * 22, lx + 11, ly + i * 22 + 11, fill=self.t["series"][i % 8], outline="")
            self.create_text(lx + 18, ly + i * 22 + 6, text=f"{name} {v / tot * 100:.0f}%", anchor="w", fill=self.t["fg"], font=FONT)

    def _axes(self, vals, left=52, bottom=28, top=12):
        w, h = int(self["width"]), int(self["height"])
        mx = nice_max(max(vals + [0]))
        for i in range(5):
            y = top + (h - top - bottom) * (1 - i / 4)
            self.create_line(left, y, w - 8, y, fill=self.t["line"])
            self.create_text(left - 6, y, text=short(mx * i / 4), anchor="e", fill=self.t["muted"], font=("Segoe UI", 8))
        return w, h, mx, left, bottom, top

    def bar(self, labels, vals, color=None):
        self._clear()
        if not any(vals):
            return self.empty()
        w, h, mx, left, bottom, top = self._axes(vals)
        n = len(vals)
        bw = (w - left - 12) / n
        for i, v in enumerate(vals):
            x0 = left + i * bw + bw * 0.15
            y0 = h - bottom - (h - top - bottom) * v / mx
            it = self.create_rectangle(x0, y0, x0 + bw * 0.7, h - bottom, fill=color or self.t["accent"], outline="")
            self._attach_tip(it, f"{labels[i]}: {self.money(v)}")
            self.create_text(x0 + bw * 0.35, h - bottom + 12, text=str(labels[i])[:8], fill=self.t["muted"], font=("Segoe UI", 8))

    def line(self, labels, vals, color=None):
        self._clear()
        if not any(vals):
            return self.empty()
        w, h, mx, left, bottom, top = self._axes(vals)
        n = len(vals)
        step = (w - left - 20) / (n - 1) if n > 1 else 0
        pts = [(left + 10 + i * step, h - bottom - (h - top - bottom) * v / mx) for i, v in enumerate(vals)]
        col = color or self.t["accent"]
        if n > 1:
            self.create_line(*[c for p in pts for c in p], fill=col, width=2.5)
        for i, (x, y) in enumerate(pts):
            it = self.create_oval(x - 4, y - 4, x + 4, y + 4, fill=col, outline=self.t["surface"])
            self._attach_tip(it, f"{labels[i]}: {self.money(vals[i])}")
            self.create_text(x, h - bottom + 12, text=str(labels[i])[:8], fill=self.t["muted"], font=("Segoe UI", 8))
