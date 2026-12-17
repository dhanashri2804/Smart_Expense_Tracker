"""Pure analytics: totals, buckets, trends and the rule-based smart features."""
import math
from collections import defaultdict
from datetime import date, datetime, timedelta

KEYWORDS = {
    "Food": ["swiggy", "zomato", "restaurant", "cafe", "coffee", "pizza", "burger", "grocery", "groceries",
             "lunch", "dinner", "breakfast", "snack", "milk", "vegetable"],
    "Transport": ["uber", "ola", "taxi", "bus", "metro", "fuel", "petrol", "diesel", "train", "flight", "parking", "toll", "auto"],
    "Shopping": ["amazon", "flipkart", "shirt", "shoes", "myntra", "clothes", "mall", "gift"],
    "Bills": ["electricity", "water", "internet", "wifi", "phone", "recharge", "mobile", "gas", "bill", "insurance"],
    "Rent": ["rent", "maintenance", "lease"],
    "Health": ["doctor", "pharmacy", "medicine", "hospital", "gym", "clinic", "dental"],
    "Entertainment": ["movie", "netflix", "spotify", "game", "concert", "party", "prime", "hotstar"],
    "Education": ["course", "book", "tuition", "school", "college", "udemy", "exam", "fees"],
    "Travel": ["hotel", "trip", "resort", "booking", "holiday", "visa"],
}


def guess_category(name):
    n = (name or "").lower()
    for cat, words in KEYWORDS.items():
        if any(w in n for w in words):
            return cat
    return None


def total(items):
    return sum(e["amount"] for e in items)


def by_category(items):
    m = defaultdict(float)
    for e in items:
        m[e["category"]] += e["amount"]
    return sorted(m.items(), key=lambda kv: -kv[1])


def month_key(d):
    return d[:7]


def months_back(n, today=None):
    t = today or date.today()
    out = []
    for i in range(n - 1, -1, -1):
        y, m = t.year, t.month - i
        while m <= 0:
            m += 12
            y -= 1
        out.append(f"{y:04d}-{m:02d}")
    return out


def week_start(d):
    x = datetime.strptime(d, "%Y-%m-%d").date()
    return (x - timedelta(days=x.weekday())).strftime("%Y-%m-%d")


def buckets(items, period, today=None):
    """Return (keys, labels, totals, counts) for daily/weekly/monthly/yearly reports."""
    t = today or date.today()
    if period == "daily":
        keys = [(t - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(13, -1, -1)]
        fn, labels = (lambda e: e["date"]), [k[5:] for k in keys]
    elif period == "weekly":
        keys = [week_start((t - timedelta(days=7 * i)).strftime("%Y-%m-%d")) for i in range(7, -1, -1)]
        fn, labels = (lambda e: week_start(e["date"])), ["Wk " + k[5:] for k in keys]
    elif period == "monthly":
        keys = months_back(12, t)
        fn, labels = (lambda e: month_key(e["date"])), keys
    else:
        ys = [int(e["date"][:4]) for e in items] or [t.year]
        keys = [str(y) for y in range(min(ys), t.year + 1)]
        fn, labels = (lambda e: e["date"][:4]), keys
    sums, counts = defaultdict(float), defaultdict(int)
    for e in items:
        k = fn(e)
        sums[k] += e["amount"]
        counts[k] += 1
    return keys, labels, [sums[k] for k in keys], [counts[k] for k in keys]


def trend(values):
    """Least-squares slope. Returns (slope, mean, sentence)."""
    n = len(values)
    if n < 2:
        return 0.0, 0.0, "Not enough data for a trend."
    xm, ym = (n - 1) / 2, sum(values) / n
    den = sum((i - xm) ** 2 for i in range(n))
    slope = sum((i - xm) * (v - ym) for i, v in enumerate(values)) / den if den else 0
    rel = slope / ym if ym else 0
    if abs(rel) < 0.03:
        return slope, ym, "Your spending is steady."
    word = "rising" if slope > 0 else "falling"
    return slope, ym, f"Spending is {word} by about {abs(slope):,.2f} each month."


def weekday_totals(items):
    out = [0.0] * 7
    for e in items:
        out[datetime.strptime(e["date"], "%Y-%m-%d").weekday()] += e["amount"]
    return out


def budget_status(budget, spent):
    """Return (percent, remaining, alert_text, level) with level in ok/warn/danger/over."""
    if not budget:
        return 0.0, 0.0, "", "ok"
    pct, rem = spent / budget * 100, budget - spent
    if pct >= 100:
        return pct, rem, f"Budget exceeded: spent {spent:,.2f} of {budget:,.2f} (over by {-rem:,.2f}).", "over"
    if pct >= 90:
        return pct, rem, f"90% alert: {pct:.0f}% of your budget is used. Only {rem:,.2f} left.", "danger"
    if pct >= 80:
        return pct, rem, f"80% alert: {pct:.0f}% of your budget is used. {rem:,.2f} left.", "warn"
    return pct, rem, "", "ok"


def smart_report(items, goals=None, today=None):
    """Rule-based insights, patterns, unusual expenses, forecast and suggestions."""
    t = today or date.today()
    r = {"insights": [], "patterns": [], "unusual": [], "forecast": [], "budget": None, "saving": []}
    if len(items) < 3:
        return r
    cur_m, prev_m = months_back(1, t)[0], months_back(2, t)[0]
    cur = [e for e in items if month_key(e["date"]) == cur_m]
    prev = [e for e in items if month_key(e["date"]) == prev_m]
    top = by_category(items)[0]
    r["insights"].append(f"{top[0]} is your biggest category at {top[1] / total(items) * 100:.0f}% of all spending.")
    if cur and prev:
        ch = (total(cur) - total(prev)) / total(prev) * 100
        r["insights"].append(f"This month you have spent {total(cur):,.2f}, {abs(ch):.0f}% "
                             f"{'more' if ch >= 0 else 'less'} than all of last month ({total(prev):,.2f}).")
    days = len({e["date"] for e in items})
    r["insights"].append(f"You spend about {total(items) / max(1, days):,.2f} on each day you record an expense.")

    names = defaultdict(list)
    for e in items:
        names[e["name"].lower()].append(e)
    for lst in sorted((l for l in names.values() if len(l) >= 3), key=len, reverse=True)[:4]:
        r["patterns"].append(f'"{lst[0]["name"]}" appears {len(lst)} times, {total(lst):,.2f} in total.')
    dow = weekday_totals(items)
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    if total(items) and (dow[5] + dow[6]) / total(items) > 0.4:
        r["patterns"].append(f"{(dow[5] + dow[6]) / total(items) * 100:.0f}% of your spending happens on weekends.")
    r["patterns"].append(f"Your highest-spending weekday is {day_names[dow.index(max(dow))]}.")

    per_cat = defaultdict(list)
    for e in items:
        per_cat[e["category"]].append(e["amount"])
    amounts = sorted(e["amount"] for e in items)
    median = amounts[len(amounts) // 2]
    for e in items:
        vals = per_cat[e["category"]]
        mean = sum(vals) / len(vals)
        sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals))
        why = ""
        if e["category"] in ("Rent", "Bills"):
            continue
        if len(vals) >= 4 and sd > 0 and e["amount"] > mean + 2 * sd:
            why = f"{e['amount'] / mean:.1f}x the usual {e['category']} expense ({mean:,.2f})"
        elif len(vals) < 4 and median > 0 and e["amount"] >= 4 * median:
            why = f"{e['amount'] / median:.1f}x your median expense"
        if why:
            r["unusual"].append((e, why))
    r["unusual"] = sorted(r["unusual"], key=lambda x: -x[0]["amount"])[:6]

    m6 = [total([e for e in items if month_key(e["date"]) == m]) for m in months_back(6, t)]
    slope, mean, sentence = trend(m6)
    dim = (date(t.year + (t.month == 12), t.month % 12 + 1, 1) - timedelta(days=1)).day
    projected = total(cur) / max(1, t.day) * dim
    nonzero = [v for v in m6 if v > 0]
    nxt = (max(0.0, m6[-1] + slope) + mean) / 2 if len(nonzero) >= 2 else projected
    r["forecast"] = [f"This month is on track to reach {projected:,.2f}.",
                     f"Next month's expected spending is about {nxt:,.2f}.", sentence]

    last3 = months_back(4, t)[:3]
    totals3 = [total([e for e in items if month_key(e["date"]) == m]) for m in last3]
    totals3 = [v for v in totals3 if v > 0]
    base = sum(totals3) / len(totals3) if totals3 else projected
    in3 = [e for e in items if month_key(e["date"]) in last3]
    r["budget"] = {"total": round(base * 0.95 / 100) * 100,
                   "cats": [(c, v / max(1, len(totals3)) * 0.95) for c, v in by_category(in3)[:5]]}

    discretionary = {"Food", "Shopping", "Entertainment", "Travel", "Other"}
    for c, v in [x for x in by_category(cur or items) if x[0] in discretionary][:3]:
        r["saving"].append(f"Cutting {c} by 10% could save about {v * 0.1:,.2f} {'this month' if cur else 'overall'}.")
    open_goal = next((g for g in (goals or []) if g["saved"] < g["target"]), None)
    if open_goal:
        r["saving"].append(f'Move any unspent budget into "{open_goal["name"]}", {open_goal["target"] - open_goal["saved"]:,.2f} still needed.')
    r["saving"].append("Set up a fixed transfer to savings on the day you get paid, before you spend.")
    return r
