"""Smoke test of every page using a recording stand-in for tkinter (real tkinter not needed).
Catches NameErrors, bad arguments and logic slips. It does not check pixels. Run: python test_ui_stub.py"""
import os, sys, tempfile, types
from datetime import date, timedelta
os.environ["EXPENSE_TRACKER_HOME"] = tempfile.mkdtemp()

class Var:
    def __init__(self, master=None, value=""): self.v = value; self.cbs = []
    def get(self): return self.v
    def set(self, v): self.v = v; [cb() for cb in self.cbs]
    def trace_add(self, mode, cb): self.cbs.append(lambda: cb())
class W:
    created = []
    def __init__(self, master=None, *a, **k):
        self.master, self.opts, self.children, self.text = master, dict(k), [], ""
        self.var = k.get("textvariable")
        if master is not None and hasattr(master, "children"): master.children.append(self)
        W.created.append(self)
    def __getitem__(self, key): return self.opts.get(key, 400)
    def configure(self, *a, **k): self.opts.update(k)
    config = configure
    def winfo_children(self): return list(self.children)
    def destroy(self):
        if self.master is not None and self in getattr(self.master, "children", []): self.master.children.remove(self)
    def winfo_exists(self): return True
    def get(self): return self.var.get() if self.var else self.text
    def insert(self, *a):
        if len(a) == 2 and isinstance(a[0], int): self.text = str(a[1])
        elif len(a) == 2 and a[0] == "end" and isinstance(a[1], str): self.text += a[1]
    def delete(self, *a): self.text = ""
    def bbox(self, *a): return (0, 0, 10, 10)
    def create_text(self, *a, **k): return 1
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return lambda *a, **k: 1
class Tree(W):
    def __init__(self, *a, **k): super().__init__(*a, **k); self.items = []; self.sel = ()
    def insert(self, parent, idx, values=(), **k): self.items.append(values); return f"I{len(self.items)}"
    def get_children(self): return [f"I{i+1}" for i in range(len(self.items))]
    def delete(self, *ids): self.items = []
    def selection(self): return self.sel
class Style(W):
    def theme_use(self, n): pass
tk = types.ModuleType("tkinter"); ttk = types.ModuleType("tkinter.ttk"); fd = types.ModuleType("tkinter.filedialog"); mb = types.ModuleType("tkinter.messagebox")
for n in ("Tk","Toplevel","Canvas","Label","Frame"): setattr(tk, n, type(n, (W,), {}))
tk.StringVar = Var; tk.BooleanVar = Var; tk.TclError = Exception
for n in ("Frame","Label","Button","Entry","Combobox","Scrollbar","Progressbar","Checkbutton"): setattr(ttk, n, type(n, (W,), {}))
ttk.Treeview = Tree; ttk.Style = Style
fd.asksaveasfilename = lambda **k: ""; fd.askopenfilename = lambda **k: ""
mb.showerror = lambda *a, **k: print("ERRBOX", a[1]); mb.askyesno = lambda *a, **k: True
tk.ttk, tk.filedialog, tk.messagebox = ttk, fd, mb
sys.modules.update({"tkinter": tk, "tkinter.ttk": ttk, "tkinter.filedialog": fd, "tkinter.messagebox": mb})

import app as appmod, views_a, db as dbm
root = tk.Tk()
a = appmod.App(root, dbm.Database(os.path.join(os.environ["EXPENSE_TRACKER_HOME"], "t.db")))
for mode in ("login", "register", "reset"): a.show_auth(mode)
uid = a.db.register("demo", "Demo User", "d@x.com", "secret1", "q", "a")
a.finish_login(a.db.get_user(uid))
# empty-state render of every page
for key, _, _ in appmod.NAV:
    a.go(key)
# seed data then render again
t = date.today()
for i, (n, amt, c) in enumerate([("Swiggy dinner",450,"Food"),("Swiggy lunch",300,"Food"),("Uber",200,"Transport"),("Rent",12000,"Rent"),("Swiggy snack",150,"Food"),("Netflix",499,"Entertainment"),("Misc",80,"Other"),("Zomato order",200,"Other")]):
    a.db.add_expense(uid, n, amt, c, (t - timedelta(days=i*4)).strftime("%Y-%m-%d"))
a.db.set_budget(uid, t.strftime("%Y-%m"), 1000); a.db.add_goal(uid, "Laptop", 50000, (t + timedelta(days=200)).strftime("%Y-%m-%d"))
a.db.add_contribution(a.db.goals(uid)[0]["id"], 1000); a.db.add_recurring(uid, "Gym", 500, "Health", "monthly", t.strftime("%Y-%m-%d"))
for p in ("daily","weekly","monthly","yearly"):
    for k in ("bar","line"):
        a.report_period, a.report_chart = p, k; a.go("reports")
for key, _, _ in appmod.NAV: a.go(key)
# dialog save path + validation path
d = views_a.ExpenseDialog(a, None, lambda: None)
d.name.text, d.amount.text, d.date.text = "Uber to airport", "300", t.strftime("%Y-%m-%d"); d.auto_category(); assert d.cat_var.get() == "Transport"
d.save(); assert len(a.db.expenses(uid)) == 9
d2 = views_a.ExpenseDialog(a, None, lambda: None); d2.name.text, d2.amount.text, d2.date.text = "x", "-5", "2026-01-01"; d2.save()
assert d2.err.opts["text"], "validation message expected"
d3 = views_a.ExpenseDialog(a, a.db.expenses(uid)[0], lambda: None); d3.save()
a.logout(); print("UI SMOKE OK", len(W.created), "widgets")
