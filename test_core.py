"""Headless tests for db.py, logic.py and exporters.py. Run: python test_core.py"""
import os, tempfile
from datetime import date, timedelta
os.environ["EXPENSE_TRACKER_HOME"] = tempfile.mkdtemp()
import db, logic, exporters

d = db.Database(os.path.join(os.environ["EXPENSE_TRACKER_HOME"], "t.db"))
a = d.register("alice", "Alice A", "a@x.com", "secret1", "pet?", "Rex")
b = d.register("bob", "Bob B", "b@x.com", "secret2", "pet?", "Tom")
for bad in [("al", "n", "a@x.com", "secret1", "q", "a"), ("alice", "n", "a@x.com", "secret1", "q", "a"),
            ("carl", "n", "bad", "secret1", "q", "a"), ("carl", "n", "c@x.com", "123", "q", "a")]:
    try: d.register(*bad); raise SystemExit("should fail " + str(bad))
    except db.ValidationError: pass
assert d.login("ALICE", "secret1")["id"] == a
try: d.login("alice", "nope"); raise SystemExit("bad login passed")
except db.ValidationError: pass
d.reset_password("alice", "rex", "newpass1"); d.login("alice", "newpass1")
d.change_password(a, "newpass1", "third33"); d.login("alice", "third33")

today = date.today()
def ds(n): return (today - timedelta(days=n)).strftime("%Y-%m-%d")
for i, (n, amt, c) in enumerate([("Swiggy dinner", 450, "Food"), ("Swiggy lunch", 300, "Food"), ("Uber ride", 200, "Transport"),
                                 ("Rent", 12000, "Rent"), ("Swiggy snack", 150, "Food"), ("Coffee", 120, "Food"), ("Netflix", 499, "Entertainment")]):
    d.add_expense(a, n, amt, c, ds(i * 3))
d.add_expense(b, "Bob only", 10, "Food", ds(0))
assert len(d.expenses(a)) == 7 and len(d.expenses(b)) == 1, "per-user separation"
assert len(d.expenses(a, q="swiggy")) == 3 and len(d.expenses(a, category="Rent")) == 1
assert len(d.expenses(a, min_amt=300, max_amt=500)) == 3
for bad in [("", 5, "Food", ds(0)), ("x", 0, "Food", ds(0)), ("x", "abc", "Food", ds(0)),
            ("x", 5, "Food", "2026-02-30"), ("x", 5, "Food", (today + timedelta(days=2)).strftime("%Y-%m-%d"))]:
    try: d.add_expense(a, *bad); raise SystemExit("should fail " + str(bad))
    except db.ValidationError: pass
e = d.expenses(a)[0]; d.update_expense(a, e["id"], "Edited", 1, "Food", e["date"]); assert d.expenses(a)[0]["name"] == "Edited"
d.delete_expense(a, e["id"]); assert len(d.expenses(a)) == 6
d.add_category(a, "Pets"); assert "Pets" in d.categories(a) and "Pets" not in d.categories(b)
d.set_budget(a, today.strftime("%Y-%m"), 5000); assert d.budgets(a)
d.add_goal(a, "Laptop", 1000); g = d.goals(a)[0]; d.add_contribution(g["id"], 250); assert d.goals(a)[0]["saved"] == 250
d.add_recurring(a, "Gym", 500, "Health", "monthly", ds(65)); n = d.run_recurring(a); assert n >= 3, n
assert d.run_recurring(a) == 0
assert db.add_period("2026-01-31", "monthly") == "2026-02-28"
bk = os.path.join(os.environ["EXPENSE_TRACKER_HOME"], "bk.db"); d.backup_to(bk)
d.delete_all_expenses(a); assert not d.expenses(a); d.restore_from(bk); assert d.expenses(a)

items = d.expenses(a)
assert logic.guess_category("Zomato order") == "Food" and logic.guess_category("zzz") is None
for p in ("daily", "weekly", "monthly", "yearly"):
    k, l, v, c = logic.buckets(items, p); assert len(k) == len(l) == len(v) == len(c)
assert abs(sum(logic.buckets(items, "yearly")[2]) - logic.total(items)) < 1e-6
assert logic.budget_status(1000, 850)[3] == "warn" and logic.budget_status(1000, 950)[3] == "danger" and logic.budget_status(1000, 1200)[3] == "over"
rep = logic.smart_report(items, d.goals(a)); assert rep["insights"] and rep["forecast"] and rep["budget"], rep
print("unusual:", [(u[0]["name"], u[1]) for u in rep["unusual"]])
out = tempfile.mkdtemp()
exporters.to_csv(items, out + "/e.csv"); exporters.to_xlsx(items, out + "/e.xlsx"); exporters.to_pdf(items, out + "/e.pdf", "Report", "Alice")
assert all(os.path.getsize(out + "/e." + x) > 0 for x in ("csv", "xlsx", "pdf"))
print("ALL OK")
