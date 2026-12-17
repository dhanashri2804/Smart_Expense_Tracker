# Smart Expense Tracker (Python desktop app)

A desktop expense tracker with accounts, budgets, reports, savings goals, smart insights, exports and backups.
Data lives in a local SQLite file, separately for each user: `~/.smart_expense_tracker/expenses.db`
(set the `EXPENSE_TRACKER_HOME` environment variable to change the folder).

## Run it
1. Install Python 3.9 or newer from python.org (Windows/macOS installers include Tkinter).
   Ubuntu/Debian: `sudo apt install python3-tk`
2. In this folder run:
   ```
   pip install -r requirements.txt
   python main.py
   ```
   Or double-click `run.bat` (Windows) / run `./run.sh` (macOS, Linux).

Excel and PDF export need `openpyxl` and `reportlab` (in requirements.txt). Everything else uses the standard library.

## Make a standalone .exe / app (optional)
```
pip install pyinstaller
pyinstaller --noconsole --onefile --name SmartExpenseTracker main.py
```
The program appears in `dist/`.

## Where things are
| Pages | Features |
|---|---|
| Log in / Create account / Reset | Registration, login, logout, password reset by security question, multiple accounts, separate records per user |
| Dashboard | Totals, transaction count, average, category pie chart, recent transactions, refresh, add expense, budget and quick-action buttons |
| Expenses | Add, view, edit, delete, search by name/notes, filter by category, date range, month, year and amount, custom categories, notes, date validation |
| Budget | Set/update monthly budget, spent, remaining, progress bar, 80% / 90% / exceeded alerts, monthly history |
| Reports | Daily, weekly, monthly, yearly reports, category report, month-to-month comparison, trend analysis, highest/lowest expense, weekday pattern, bar, line and pie charts |
| Savings | Goals, add savings, progress, completion status, monthly savings summary |
| Smart insights | Insights, spending patterns, unusual expense detection, next-month forecast, budget suggestion, saving tips, automatic categorization (rule-based, runs offline) |
| Recurring | Rent, bills and subscriptions added automatically when due |
| Export | Excel, CSV, PDF, monthly report download, print (opens the PDF in your viewer) |
| Settings | Profile, change password, light/dark mode, currency, daily reminder, backup, restore, delete data |

The daily reminder appears while the app is open.

## Tests
`python test_core.py` checks the database, analytics and exports. `python test_ui_stub.py` builds every page against a stand-in for Tkinter.
