"""Smart Expense Tracker. Run:  python main.py"""
import sys

try:
    import tkinter as tk
except ImportError:
    sys.exit("Tkinter is missing. On Ubuntu/Debian run: sudo apt install python3-tk "
             "(Windows and macOS installers from python.org include it).")

from app import App


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
