"""SQLite data layer: users, expenses, budgets, goals, recurring, settings."""
import hashlib
import hmac
import json
import os
import re
import shutil
import sqlite3
from datetime import date, datetime, timedelta

DEFAULT_CATEGORIES = ["Food", "Transport", "Shopping", "Bills", "Rent", "Health",
                      "Entertainment", "Education", "Travel", "Savings", "Other"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  email TEXT NOT NULL, pw_hash TEXT NOT NULL, question TEXT NOT NULL, answer_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS expenses(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, name TEXT NOT NULL, amount REAL NOT NULL,
  category TEXT NOT NULL, date TEXT NOT NULL, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS categories(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, name TEXT NOT NULL, UNIQUE(user_id, name));
CREATE TABLE IF NOT EXISTS budgets(
  user_id INTEGER NOT NULL, month TEXT NOT NULL, amount REAL NOT NULL, PRIMARY KEY(user_id, month));
CREATE TABLE IF NOT EXISTS goals(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, name TEXT NOT NULL, target REAL NOT NULL, deadline TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS contributions(
  id INTEGER PRIMARY KEY, goal_id INTEGER NOT NULL, date TEXT NOT NULL, amount REAL NOT NULL);
CREATE TABLE IF NOT EXISTS recurring(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, name TEXT NOT NULL, amount REAL NOT NULL,
  category TEXT NOT NULL, freq TEXT NOT NULL, next_date TEXT NOT NULL, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS settings(
  user_id INTEGER NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY(user_id, key));
"""

DEFAULT_SETTINGS = {"theme": "light", "currency": "Rs.", "reminder": "0",
                    "reminder_time": "20:00", "last_reminded": ""}


class ValidationError(Exception):
    """Raised with a user-friendly message when input is invalid."""


def data_dir():
    base = os.environ.get("EXPENSE_TRACKER_HOME") or os.path.join(os.path.expanduser("~"), ".smart_expense_tracker")
    os.makedirs(base, exist_ok=True)
    return base


def hash_secret(text, salt=None):
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", text.encode(), bytes.fromhex(salt), 120_000).hex()
    return f"{salt}${digest}"


def check_secret(text, stored):
    try:
        salt, _ = stored.split("$", 1)
    except ValueError:
        return False
    return hmac.compare_digest(hash_secret(text, salt), stored)


def valid_date(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").strftime("%Y-%m-%d") == s
    except (ValueError, TypeError):
        return False


def add_period(d, freq):
    x = datetime.strptime(d, "%Y-%m-%d").date()
    if freq == "daily":
        x += timedelta(days=1)
    elif freq == "weekly":
        x += timedelta(days=7)
    elif freq == "yearly":
        try:
            x = x.replace(year=x.year + 1)
        except ValueError:
            x = x.replace(year=x.year + 1, day=28)
    else:
        m = x.month % 12 + 1
        y = x.year + (1 if x.month == 12 else 0)
        day = min(x.day, [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
        x = date(y, m, day)
    return x.strftime("%Y-%m-%d")


class Database:
    def __init__(self, path=None):
        self.path = path or os.path.join(data_dir(), "expenses.db")
        self.con = None
        self.connect()

    def connect(self):
        self.con = sqlite3.connect(self.path)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)
        self.con.commit()

    # ---------- users ----------
    def register(self, username, name, email, password, question, answer):
        username = username.strip().lower()
        if not re.fullmatch(r"[a-z0-9_.-]{3,20}", username):
            raise ValidationError("Username needs 3-20 letters, numbers, dot, dash or underscore.")
        if not name.strip():
            raise ValidationError("Enter your full name.")
        if not re.fullmatch(r"\S+@\S+\.\S+", email.strip()):
            raise ValidationError("Enter a valid email address.")
        if len(password) < 6:
            raise ValidationError("Password must be at least 6 characters.")
        if not question.strip() or not answer.strip():
            raise ValidationError("Add a security question and answer.")
        if self.con.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            raise ValidationError("That username is taken.")
        cur = self.con.execute(
            "INSERT INTO users(username,name,email,pw_hash,question,answer_hash) VALUES(?,?,?,?,?,?)",
            (username, name.strip(), email.strip(), hash_secret(password), question.strip(),
             hash_secret(answer.strip().lower())))
        self.con.commit()
        return cur.lastrowid

    def login(self, username, password):
        row = self.con.execute("SELECT * FROM users WHERE username=?", (username.strip().lower(),)).fetchone()
        if not row or not check_secret(password, row["pw_hash"]):
            raise ValidationError("Wrong username or password.")
        return dict(row)

    def get_user(self, uid):
        return dict(self.con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())

    def security_question(self, username):
        row = self.con.execute("SELECT question FROM users WHERE username=?", (username.strip().lower(),)).fetchone()
        return row["question"] if row else None

    def reset_password(self, username, answer, new_password):
        row = self.con.execute("SELECT * FROM users WHERE username=?", (username.strip().lower(),)).fetchone()
        if not row:
            raise ValidationError("No account with that username.")
        if not check_secret(answer.strip().lower(), row["answer_hash"]):
            raise ValidationError("Security answer does not match.")
        if len(new_password) < 6:
            raise ValidationError("New password must be at least 6 characters.")
        self.con.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_secret(new_password), row["id"]))
        self.con.commit()

    def change_password(self, uid, old, new):
        row = self.get_user(uid)
        if not check_secret(old, row["pw_hash"]):
            raise ValidationError("Current password is wrong.")
        if len(new) < 6:
            raise ValidationError("New password needs at least 6 characters.")
        self.con.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_secret(new), uid))
        self.con.commit()

    def update_profile(self, uid, name, email):
        if not name.strip():
            raise ValidationError("Name cannot be empty.")
        if not re.fullmatch(r"\S+@\S+\.\S+", email.strip()):
            raise ValidationError("Enter a valid email.")
        self.con.execute("UPDATE users SET name=?, email=? WHERE id=?", (name.strip(), email.strip(), uid))
        self.con.commit()

    def delete_account(self, uid):
        for t in ("expenses", "categories", "budgets", "recurring", "settings"):
            self.con.execute(f"DELETE FROM {t} WHERE user_id=?", (uid,))
        self.con.execute("DELETE FROM contributions WHERE goal_id IN (SELECT id FROM goals WHERE user_id=?)", (uid,))
        self.con.execute("DELETE FROM goals WHERE user_id=?", (uid,))
        self.con.execute("DELETE FROM users WHERE id=?", (uid,))
        self.con.commit()

    # ---------- settings ----------
    def get_setting(self, uid, key):
        row = self.con.execute("SELECT value FROM settings WHERE user_id=? AND key=?", (uid, key)).fetchone()
        return row["value"] if row else DEFAULT_SETTINGS.get(key, "")

    def set_setting(self, uid, key, value):
        self.con.execute("INSERT OR REPLACE INTO settings(user_id,key,value) VALUES(?,?,?)", (uid, key, str(value)))
        self.con.commit()

    # ---------- categories ----------
    def categories(self, uid):
        custom = [r["name"] for r in self.con.execute("SELECT name FROM categories WHERE user_id=? ORDER BY name", (uid,))]
        return DEFAULT_CATEGORIES + custom

    def add_category(self, uid, name):
        name = name.strip()
        if not name:
            raise ValidationError("Type a category name.")
        if name.lower() in [c.lower() for c in self.categories(uid)]:
            raise ValidationError("That category already exists.")
        self.con.execute("INSERT INTO categories(user_id,name) VALUES(?,?)", (uid, name))
        self.con.commit()

    # ---------- expenses ----------
    @staticmethod
    def _check_expense(name, amount, category, d):
        if not name.strip():
            raise ValidationError("Enter an expense name.")
        try:
            amount = round(float(amount), 2)
        except (TypeError, ValueError):
            raise ValidationError("Amount must be a number.")
        if not (0 < amount <= 1e9):
            raise ValidationError("Enter an amount greater than 0.")
        if not valid_date(d):
            raise ValidationError("Enter a valid date as YYYY-MM-DD.")
        if d > date.today().strftime("%Y-%m-%d"):
            raise ValidationError("Date cannot be in the future.")
        if not category:
            raise ValidationError("Choose a category.")
        return amount

    def add_expense(self, uid, name, amount, category, d, note=""):
        amount = self._check_expense(name, amount, category, d)
        cur = self.con.execute("INSERT INTO expenses(user_id,name,amount,category,date,note) VALUES(?,?,?,?,?,?)",
                               (uid, name.strip(), amount, category, d, note.strip()))
        self.con.commit()
        return cur.lastrowid

    def update_expense(self, uid, eid, name, amount, category, d, note=""):
        amount = self._check_expense(name, amount, category, d)
        self.con.execute("UPDATE expenses SET name=?,amount=?,category=?,date=?,note=? WHERE id=? AND user_id=?",
                         (name.strip(), amount, category, d, note.strip(), eid, uid))
        self.con.commit()

    def delete_expense(self, uid, eid):
        self.con.execute("DELETE FROM expenses WHERE id=? AND user_id=?", (eid, uid))
        self.con.commit()

    def delete_all_expenses(self, uid):
        self.con.execute("DELETE FROM expenses WHERE user_id=?", (uid,))
        self.con.commit()

    def expenses(self, uid, q="", category="", date_from="", date_to="", month="", year="",
                 min_amt=None, max_amt=None, sort="date-desc"):
        sql, args = "SELECT * FROM expenses WHERE user_id=?", [uid]
        if q:
            sql += " AND (LOWER(name) LIKE ? OR LOWER(note) LIKE ?)"
            args += [f"%{q.lower()}%"] * 2
        if category:
            sql += " AND category=?"; args.append(category)
        if date_from:
            sql += " AND date>=?"; args.append(date_from)
        if date_to:
            sql += " AND date<=?"; args.append(date_to)
        if month:
            sql += " AND substr(date,1,7)=?"; args.append(month)
        if year:
            sql += " AND substr(date,1,4)=?"; args.append(year)
        if min_amt is not None:
            sql += " AND amount>=?"; args.append(min_amt)
        if max_amt is not None:
            sql += " AND amount<=?"; args.append(max_amt)
        order = {"date-desc": "date DESC, id DESC", "date-asc": "date ASC, id ASC",
                 "amt-desc": "amount DESC", "amt-asc": "amount ASC"}[sort]
        return [dict(r) for r in self.con.execute(sql + " ORDER BY " + order, args)]

    # ---------- budgets ----------
    def set_budget(self, uid, month, amount):
        try:
            amount = float(amount)
        except (TypeError, ValueError):
            raise ValidationError("Budget must be a number.")
        if amount <= 0:
            raise ValidationError("Enter a budget greater than 0.")
        if not re.fullmatch(r"\d{4}-\d{2}", month):
            raise ValidationError("Month must look like 2026-12.")
        self.con.execute("INSERT OR REPLACE INTO budgets(user_id,month,amount) VALUES(?,?,?)", (uid, month, amount))
        self.con.commit()

    def budgets(self, uid):
        return {r["month"]: r["amount"] for r in self.con.execute("SELECT month,amount FROM budgets WHERE user_id=?", (uid,))}

    # ---------- goals ----------
    def add_goal(self, uid, name, target, deadline=""):
        if not name.strip():
            raise ValidationError("Name your goal.")
        try:
            target = float(target)
        except (TypeError, ValueError):
            raise ValidationError("Target must be a number.")
        if target <= 0:
            raise ValidationError("Target must be greater than 0.")
        if deadline and not valid_date(deadline):
            raise ValidationError("Enter the deadline as YYYY-MM-DD.")
        self.con.execute("INSERT INTO goals(user_id,name,target,deadline) VALUES(?,?,?,?)", (uid, name.strip(), target, deadline))
        self.con.commit()

    def goals(self, uid):
        out = []
        for g in self.con.execute("SELECT * FROM goals WHERE user_id=? ORDER BY id", (uid,)):
            d = dict(g)
            d["contribs"] = [dict(c) for c in self.con.execute("SELECT * FROM contributions WHERE goal_id=?", (g["id"],))]
            d["saved"] = sum(c["amount"] for c in d["contribs"])
            out.append(d)
        return out

    def add_contribution(self, goal_id, amount):
        try:
            amount = float(amount)
        except (TypeError, ValueError):
            raise ValidationError("Amount must be a number.")
        if amount <= 0:
            raise ValidationError("Enter an amount above 0.")
        self.con.execute("INSERT INTO contributions(goal_id,date,amount) VALUES(?,?,?)",
                         (goal_id, date.today().strftime("%Y-%m-%d"), amount))
        self.con.commit()

    def delete_goal(self, goal_id):
        self.con.execute("DELETE FROM contributions WHERE goal_id=?", (goal_id,))
        self.con.execute("DELETE FROM goals WHERE id=?", (goal_id,))
        self.con.commit()

    # ---------- recurring ----------
    def add_recurring(self, uid, name, amount, category, freq, first_date):
        self._check_expense(name, amount, category, date.today().strftime("%Y-%m-%d"))
        if not valid_date(first_date):
            raise ValidationError("Enter the first date as YYYY-MM-DD.")
        self.con.execute("INSERT INTO recurring(user_id,name,amount,category,freq,next_date) VALUES(?,?,?,?,?,?)",
                         (uid, name.strip(), float(amount), category, freq, first_date))
        self.con.commit()

    def recurring(self, uid):
        return [dict(r) for r in self.con.execute("SELECT * FROM recurring WHERE user_id=? ORDER BY next_date", (uid,))]

    def toggle_recurring(self, rid):
        self.con.execute("UPDATE recurring SET active=1-active WHERE id=?", (rid,))
        self.con.commit()

    def delete_recurring(self, rid):
        self.con.execute("DELETE FROM recurring WHERE id=?", (rid,))
        self.con.commit()

    def run_recurring(self, uid):
        """Add every due recurring expense. Returns how many were created."""
        today, n = date.today().strftime("%Y-%m-%d"), 0
        for r in self.recurring(uid):
            if not r["active"]:
                continue
            nxt, guard = r["next_date"], 0
            while nxt <= today and guard < 400:
                self.con.execute("INSERT INTO expenses(user_id,name,amount,category,date,note) VALUES(?,?,?,?,?,?)",
                                 (uid, r["name"], r["amount"], r["category"], nxt, f"Recurring ({r['freq']})"))
                nxt = add_period(nxt, r["freq"])
                n += 1
                guard += 1
            self.con.execute("UPDATE recurring SET next_date=? WHERE id=?", (nxt, r["id"]))
        self.con.commit()
        return n

    # ---------- backup / restore ----------
    def backup_to(self, path):
        self.con.commit()
        dest = sqlite3.connect(path)
        with dest:
            self.con.backup(dest)
        dest.close()

    def restore_from(self, path):
        probe = sqlite3.connect(path)
        try:
            tables = {r[0] for r in probe.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.DatabaseError:
            raise ValidationError("That file is not a valid backup.")
        finally:
            probe.close()
        if not {"users", "expenses", "budgets"} <= tables:
            raise ValidationError("That file is not an expense tracker backup.")
        self.con.close()
        shutil.copyfile(path, self.path)
        self.connect()
