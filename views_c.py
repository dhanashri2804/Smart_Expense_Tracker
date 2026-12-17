"""Recurring, Export and Settings pages."""
import os
import tkinter as tk
from datetime import date
from tkinter import filedialog, ttk

import exporters
import logic
from db import ValidationError
from ui_base import FONT_B, Panel, labeled_combo, labeled_entry, make_table


def today():
    return date.today().strftime("%Y-%m-%d")


class RecurringView(ttk.Frame):
    """Rent, subscriptions and bills that add themselves (72)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        db, uid = app.db, app.uid
        ttk.Label(self, text="Recurring expenses", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text="Added automatically on their due date whenever the app opens or refreshes.").pack(anchor="w", pady=(0, 6))
        form = Panel(self)
        form.pack(fill="x", pady=4)
        for c in range(3):
            form.columnconfigure(c, weight=1)
        n, a, c, f, d = tk.StringVar(), tk.StringVar(), tk.StringVar(value="Bills"), tk.StringVar(value="monthly"), tk.StringVar(value=today())
        labeled_entry(form, "Name", 0, 0, var=n)
        labeled_entry(form, "Amount", 0, 1, var=a)
        labeled_combo(form, "Category", db.categories(uid), 0, 2, var=c)
        labeled_combo(form, "Repeats", ["daily", "weekly", "monthly", "yearly"], 1, 0, var=f)
        labeled_entry(form, "First date (YYYY-MM-DD)", 1, 1, var=d)
        err = ttk.Label(form, text="", style="Err.TLabel")
        err.grid(row=2, column=0, columnspan=3, sticky="w", padx=6)

        def add():
            try:
                db.add_recurring(uid, n.get(), a.get(), c.get(), f.get(), d.get().strip())
            except ValidationError as ex:
                err.configure(text=str(ex))
                return
            db.run_recurring(uid)
            app.refresh()
        ttk.Button(form, text="Add recurring", style="Accent.TButton", command=add).grid(row=1, column=2, sticky="se", padx=6, pady=6)

        box = Panel(self)
        box.pack(fill="both", expand=True, pady=4)
        wrap, tree = make_table(box, ["Name", "Category", "Repeats", "Next due", "Amount", "Active"], [140, 100, 80, 90, 100, 60], height=9,
                                anchors=["w", "w", "w", "w", "e", "w"])
        wrap.pack(fill="both", expand=True)
        rows = {}
        for r in db.recurring(uid):
            rows[tree.insert("", "end", values=(r["name"], r["category"], r["freq"], r["next_date"], app.money(r["amount"]),
                                                 "Yes" if r["active"] else "Paused"))] = r
        if not rows:
            ttk.Label(box, text="No recurring expenses yet.", style="Muted.TLabel").pack(anchor="w")

        def pick():
            sel = tree.selection()
            if not sel:
                app.toast("Select a recurring expense first")
                return None
            return rows[sel[0]]

        def toggle():
            r = pick()
            if r:
                db.toggle_recurring(r["id"])
                app.refresh()

        def remove():
            r = pick()
            if r and app.confirm(f"Remove '{r['name']}'?"):
                db.delete_recurring(r["id"])
                app.refresh()
        row = ttk.Frame(box, style="Panel.TFrame")
        row.pack(anchor="e", pady=6)
        ttk.Button(row, text="Pause / resume", command=toggle).pack(side="left", padx=3)
        ttk.Button(row, text="Remove", style="Danger.TButton", command=remove).pack(side="left", padx=3)


class ExportView(ttk.Frame):
    """Excel, CSV and PDF export, monthly reports and printing (56-60)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        ttk.Label(self, text="Export and download", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        p = Panel(self)
        p.pack(fill="x", pady=4)
        ttk.Label(p, text="All expenses", style="Panel.TLabel", font=FONT_B).pack(anchor="w", pady=(0, 6))
        row = ttk.Frame(p, style="Panel.TFrame")
        row.pack(anchor="w")
        ttk.Button(row, text="Excel (.xlsx)", style="Accent.TButton", command=lambda: self.export("xlsx")).pack(side="left", padx=3)
        ttk.Button(row, text="CSV", command=lambda: self.export("csv")).pack(side="left", padx=3)
        ttk.Button(row, text="Report (PDF)", command=lambda: self.export("pdf")).pack(side="left", padx=3)

        m = Panel(self)
        m.pack(fill="x", pady=4)
        ttk.Label(m, text="Monthly report", style="Panel.TLabel", font=FONT_B).pack(anchor="w", pady=(0, 6))
        self.month = tk.StringVar(value=today()[:7])
        row = ttk.Frame(m, style="Panel.TFrame")
        row.pack(anchor="w")
        ttk.Entry(row, width=12, textvariable=self.month).pack(side="left", padx=(0, 6))
        ttk.Button(row, text="Monthly PDF", style="Accent.TButton", command=lambda: self.export("pdf", month=True)).pack(side="left", padx=3)
        ttk.Button(row, text="Monthly CSV", command=lambda: self.export("csv", month=True)).pack(side="left", padx=3)
        ttk.Label(m, text="Month format: YYYY-MM", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

        pr = Panel(self)
        pr.pack(fill="x", pady=4)
        ttk.Label(pr, text="Print expense report", style="Panel.TLabel", font=FONT_B).pack(anchor="w", pady=(0, 6))
        ttk.Label(pr, text="Creates a PDF and opens it in your PDF viewer, where you can print it.", style="Muted.TLabel").pack(anchor="w")
        ttk.Button(pr, text="Print report", command=self.print_report).pack(anchor="w", pady=6)

    def _items(self, month=False):
        m = self.month.get().strip() if month else ""
        items = self.app.db.expenses(self.app.uid, month=m)
        if not items:
            self.app.toast("No expenses to export" + (" in that month." if month else " yet."))
        return items, m

    def _write(self, kind, path, items, title):
        cur = self.app.setting("currency")
        if kind == "csv":
            exporters.to_csv(items, path)
        elif kind == "xlsx":
            exporters.to_xlsx(items, path)
        else:
            exporters.to_pdf(items, path, title, self.app.user["name"], cur)

    def export(self, kind, month=False):
        items, m = self._items(month)
        if not items:
            return
        stem = f"monthly-report-{m}" if month else "expenses"
        path = filedialog.asksaveasfilename(parent=self.app.root, defaultextension="." + kind, initialfile=f"{stem}.{kind}",
                                            filetypes=[(kind.upper(), "*." + kind)])
        if not path:
            return
        try:
            self._write(kind, path, items, f"Monthly report {m}" if month else "Expense report")
            self.app.toast("Saved " + os.path.basename(path))
        except Exception as ex:
            self.app.error(f"Could not save the file: {ex}")

    def print_report(self):
        items, _ = self._items()
        if not items:
            return
        import tempfile
        path = os.path.join(tempfile.gettempdir(), "expense-report-print.pdf")
        try:
            self._write("pdf", path, items, "Expense report")
            exporters.open_for_printing(path)
        except Exception as ex:
            self.app.error(f"Could not open the report: {ex}")


class SettingsView(ttk.Frame):
    """Profile, password, theme, currency, reminder, backup and restore (3, 4, 6, 73-77, 80)."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        db, uid, u = app.db, app.uid, app.user
        ttk.Label(self, text="Settings", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        grid = ttk.Frame(self)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # profile
        p = Panel(grid)
        p.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        ttk.Label(p, text="Profile", style="Panel.TLabel", font=FONT_B).pack(anchor="w")
        ttk.Label(p, text=f"Username: {u['username']}", style="Muted.TLabel").pack(anchor="w", pady=4)
        nm, em = tk.StringVar(value=u["name"]), tk.StringVar(value=u["email"])
        self._entry(p, "Full name", nm)
        self._entry(p, "Email", em)
        perr = ttk.Label(p, text="", style="Err.TLabel")
        perr.pack(anchor="w")

        def save_profile():
            try:
                db.update_profile(uid, nm.get(), em.get())
            except ValidationError as ex:
                perr.configure(text=str(ex))
                return
            app.user = db.get_user(uid)
            app.toast("Profile saved")
            app.show_main()
        ttk.Button(p, text="Save profile", style="Accent.TButton", command=save_profile).pack(anchor="w", pady=6)

        # password
        w = Panel(grid)
        w.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        ttk.Label(w, text="Change password", style="Panel.TLabel", font=FONT_B).pack(anchor="w")
        old, new = tk.StringVar(), tk.StringVar()
        self._entry(w, "Current password", old, "*")
        self._entry(w, "New password", new, "*")
        werr = ttk.Label(w, text="", style="Err.TLabel")
        werr.pack(anchor="w")

        def change():
            try:
                db.change_password(uid, old.get(), new.get())
            except ValidationError as ex:
                werr.configure(text=str(ex))
                return
            old.set("")
            new.set("")
            werr.configure(text="")
            app.toast("Password changed")
        ttk.Button(w, text="Change password", style="Accent.TButton", command=change).pack(anchor="w", pady=6)

        # appearance
        a = Panel(grid)
        a.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        ttk.Label(a, text="Appearance and currency", style="Panel.TLabel", font=FONT_B).pack(anchor="w")
        theme = tk.StringVar(value="Dark mode" if app.setting("theme") == "dark" else "Light mode")
        cur = tk.StringVar(value=app.setting("currency"))
        for label, var, vals in (("Theme", theme, ["Light mode", "Dark mode"]), ("Currency", cur, ["Rs.", "$", "EUR", "GBP", "JPY"])):
            ttk.Label(a, text=label, style="Muted.TLabel").pack(anchor="w", pady=(6, 0))
            ttk.Combobox(a, values=vals, textvariable=var, state="readonly").pack(fill="x")

        def apply():
            db.set_setting(uid, "theme", "dark" if theme.get() == "Dark mode" else "light")
            db.set_setting(uid, "currency", cur.get())
            app.toast("Settings applied")
            app.show_main()
        ttk.Button(a, text="Apply", style="Accent.TButton", command=apply).pack(anchor="w", pady=8)

        # reminder
        r = Panel(grid)
        r.grid(row=1, column=1, sticky="nsew", padx=4, pady=4)
        ttk.Label(r, text="Daily reminder", style="Panel.TLabel", font=FONT_B).pack(anchor="w")
        on = tk.BooleanVar(value=app.setting("reminder") == "1")
        tm = tk.StringVar(value=app.setting("reminder_time"))
        ttk.Checkbutton(r, text="Remind me to log expenses", variable=on).pack(anchor="w", pady=6)
        self._entry(r, "Time (HH:MM, 24-hour)", tm)
        rerr = ttk.Label(r, text="", style="Err.TLabel")
        rerr.pack(anchor="w")

        def save_rem():
            t = tm.get().strip()
            try:
                hh, mm = t.split(":")
                assert len(t) == 5 and 0 <= int(hh) < 24 and 0 <= int(mm) < 60
            except (ValueError, AssertionError):
                rerr.configure(text="Enter the time as HH:MM, for example 20:00.")
                return
            db.set_setting(uid, "reminder", "1" if on.get() else "0")
            db.set_setting(uid, "reminder_time", t)
            db.set_setting(uid, "last_reminded", "")
            rerr.configure(text="")
            app.toast("Reminder saved (shown while the app is open)")
        ttk.Button(r, text="Save reminder", style="Accent.TButton", command=save_rem).pack(anchor="w", pady=6)

        # backup / restore
        b = Panel(grid)
        b.grid(row=2, column=0, sticky="nsew", padx=4, pady=4)
        ttk.Label(b, text="Backup and restore", style="Panel.TLabel", font=FONT_B).pack(anchor="w")
        ttk.Label(b, text="A backup holds every account on this computer.", style="Muted.TLabel").pack(anchor="w", pady=4)
        ttk.Button(b, text="Create backup", style="Accent.TButton", command=self.backup).pack(anchor="w", pady=3)
        ttk.Button(b, text="Restore from backup", command=self.restore).pack(anchor="w", pady=3)

        # danger zone
        z = Panel(grid)
        z.grid(row=2, column=1, sticky="nsew", padx=4, pady=4)
        ttk.Label(z, text="Danger zone", style="Panel.TLabel", font=FONT_B).pack(anchor="w")
        ttk.Button(z, text="Delete all my expenses", style="Danger.TButton", command=self.wipe).pack(anchor="w", pady=4)
        ttk.Button(z, text="Delete my account", style="Danger.TButton", command=self.drop).pack(anchor="w", pady=4)

    @staticmethod
    def _entry(parent, label, var, show=None):
        ttk.Label(parent, text=label, style="Muted.TLabel").pack(anchor="w", pady=(6, 0))
        ttk.Entry(parent, textvariable=var, show=show).pack(fill="x")

    def backup(self):
        path = filedialog.asksaveasfilename(parent=self.app.root, defaultextension=".db", initialfile=f"expense-backup-{today()}.db",
                                            filetypes=[("Backup", "*.db")])
        if path:
            try:
                self.app.db.backup_to(path)
                self.app.toast("Backup saved")
            except Exception as ex:
                self.app.error(f"Backup failed: {ex}")

    def restore(self):
        path = filedialog.askopenfilename(parent=self.app.root, filetypes=[("Backup", "*.db"), ("All files", "*.*")])
        if not path or not self.app.confirm("Restoring replaces all current data on this computer. Continue?"):
            return
        try:
            self.app.db.restore_from(path)
        except ValidationError as ex:
            self.app.error(str(ex))
            return
        self.app.toast("Backup restored. Please log in again.")
        self.app.logout()

    def wipe(self):
        if self.app.confirm("Delete ALL your expenses? This cannot be undone."):
            self.app.db.delete_all_expenses(self.app.uid)
            self.app.toast("All expenses deleted")

    def drop(self):
        if self.app.confirm("Delete your account and all its data? This cannot be undone."):
            self.app.db.delete_account(self.app.uid)
            self.app.logout()
