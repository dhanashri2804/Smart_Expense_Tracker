"""Dashboard, Expenses and Budget pages."""
import tkinter as tk
from datetime import date
from tkinter import ttk

import logic
from db import ValidationError
from ui_base import (FONT_B, FONT_H, Chart, Panel, labeled_combo, labeled_entry, make_table)


def today():
    return date.today().strftime("%Y-%m-%d")


def stat(parent, label, value, col, color=None):
    p = Panel(parent)
    p.grid(row=0, column=col, sticky="nsew", padx=4, pady=4)
    ttk.Label(p, text=label, style="Muted.TLabel").pack(anchor="w")
    lab = ttk.Label(p, text=value, style="Big.TLabel")
    if color:
        lab.configure(foreground=color)
    lab.pack(anchor="w")
    return p


def alert_bar(parent, app, text, level):
    color = {"warn": app.theme["warn"], "danger": app.theme["bad"], "over": app.theme["bad"]}.get(level)
    if not text or not color:
        return None
    tk.Label(parent, text=text, bg=app.theme["surface"], fg=app.theme["fg"], anchor="w", justify="left",
             padx=12, pady=8, highlightthickness=0, bd=0, font=("Segoe UI", 10, "bold"),
             wraplength=760).pack(fill="x", pady=4)
    return True


class DashboardView(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        db, uid, t = app.db, app.uid, app.theme
        items = db.expenses(uid)
        mk = today()[:7]
        month_items = [e for e in items if e["date"][:7] == mk]
        budget = db.budgets(uid).get(mk, 0)

        head = ttk.Frame(self)
        head.pack(fill="x", pady=(0, 6))
        ttk.Label(head, text=f"Hello, {app.user['name'].split()[0]}", style="Title.TLabel").pack(side="left")
        for text, cmd, style in (("Refresh", lambda: (app.db.run_recurring(uid), app.refresh(), app.toast("Dashboard refreshed")), "TButton"),
                                 ("Monthly budget", lambda: app.go("budget"), "TButton"),
                                 ("+ Add expense", self.add, "Accent.TButton")):
            ttk.Button(head, text=text, style=style, command=cmd).pack(side="right", padx=3)
        self.app = app

        _, _, _, level = logic.budget_status(budget, logic.total(month_items))
        text = logic.budget_status(budget, logic.total(month_items))[2]
        alert_bar(self, app, text, level)

        row = ttk.Frame(self)
        row.pack(fill="x")
        for c in range(4):
            row.columnconfigure(c, weight=1)
        n = len(items)
        stat(row, "Total spending", app.money(logic.total(items)), 0)
        stat(row, "Transactions", str(n), 1)
        stat(row, "Average expense", app.money(logic.total(items) / n if n else 0), 2)
        stat(row, "This month" + (f" of {app.money(budget)}" if budget else ""), app.money(logic.total(month_items)), 3)

        mid = ttk.Frame(self)
        mid.pack(fill="both", expand=True, pady=6)
        mid.columnconfigure(0, weight=1)
        mid.columnconfigure(1, weight=1)
        pie = Panel(mid)
        pie.grid(row=0, column=0, sticky="nsew", padx=4)
        ttk.Label(pie, text="Spending by category", style="Panel.TLabel", font=FONT_B).pack(anchor="w", pady=(0, 6))
        pie_chart = Chart(pie, t, width=430, height=240, money=app.money)
        pie_chart.pack()
        pie_chart.pie(logic.by_category(items))
        rec = Panel(mid)
        rec.grid(row=0, column=1, sticky="nsew", padx=4)
        ttk.Label(rec, text="Recent transactions", style="Panel.TLabel", font=FONT_B).pack(anchor="w", pady=(0, 6))
        wrap, tree = make_table(rec, ["Date", "Name", "Category", "Amount"], [80, 130, 90, 90], height=8, anchors=["w", "w", "w", "e"])
        wrap.pack(fill="both", expand=True)
        for e in items[:8]:
            tree.insert("", "end", values=(e["date"], e["name"], e["category"], app.money(e["amount"])))
        if not items:
            ttk.Label(rec, text="No expenses yet. Add your first one.", style="Muted.TLabel").pack(anchor="w", pady=6)

        quick = Panel(self)
        quick.pack(fill="x", padx=4, pady=4)
        ttk.Label(quick, text="Quick actions", style="Panel.TLabel", font=FONT_B).pack(anchor="w", pady=(0, 6))
        bar = ttk.Frame(quick, style="Panel.TFrame")
        bar.pack(anchor="w")
        for label, view in (("All expenses", "expenses"), ("Reports", "reports"), ("Savings goals", "savings"),
                            ("Smart insights", "insights"), ("Recurring", "recurring"), ("Export", "export")):
            ttk.Button(bar, text=label, command=lambda v=view: app.go(v)).pack(side="left", padx=3)

    def add(self):
        self.app.open_add = True
        self.app.go("expenses")


class ExpenseDialog(tk.Toplevel):
    """Add or edit one expense (features 9, 11, 21, 22, 23, 71, 78)."""

    def __init__(self, app, expense=None, on_done=None):
        super().__init__(app.root)
        self.app, self.expense, self.on_done = app, expense, on_done
        self.title("Edit expense" if expense else "Add new expense")
        self.configure(bg=app.theme["surface"])
        self.transient(app.root)
        body = Panel(self)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        e = expense or {}
        self.name = labeled_entry(body, "Name", 0, width=40)
        self.name.insert(0, e.get("name", ""))
        self.amount = labeled_entry(body, "Amount", 1)
        self.amount.insert(0, e.get("amount", ""))
        self.cat_var = tk.StringVar(value=e.get("category", "Food"))
        self.cat = labeled_combo(body, "Category", app.db.categories(app.uid), 2, var=self.cat_var)
        self.hint = ttk.Label(body, text="", style="Muted.TLabel")
        self.hint.grid(row=3, column=0, sticky="w", padx=6)
        self.date = labeled_entry(body, "Date (YYYY-MM-DD)", 4)
        self.date.insert(0, e.get("date", today()))
        self.note = labeled_entry(body, "Notes", 5, width=40)
        self.note.insert(0, e.get("note", ""))
        newcat = ttk.Frame(body, style="Panel.TFrame")
        newcat.grid(row=6, column=0, sticky="w", padx=6, pady=4)
        self.newcat = ttk.Entry(newcat, width=18)
        self.newcat.pack(side="left")
        ttk.Button(newcat, text="Add custom category", command=self.add_cat).pack(side="left", padx=6)
        self.err = ttk.Label(body, text="", style="Err.TLabel", wraplength=340)
        self.err.grid(row=7, column=0, sticky="w", padx=6)
        btns = ttk.Frame(body, style="Panel.TFrame")
        btns.grid(row=8, column=0, sticky="e", pady=6)
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="left", padx=4)
        ttk.Button(btns, text="Save changes" if expense else "Add expense", style="Accent.TButton", command=self.save).pack(side="left")
        self.name.bind("<FocusOut>", self.auto_category)
        self.bind("<Return>", lambda _e: self.save())
        self.name.focus_set()
        try:  # modal where the window manager allows it
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def auto_category(self, _e=None):
        if self.expense:
            return
        g = logic.guess_category(self.name.get())
        if g:
            self.cat_var.set(g)
            self.hint.configure(text=f"Category chosen automatically: {g}")

    def add_cat(self):
        try:
            self.app.db.add_category(self.app.uid, self.newcat.get())
            self.cat.configure(values=self.app.db.categories(self.app.uid))
            self.cat_var.set(self.newcat.get().strip())
            self.newcat.delete(0, "end")
            self.err.configure(text="")
        except ValidationError as ex:
            self.err.configure(text=str(ex))

    def save(self):
        db, uid = self.app.db, self.app.uid
        try:
            args = (self.name.get(), self.amount.get(), self.cat_var.get(), self.date.get().strip(), self.note.get())
            if self.expense:
                db.update_expense(uid, self.expense["id"], *args)
                self.app.toast("Expense updated")
            else:
                db.add_expense(uid, *args)
                self.app.toast("Expense added")
        except ValidationError as ex:
            self.err.configure(text=str(ex))
            return
        self.destroy()
        month = args[3][:7]
        b = db.budgets(uid).get(month, 0)
        if b and not self.expense:
            msg = logic.budget_status(b, logic.total(db.expenses(uid, month=month)))[2]
            if msg:
                self.app.toast(msg, 6000)
        (self.on_done or self.app.refresh)()


class ExpensesView(ttk.Frame):
    """List with search and filters (10, 12-19)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        head = ttk.Frame(self)
        head.pack(fill="x", pady=(0, 6))
        ttk.Label(head, text="Expenses", style="Title.TLabel").pack(side="left")
        ttk.Button(head, text="+ Add expense", style="Accent.TButton", command=self.add).pack(side="right")

        box = Panel(self)
        box.pack(fill="x", pady=4)
        for c in range(4):
            box.columnconfigure(c, weight=1)
        self.v = {k: tk.StringVar() for k in ("q", "cat", "from", "to", "month", "year", "min", "max")}
        self.sort = tk.StringVar(value="Newest first")
        years = sorted({e["date"][:4] for e in app.db.expenses(app.uid)}, reverse=True)
        labeled_entry(box, "Search name or notes", 0, 0, var=self.v["q"])
        labeled_combo(box, "Category", [""] + app.db.categories(app.uid), 0, 1, var=self.v["cat"])
        labeled_entry(box, "From date (YYYY-MM-DD)", 0, 2, var=self.v["from"])
        labeled_entry(box, "To date (YYYY-MM-DD)", 0, 3, var=self.v["to"])
        labeled_entry(box, "Month (YYYY-MM)", 1, 0, var=self.v["month"])
        labeled_combo(box, "Year", [""] + years, 1, 1, var=self.v["year"])
        labeled_entry(box, "Min amount", 1, 2, var=self.v["min"])
        labeled_entry(box, "Max amount", 1, 3, var=self.v["max"])
        labeled_combo(box, "Sort by", list(self.SORTS), 2, 0, var=self.sort)
        ttk.Button(box, text="Clear filters", command=self.clear).grid(row=2, column=1, sticky="w", padx=6)
        for var in (*self.v.values(), self.sort):
            var.trace_add("write", lambda *_: self.load())

        tab = Panel(self)
        tab.pack(fill="both", expand=True, pady=4)
        self.summary = ttk.Label(tab, text="", style="Muted.TLabel")
        self.summary.pack(anchor="w", pady=(0, 4))
        wrap, self.tree = make_table(tab, ["Date", "Name", "Category", "Notes", "Amount"], [90, 170, 110, 220, 100], height=14,
                                     anchors=["w", "w", "w", "w", "e"])
        wrap.pack(fill="both", expand=True)
        row = ttk.Frame(tab, style="Panel.TFrame")
        row.pack(anchor="e", pady=6)
        ttk.Button(row, text="Edit selected", command=self.edit).pack(side="left", padx=3)
        ttk.Button(row, text="Delete selected", style="Danger.TButton", command=self.delete).pack(side="left", padx=3)
        self.tree.bind("<Double-1>", lambda _e: self.edit())
        self.rows = {}
        self.load()
        if getattr(app, "open_add", False):
            app.open_add = False
            self.after(50, self.add)

    SORTS = {"Newest first": "date-desc", "Oldest first": "date-asc", "Highest amount": "amt-desc", "Lowest amount": "amt-asc"}

    @staticmethod
    def _num(s):
        try:
            return float(s) if str(s).strip() else None
        except ValueError:
            return None

    def load(self):
        v = {k: x.get().strip() for k, x in self.v.items()}
        items = self.app.db.expenses(self.app.uid, q=v["q"], category=v["cat"], date_from=v["from"], date_to=v["to"],
                                     month=v["month"], year=v["year"], min_amt=self._num(v["min"]), max_amt=self._num(v["max"]),
                                     sort=self.SORTS.get(self.sort.get(), "date-desc"))
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        for e in items:
            iid = self.tree.insert("", "end", values=(e["date"], e["name"], e["category"], e["note"], self.app.money(e["amount"])))
            self.rows[iid] = e
        self.summary.configure(text=f"{len(items)} expense(s), total {self.app.money(logic.total(items))}" if items
                               else "No expenses match. Add one or change the filters.")

    def clear(self):
        for var in self.v.values():
            var.set("")
        self.sort.set("Newest first")

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            self.app.toast("Select an expense first")
            return None
        return self.rows[sel[0]]

    def add(self):
        ExpenseDialog(self.app, None, self.app.refresh)

    def edit(self):
        e = self.selected()
        if e:
            ExpenseDialog(self.app, e, self.app.refresh)

    def delete(self):
        e = self.selected()
        if e and self.app.confirm(f"Delete '{e['name']}' ({self.app.money(e['amount'])})?"):
            self.app.db.delete_expense(self.app.uid, e["id"])
            self.app.toast("Expense deleted")
            self.load()


class BudgetView(ttk.Frame):
    """Set, track and review monthly budgets (34-42)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        db, uid = app.db, app.uid
        month = getattr(app, "budget_month", today()[:7])
        budgets = db.budgets(uid)
        spent = logic.total(db.expenses(uid, month=month))
        b = budgets.get(month, 0)
        pct, rem, text, level = logic.budget_status(b, spent)

        ttk.Label(self, text="Monthly budget", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        form = Panel(self)
        form.pack(fill="x", pady=4)
        for c in range(3):
            form.columnconfigure(c, weight=1)
        mv, av = tk.StringVar(value=month), tk.StringVar(value=f"{b:g}" if b else "")
        labeled_entry(form, "Month (YYYY-MM)", 0, 0, var=mv)
        labeled_entry(form, "Update budget amount" if b else "Set budget amount", 0, 1, var=av)
        err = ttk.Label(form, text="", style="Err.TLabel")
        err.grid(row=1, column=0, columnspan=3, sticky="w", padx=6)

        def show():
            app.budget_month = mv.get().strip() or today()[:7]
            app.refresh()

        def save():
            try:
                db.set_budget(uid, mv.get().strip(), av.get())
            except ValidationError as ex:
                err.configure(text=str(ex))
                return
            app.budget_month = mv.get().strip()
            app.toast("Budget saved")
            app.refresh()
        bf = ttk.Frame(form, style="Panel.TFrame")
        bf.grid(row=0, column=2, sticky="sw", padx=6, pady=6)
        ttk.Button(bf, text="Show month", command=show).pack(side="left", padx=3)
        ttk.Button(bf, text="Update budget" if b else "Set budget", style="Accent.TButton", command=save).pack(side="left")

        if b:
            row = ttk.Frame(self)
            row.pack(fill="x")
            for c in range(4):
                row.columnconfigure(c, weight=1)
            stat(row, "Budget", app.money(b), 0)
            stat(row, "Spent", app.money(spent), 1)
            stat(row, "Remaining", app.money(rem), 2, app.theme["bad"] if rem < 0 else app.theme["good"])
            stat(row, "Used", f"{pct:.0f}%", 3)
            pb = Panel(self)
            pb.pack(fill="x", pady=4)
            style = {"ok": "TProgressbar", "warn": "Warn.Horizontal.TProgressbar"}.get(level, "Bad.Horizontal.TProgressbar")
            ttk.Progressbar(pb, maximum=100, value=min(pct, 100), style=style).pack(fill="x")
            alert_bar(self, app, text, level)
        else:
            ttk.Label(self, text="No budget set for this month. Enter an amount above.").pack(anchor="w", padx=6)

        hist = Panel(self)
        hist.pack(fill="both", expand=True, pady=6)
        ttk.Label(hist, text="Budget history", style="Panel.TLabel", font=FONT_B).pack(anchor="w", pady=(0, 6))
        wrap, tree = make_table(hist, ["Month", "Budget", "Spent", "Remaining", "Status"], [90, 110, 110, 110, 110], height=8,
                                anchors=["w", "e", "e", "e", "w"])
        wrap.pack(fill="both", expand=True)
        months = sorted(set(budgets) | set(logic.months_back(6)), reverse=True)
        labels, spends = [], []
        for m in months:
            s = logic.total(db.expenses(uid, month=m))
            bb = budgets.get(m, 0)
            p, r, _, lv = logic.budget_status(bb, s)
            status = "No budget" if not bb else {"over": "Exceeded", "danger": "Near limit", "warn": "Near limit"}.get(lv, "On track")
            tree.insert("", "end", values=(m, app.money(bb) if bb else "-", app.money(s), app.money(r) if bb else "-", status))
        for m in logic.months_back(6):
            labels.append(m[2:])
            spends.append(logic.total(db.expenses(uid, month=m)))
        ch = Chart(hist, app.theme, width=560, height=200, money=app.money)
        ch.pack(pady=6)
        ch.bar(labels, spends)
