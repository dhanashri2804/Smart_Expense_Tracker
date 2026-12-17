"""CSV, Excel and PDF export. Excel and PDF need openpyxl and reportlab."""
import csv
import os
import subprocess
import sys
from datetime import date

from logic import by_category, total

HEADERS = ["Date", "Name", "Category", "Amount", "Notes"]


def _rows(items):
    return [[e["date"], e["name"], e["category"], e["amount"], e.get("note", "")] for e in items]


def to_csv(items, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(HEADERS)
        w.writerows(_rows(items))


def to_xlsx(items, path):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        raise RuntimeError("Excel export needs openpyxl. Run: pip install openpyxl")
    wb = Workbook()
    ws = wb.active
    ws.title = "Expenses"
    ws.append(HEADERS)
    for row in _rows(items):
        ws.append(row)
    for c in ws[1]:
        c.font = Font(bold=True)
    for col, width in zip("ABCDE", (12, 30, 16, 12, 40)):
        ws.column_dimensions[col].width = width
    ws2 = wb.create_sheet("By category")
    ws2.append(["Category", "Total"])
    for cat, amt in by_category(items):
        ws2.append([cat, amt])
    for c in ws2[1]:
        c.font = Font(bold=True)
    wb.save(path)


def to_pdf(items, path, title, user_name, currency="Rs."):
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError:
        raise RuntimeError("PDF export needs reportlab. Run: pip install reportlab")
    money = lambda n: f"{currency} {n:,.2f}"
    st = getSampleStyleSheet()
    n = len(items)
    story = [Paragraph(title, st["Title"]),
             Paragraph(f"Account: {user_name} &nbsp; Generated: {date.today():%Y-%m-%d}", st["Normal"]),
             Paragraph(f"Total: {money(total(items))} &nbsp; Transactions: {n} &nbsp; "
                       f"Average: {money(total(items) / n if n else 0)}", st["Normal"]), Spacer(1, 12),
             Paragraph("By category", st["Heading2"])]
    style = TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b7a75")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                        ("ALIGN", (-1, 0), (-1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9)])
    cat_rows = [["Category", "Total", "Share"]] + [[c, money(v), f"{v / total(items) * 100:.0f}%"] for c, v in by_category(items)]
    story += [Table(cat_rows, style=style, hAlign="LEFT"), Spacer(1, 12), Paragraph("Expenses", st["Heading2"])]
    rows = [["Date", "Name", "Category", "Amount"]] + [[e["date"], e["name"][:40], e["category"], money(e["amount"])]
                                                       for e in sorted(items, key=lambda e: e["date"])]
    story.append(Table(rows, style=style, repeatRows=1, hAlign="LEFT"))
    SimpleDocTemplate(path, pagesize=A4, title=title).build(story)


def open_for_printing(path):
    """Open a file with the system viewer so the user can print it."""
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])
