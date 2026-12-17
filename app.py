"""Main window: login screens, sidebar navigation, toast messages and the daily reminder."""
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from db import Database, ValidationError
from ui_base import FONT_H, Panel, Scrolled, apply_theme, labeled_entry
from views_a import BudgetView, DashboardView, ExpensesView
from views_b import InsightsView, ReportsView, SavingsView
from views_c import ExportView, RecurringView, SettingsView

NAV = [("dashboard", "Dashboard", DashboardView), ("expenses", "Expenses", ExpensesView),
       ("budget", "Budget", BudgetView), ("reports", "Reports", ReportsView),
       ("savings", "Savings", SavingsView), ("insights", "Smart insights", InsightsView),
       ("recurring", "Recurring", RecurringView), ("export", "Export", ExportView),
       ("settings", "Settings", SettingsView)]


class App:
    def __init__(self, root, db=None):
        self.root = root
        self.db = db or Database()
        self.uid = None
        self.user = None
        self.view_name = "dashboard"
        self.theme = apply_theme(root, "light")
        root.title("Smart Expense Tracker")
        root.geometry("1120x720")
        root.minsize(900, 600)
        self.toast_label = None
        self.show_auth("login")
        self.root.after(30_000, self._reminder_tick)

    # ---------- helpers used by every view ----------
    def setting(self, key):
        return self.db.get_setting(self.uid, key)

    def money(self, n):
        return f"{self.setting('currency')} {n:,.2f}"

    def error(self, msg):
        messagebox.showerror("Please check", msg, parent=self.root)

    def confirm(self, msg):
        return messagebox.askyesno("Confirm", msg, parent=self.root)

    def toast(self, msg, ms=2800):
        if self.toast_label is not None:
            self.toast_label.destroy()
        self.toast_label = tk.Label(self.root, text=msg, bg=self.theme["fg"], fg=self.theme["bg"], padx=14, pady=7,
                                    font=("Segoe UI", 10))
        self.toast_label.place(relx=0.5, rely=0.96, anchor="s")
        lab = self.toast_label
        self.root.after(ms, lambda: lab.destroy() if lab is self.toast_label and lab.winfo_exists() else None)

    def clear(self):
        for w in self.root.winfo_children():
            w.destroy()
        self.toast_label = None

    # ---------- auth screens ----------
    def show_auth(self, mode):
        self.clear()
        self.theme = apply_theme(self.root, "light")
        outer = ttk.Frame(self.root)
        outer.pack(expand=True)
        ttk.Label(outer, text="Smart Expense Tracker", style="Title.TLabel").pack(anchor="w", pady=(0, 2))
        ttk.Label(outer, text="Track spending, stay inside your budget and reach your savings goals.").pack(anchor="w", pady=(0, 10))
        card = Panel(outer)
        card.pack(fill="x")
        card.columnconfigure(0, weight=1)
        title = {"login": "Log in", "register": "Create account", "reset": "Reset password"}[mode]
        ttk.Label(card, text=title, style="Panel.TLabel", font=FONT_H).grid(row=0, column=0, sticky="w", padx=6, pady=(0, 6))
        f = {}
        fields = {"login": [("username", "Username", None), ("password", "Password", "*")],
                  "register": [("username", "Username", None), ("name", "Full name", None), ("email", "Email", None),
                               ("password", "Password (min 6 characters)", "*"), ("question", "Security question", None),
                               ("answer", "Answer", None)],
                  "reset": [("username", "Username", None), ("answer", "Security answer", None), ("password", "New password", "*")]}[mode]
        r = 1
        for key, label, show in fields:
            f[key] = labeled_entry(card, label, r, show=show, width=36)
            r += 1
        qlabel = None
        if mode == "reset":
            qlabel = ttk.Label(card, text="Enter your username, then press Tab to see your question.", style="Muted.TLabel", wraplength=320)
            qlabel.grid(row=r, column=0, sticky="w", padx=6)
            r += 1

            def show_q(_e=None):
                q = self.db.security_question(f["username"].get())
                qlabel.configure(text=("Question: " + q) if q else "No account with that username.")
            f["username"].bind("<FocusOut>", show_q)
        err = ttk.Label(card, text="", style="Err.TLabel", wraplength=320)
        err.grid(row=r + 1, column=0, sticky="w", padx=6)

        def submit(_e=None):
            try:
                g = {k: v.get().strip() if k != "password" else v.get() for k, v in f.items()}
                if mode == "login":
                    self.finish_login(self.db.login(g["username"], g["password"]))
                elif mode == "register":
                    uid = self.db.register(g["username"], g["name"], g["email"], g["password"], g["question"], g["answer"])
                    self.finish_login(self.db.get_user(uid))
                else:
                    self.db.reset_password(g["username"], g["answer"], g["password"])
                    self.show_auth("login")
                    self.toast("Password reset. Log in with your new password.")
            except ValidationError as ex:
                err.configure(text=str(ex))
        ttk.Button(card, text={"login": "Log in", "register": "Register", "reset": "Reset password"}[mode],
                   style="Accent.TButton", command=submit).grid(row=r, column=0, sticky="ew", padx=6, pady=8)
        self.root.bind("<Return>", submit)
        links = ttk.Frame(outer)
        links.pack(anchor="w", pady=8)
        if mode != "login":
            ttk.Button(links, text="Back to login", command=lambda: self.show_auth("login")).pack(side="left", padx=2)
        else:
            ttk.Button(links, text="Create account", command=lambda: self.show_auth("register")).pack(side="left", padx=2)
            ttk.Button(links, text="Forgot password?", command=lambda: self.show_auth("reset")).pack(side="left", padx=2)
        ttk.Label(outer, text="Data stays on this computer, kept separately for each user.").pack(anchor="w")

    def finish_login(self, user):
        self.user, self.uid = user, user["id"]
        self.root.unbind("<Return>")
        n = self.db.run_recurring(self.uid)
        self.show_main("dashboard")
        if n:
            self.toast(f"{n} recurring expense(s) added")
        self._reminder_tick(reschedule=False)

    def logout(self):
        self.user = self.uid = None
        self.show_auth("login")

    # ---------- main layout ----------
    def show_main(self, view=None):
        self.view_name = view or self.view_name
        self.clear()
        self.theme = apply_theme(self.root, self.setting("theme"))
        wrap = ttk.Frame(self.root)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        side = ttk.Frame(wrap, width=190)
        side.pack(side="left", fill="y", padx=(0, 12))
        ttk.Label(side, text="Expense Tracker", font=FONT_H, foreground=self.theme["accent"]).pack(anchor="w", padx=8, pady=(0, 10))
        for key, label, _ in NAV:
            ttk.Button(side, text=label, style="NavOn.TButton" if key == self.view_name else "Nav.TButton",
                       command=lambda k=key: self.go(k)).pack(fill="x", pady=1)
        ttk.Button(side, text=f"Log out ({self.user['name'].split()[0]})", style="Nav.TButton",
                   command=self.logout).pack(fill="x", pady=(14, 0))
        self.content = ttk.Frame(wrap)
        self.content.pack(side="left", fill="both", expand=True)
        self.render_view()

    def go(self, view):
        self.view_name = view
        self.show_main()

    def render_view(self):
        for w in self.content.winfo_children():
            w.destroy()
        cls = {k: c for k, _, c in NAV}[self.view_name]
        scroller = Scrolled(self.content, self.theme)
        scroller.pack(fill="both", expand=True)
        try:
            cls(scroller.body, self).pack(fill="both", expand=True)
        except Exception as ex:  # keep the app alive if one page fails
            ttk.Label(scroller.body, text=f"This page could not load: {ex}", style="Err.TLabel").pack(padx=10, pady=10)

    def refresh(self):
        """Redraw the current page (keeps the sidebar)."""
        self.render_view()

    # ---------- daily reminder ----------
    def _reminder_tick(self, reschedule=True):
        try:
            if self.uid and self.setting("reminder") == "1":
                now = datetime.now()
                today = now.strftime("%Y-%m-%d")
                if now.strftime("%H:%M") >= self.setting("reminder_time") and self.setting("last_reminded") != today:
                    self.db.set_setting(self.uid, "last_reminded", today)
                    has = bool(self.db.expenses(self.uid, date_from=today, date_to=today))
                    self.toast("Daily reminder: review today's spending" if has else "Daily reminder: log today's expenses", 8000)
                    self.root.bell()
        finally:
            if reschedule:
                self.root.after(30_000, self._reminder_tick)
