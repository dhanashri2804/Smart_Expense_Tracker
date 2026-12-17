"""Reports, Savings and Smart insights pages."""
import tkinter as tk
from datetime import date, datetime
from tkinter import ttk

import logic
from db import ValidationError
from ui_base import FONT_B, Chart, Panel, labeled_entry, make_table
from views_a import stat

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def heading(parent, text):
    ttk.Label(parent, text=text, style="Panel.TLabel", font=FONT_B).pack(anchor="w", pady=(0, 6))


def bullets(parent, lines, empty="Nothing to show yet."):
    if not lines:
        ttk.Label(parent, text=empty, style="Muted.TLabel").pack(anchor="w")
    for line in lines:
        ttk.Label(parent, text="• " + line, style="Panel.TLabel", wraplength=430, justify="left").pack(anchor="w", pady=2)


class ReportsView(ttk.Frame):
    """Daily, weekly, monthly and yearly reports plus analytics (43-55)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.period = getattr(app, "report_period", "monthly")
        self.kind = getattr(app, "report_chart", "bar")
        items = app.db.expenses(app.uid)
        head = ttk.Frame(self)
        head.pack(fill="x", pady=(0, 6))
        ttk.Label(head, text="Reports and analytics", style="Title.TLabel").pack(side="left")
        for p in ("yearly", "monthly", "weekly", "daily"):
            ttk.Button(head, text=p.capitalize(), style="Accent.TButton" if p == self.period else "TButton",
                       command=lambda p=p: self.set(period=p)).pack(side="right", padx=2)

        keys, labels, totals, counts = logic.buckets(items, self.period)
        main = Panel(self)
        main.pack(fill="x", pady=4)
        top = ttk.Frame(main, style="Panel.TFrame")
        top.pack(fill="x")
        ttk.Label(top, text=f"{self.period.capitalize()} expense report", style="Panel.TLabel", font=FONT_B).pack(side="left")
        for k, label in (("line", "Line chart"), ("bar", "Bar chart")):
            ttk.Button(top, text=label, style="Accent.TButton" if k == self.kind else "TButton",
                       command=lambda k=k: self.set(kind=k)).pack(side="right", padx=2)
        ch = Chart(main, app.theme, width=700, height=240, money=app.money)
        ch.pack(pady=6)
        (ch.bar if self.kind == "bar" else ch.line)(labels, totals)
        wrap, tree = make_table(main, ["Period", "Transactions", "Total"], [160, 110, 130], height=6, anchors=["w", "e", "e"])
        wrap.pack(fill="x")
        for k, c, v in zip(keys, counts, totals):
            tree.insert("", "end", values=(k, c, app.money(v)))

        cols = ttk.Frame(self)
        cols.pack(fill="x")
        cols.columnconfigure(0, weight=1)
        cols.columnconfigure(1, weight=1)
        scope = [e for e in items if self._in_scope(e, keys)]
        cat = Panel(cols)
        cat.grid(row=0, column=0, sticky="nsew", padx=(0, 4), pady=4)
        heading(cat, "Category-wise report")
        c1 = Chart(cat, app.theme, width=430, height=230, money=app.money)
        c1.pack()
        c1.pie(logic.by_category(scope))
        hl = Panel(cols)
        hl.grid(row=0, column=1, sticky="nsew", padx=(4, 0), pady=4)
        heading(hl, "Highest and lowest expense")
        if items:
            hi, lo = max(items, key=lambda e: e["amount"]), min(items, key=lambda e: e["amount"])
            bullets(hl, [f"Highest: {hi['name']} ({hi['category']}) {app.money(hi['amount'])} on {hi['date']}",
                         f"Lowest: {lo['name']} ({lo['category']}) {app.money(lo['amount'])} on {lo['date']}"])
            heading(hl, "")
            heading(hl, "Spending pattern by weekday")
            dow = logic.weekday_totals(items)
            c2 = Chart(hl, app.theme, width=430, height=170, money=app.money)
            c2.pack()
            c2.bar(DAYS, dow, app.theme["series"][2])
            ttk.Label(hl, text=f"You spend the most on {DAYS[dow.index(max(dow))]}s.", style="Muted.TLabel").pack(anchor="w")
        else:
            bullets(hl, [])

        cmp_ = Panel(self)
        cmp_.pack(fill="x", pady=4)
        cur_m, prev_m = logic.months_back(1)[0], logic.months_back(2)[0]
        heading(cmp_, f"Monthly spending comparison ({prev_m} vs {cur_m})")
        cur = dict(logic.by_category([e for e in items if e["date"][:7] == cur_m]))
        prev = dict(logic.by_category([e for e in items if e["date"][:7] == prev_m]))
        wrap, t2 = make_table(cmp_, ["Category", "Last month", "This month", "Change"], [150, 120, 120, 120], height=5, anchors=["w", "e", "e", "e"])
        wrap.pack(fill="x")
        for c in sorted(set(cur) | set(prev)):
            a, b = prev.get(c, 0), cur.get(c, 0)
            t2.insert("", "end", values=(c, app.money(a), app.money(b), ("+" if b - a > 0 else "") + app.money(b - a)))

        tr = Panel(self)
        tr.pack(fill="x", pady=4)
        heading(tr, "Expense trend analysis")
        mk, ml, mt, _ = logic.buckets(items, "monthly")
        ttk.Label(tr, text=logic.trend(mt[-6:])[2], style="Panel.TLabel").pack(anchor="w", pady=(0, 4))
        c3 = Chart(tr, app.theme, width=700, height=220, money=app.money)
        c3.pack()
        c3.line(ml, mt, app.theme["series"][1])

    @staticmethod
    def _in_scope(e, keys):
        d = e["date"]
        if len(keys[0]) == 4:
            return d[:4] in keys
        if len(keys[0]) == 7:
            return d[:7] in keys
        if keys and keys[0] <= d:
            return d >= keys[0]
        return False

    def set(self, period=None, kind=None):
        if period:
            self.app.report_period = period
        if kind:
            self.app.report_chart = kind
        self.app.refresh()


class SavingsView(ttk.Frame):
    """Goals, contributions and monthly savings summary (61-64)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        db, uid = app.db, app.uid
        ttk.Label(self, text="Savings goals", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        form = Panel(self)
        form.pack(fill="x", pady=4)
        for c in range(4):
            form.columnconfigure(c, weight=1)
        n, t, d = (tk.StringVar() for _ in range(3))
        labeled_entry(form, "Goal name", 0, 0, var=n)
        labeled_entry(form, "Target amount", 0, 1, var=t)
        labeled_entry(form, "Target date (YYYY-MM-DD, optional)", 0, 2, var=d)
        err = ttk.Label(form, text="", style="Err.TLabel")
        err.grid(row=1, column=0, columnspan=4, sticky="w", padx=6)

        def create():
            try:
                db.add_goal(uid, n.get(), t.get(), d.get().strip())
            except ValidationError as ex:
                err.configure(text=str(ex))
                return
            app.toast("Goal created")
            app.refresh()
        ttk.Button(form, text="Create goal", style="Accent.TButton", command=create).grid(row=0, column=3, sticky="se", padx=6, pady=6)

        goals = db.goals(uid)
        if not goals:
            ttk.Label(self, text="No goals yet. Create one above.").pack(anchor="w", padx=6, pady=6)
        for g in goals:
            p = Panel(self)
            p.pack(fill="x", pady=4)
            done = g["saved"] >= g["target"]
            pct = min(100, g["saved"] / g["target"] * 100)
            top = ttk.Frame(p, style="Panel.TFrame")
            top.pack(fill="x")
            ttk.Label(top, text=g["name"], style="Panel.TLabel", font=FONT_B).pack(side="left")
            status = "Completed" if done else "In progress" if g["saved"] > 0 else "Not started"
            ttk.Label(top, text=status, foreground=app.theme["good"] if done else app.theme["muted"], style="Panel.TLabel").pack(side="right")
            ttk.Label(p, text=f"Target {app.money(g['target'])}" + (f" by {g['deadline']}" if g["deadline"] else ""), style="Muted.TLabel").pack(anchor="w")
            ttk.Progressbar(p, maximum=100, value=pct, style="Good.Horizontal.TProgressbar" if done else "TProgressbar").pack(fill="x", pady=6)
            ttk.Label(p, text=f"{app.money(g['saved'])} saved ({pct:.0f}%), " + ("goal reached" if done else f"{app.money(g['target'] - g['saved'])} to go"),
                      style="Panel.TLabel").pack(anchor="w")
            if not done and g["deadline"]:
                try:
                    months = max(1, round((datetime.strptime(g["deadline"], "%Y-%m-%d").date() - date.today()).days / 30.4))
                    ttk.Label(p, text=f"Save about {app.money((g['target'] - g['saved']) / months)} per month to finish on time.",
                              style="Muted.TLabel").pack(anchor="w")
                except ValueError:
                    pass
            row = ttk.Frame(p, style="Panel.TFrame")
            row.pack(anchor="w", pady=(6, 0))
            amt = ttk.Entry(row, width=12)
            amt.pack(side="left", padx=(0, 6))

            def add(g=g, amt=amt):
                try:
                    db.add_contribution(g["id"], amt.get())
                except ValidationError as ex:
                    app.error(str(ex))
                    return
                app.toast("Savings added")
                app.refresh()

            def remove(g=g):
                if app.confirm(f"Delete the goal '{g['name']}'?"):
                    db.delete_goal(g["id"])
                    app.refresh()
            ttk.Button(row, text="Add savings", command=add).pack(side="left", padx=3)
            ttk.Button(row, text="Delete goal", command=remove).pack(side="left", padx=3)

        s = Panel(self)
        s.pack(fill="x", pady=6)
        heading(s, "Monthly savings summary")
        wrap, tree = make_table(s, ["Month", "Budget", "Spent", "Unspent", "Added to goals"], [90, 110, 110, 110, 120], height=6,
                                anchors=["w", "e", "e", "e", "e"])
        wrap.pack(fill="x")
        budgets = db.budgets(uid)
        for m in reversed(logic.months_back(6)):
            spent = logic.total(db.expenses(uid, month=m))
            b = budgets.get(m, 0)
            added = sum(c["amount"] for g in goals for c in g["contribs"] if c["date"][:7] == m)
            tree.insert("", "end", values=(m, app.money(b) if b else "-", app.money(spent), app.money(b - spent) if b else "-", app.money(added)))


class InsightsView(ttk.Frame):
    """Rule-based smart features that run on this computer (65-71)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        db, uid = app.db, app.uid
        items = db.expenses(uid)
        r = logic.smart_report(items, db.goals(uid))
        ttk.Label(self, text="Smart insights", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text="Generated on this computer from your own expenses. They improve as you add more data.").pack(anchor="w", pady=(0, 6))
        if len(items) < 3:
            ttk.Label(self, text="Add at least 3 expenses to unlock insights.", foreground=app.theme["warn"]).pack(anchor="w", padx=6)
        grid = ttk.Frame(self)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)
        cards = [("Expense insights", r["insights"]), ("Spending patterns", r["patterns"]),
                 ("Unusual expenses", [f"{e['name']} on {e['date']} ({app.money(e['amount'])}): {why}" for e, why in r["unusual"]]),
                 ("Future expense prediction", r["forecast"])]
        for i, (title, lines) in enumerate(cards):
            p = Panel(grid)
            p.grid(row=i // 2, column=i % 2, sticky="nsew", padx=4, pady=4)
            heading(p, title)
            bullets(p, lines)
        b = Panel(grid)
        b.grid(row=2, column=0, sticky="nsew", padx=4, pady=4)
        heading(b, "Personalized budget suggestion")
        if r["budget"]:
            bullets(b, [f"Suggested monthly budget: {app.money(r['budget']['total'])}, about 5% below your recent average."] +
                    [f"{c}: {app.money(v)}" for c, v in r["budget"]["cats"]])

            def use():
                db.set_budget(uid, date.today().strftime("%Y-%m"), max(1, r["budget"]["total"]))
                app.toast("Budget set for this month")
                app.go("budget")
            ttk.Button(b, text="Use as this month's budget", command=use).pack(anchor="w", pady=6)
        else:
            bullets(b, [])
        s = Panel(grid)
        s.grid(row=2, column=1, sticky="nsew", padx=4, pady=4)
        heading(s, "Smart saving recommendations")
        bullets(s, r["saving"])

        other = [e for e in items if e["category"] == "Other" and logic.guess_category(e["name"])]
        a = Panel(self)
        a.pack(fill="x", pady=4, padx=4)
        heading(a, "Automatic categorization")
        ttk.Label(a, text='New expenses are categorized from their names as you type (for example "Swiggy dinner" becomes Food).',
                  style="Muted.TLabel").pack(anchor="w")
        if other:
            def recat():
                for e in other:
                    db.update_expense(uid, e["id"], e["name"], e["amount"], logic.guess_category(e["name"]), e["date"], e["note"])
                app.toast("Categories updated")
                app.refresh()
            ttk.Label(a, text=f"{len(other)} expense(s) in 'Other' can be categorized automatically.", style="Panel.TLabel").pack(anchor="w", pady=4)
            ttk.Button(a, text="Re-categorize now", command=recat).pack(anchor="w")
        else:
            ttk.Label(a, text="None of your 'Other' expenses need a better category.", style="Muted.TLabel").pack(anchor="w", pady=4)
