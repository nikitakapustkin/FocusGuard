import tkinter as tk
from tkinter import messagebox

from session import SessionConfig
from history import load_sessions

_BG = "#0d0d0d"
_CARD_BG = "#1a1a1a"
_ACCENT = "#cc2200"
_TEXT = "#ffffff"
_MUTED = "#888888"
_ENTRY_BG = "#2a2a2a"


def _entry(parent, var, width=20):
    return tk.Entry(
        parent, textvariable=var, width=width,
        bg=_ENTRY_BG, fg=_TEXT, insertbackground=_TEXT,
        relief="flat", font=("Helvetica", 11),
        highlightthickness=1, highlightbackground="#444",
    )


def _spinbox(parent, var, from_, to, increment, width=8):
    return tk.Spinbox(
        parent, textvariable=var, from_=from_, to=to,
        increment=increment, width=width,
        bg=_ENTRY_BG, fg=_TEXT, buttonbackground="#333",
        relief="flat", font=("Helvetica", 11),
    )


def _scale(parent, var, from_, to, resolution):
    return tk.Scale(
        parent, variable=var, from_=from_, to=to,
        resolution=resolution, orient="horizontal", length=220,
        bg=_CARD_BG, fg=_TEXT, troughcolor="#333",
        activebackground=_ACCENT, highlightthickness=0,
        sliderlength=16, font=("Helvetica", 9),
    )


def _section(card, title):
    tk.Frame(card, bg="#333", height=1).pack(fill="x", pady=(14, 8))
    tk.Label(card, text=title, bg=_CARD_BG, fg=_MUTED,
             font=("Helvetica", 9, "bold")).pack(anchor="w")


def _field(card, label, widget_fn):
    f = tk.Frame(card, bg=_CARD_BG)
    f.pack(fill="x", pady=5)
    tk.Label(f, text=label, bg=_CARD_BG, fg=_MUTED,
             font=("Helvetica", 9)).pack(anchor="w")
    widget_fn(f).pack(anchor="w", pady=(2, 0))


def run_setup() -> SessionConfig | None:
    result = [None]

    root = tk.Tk()
    root.title("FocusGuard")
    root.configure(bg=_BG)
    root.resizable(False, False)

    tk.Label(root, text="💀  FocusGuard", bg=_BG, fg=_ACCENT,
             font=("Helvetica", 24, "bold")).pack(pady=(28, 2))
    tk.Label(root, text="Stay Focused or Pay the Price", bg=_BG, fg=_MUTED,
             font=("Helvetica", 11, "italic")).pack(pady=(0, 18))

    card = tk.Frame(root, bg=_CARD_BG, padx=26, pady=18)
    card.pack(padx=32, pady=0, fill="x")

    name_var = tk.StringVar()
    _field(card, "Your Name", lambda p: _entry(p, name_var, width=30))

    card_var = tk.StringVar()
    _field(card, "Card — last 4 digits", lambda p: _entry(p, card_var, width=8))

    _section(card, "SESSION RULES")

    free_var = tk.IntVar(value=3)
    _field(card, "Free distractions before charges start",
           lambda p: _spinbox(p, free_var, 0, 20, 1))

    penalty_var = tk.DoubleVar(value=0.50)
    _field(card, "Penalty per distraction ($)",
           lambda p: _spinbox(p, penalty_var, 0.10, 10.0, 0.10))

    _section(card, "SENSITIVITY")

    gaze_time_var = tk.DoubleVar(value=1.5)
    _field(card, "Gaze away timeout (seconds)",
           lambda p: _scale(p, gaze_time_var, 0.5, 5.0, 0.5))

    pose_time_var = tk.DoubleVar(value=2.0)
    _field(card, "Head turn timeout (seconds)",
           lambda p: _scale(p, pose_time_var, 0.5, 5.0, 0.5))

    ear_time_var = tk.DoubleVar(value=1.5)
    _field(card, "Eye closure timeout (seconds)",
           lambda p: _scale(p, ear_time_var, 0.5, 5.0, 0.5))

    def on_start():
        name = name_var.get().strip()
        if not name:
            messagebox.showerror("FocusGuard", "Please enter your name.")
            return
        c = card_var.get().strip()
        if len(c) != 4 or not c.isdigit():
            messagebox.showerror("FocusGuard", "Card must be exactly 4 digits.")
            return
        result[0] = SessionConfig(
            name=name,
            card_last4=c,
            free_limit=free_var.get(),
            penalty_amount=round(penalty_var.get(), 2),
            ear_time_thresh=ear_time_var.get(),
            gaze_time_thresh=gaze_time_var.get(),
            pose_time_thresh=pose_time_var.get(),
        )
        root.destroy()

    btn_row = tk.Frame(root, bg=_BG)
    btn_row.pack(pady=22)

    tk.Button(
        btn_row, text="▶   START SESSION", command=on_start,
        bg=_ACCENT, fg=_TEXT, font=("Helvetica", 13, "bold"),
        relief="flat", padx=20, pady=10, cursor="hand2",
        activebackground="#ff3300", activeforeground=_TEXT,
    ).pack(side="left", ipadx=10)

    tk.Button(
        btn_row, text="📋  History", command=lambda: _show_history(root),
        bg="#1a1a1a", fg=_MUTED, font=("Helvetica", 11),
        relief="flat", padx=14, pady=10, cursor="hand2",
        activebackground="#2a2a2a", activeforeground=_TEXT,
    ).pack(side="left", padx=(12, 0))

    root.mainloop()
    return result[0]


def _show_history(parent: tk.Tk) -> None:
    records = load_sessions()

    win = tk.Toplevel(parent)
    win.title("FocusGuard — Session History")
    win.configure(bg=_BG)
    win.resizable(False, False)

    tk.Label(win, text="📋  Session History", bg=_BG, fg=_ACCENT,
             font=("Helvetica", 18, "bold")).pack(pady=(20, 4))

    if not records:
        tk.Label(win, text="No sessions yet.", bg=_BG, fg=_MUTED,
                 font=("Helvetica", 11, "italic")).pack(pady=30)
        tk.Button(win, text="Close", command=win.destroy,
                  bg=_CARD_BG, fg=_TEXT, relief="flat",
                  padx=16, pady=8).pack(pady=(0, 20))
        return

    frame = tk.Frame(win, bg=_BG)
    frame.pack(padx=24, pady=(8, 0), fill="x")

    headers = ["Date", "Name", "Distractions", "Charged"]
    widths  = [16, 14, 13, 10]
    for col, (h, w) in enumerate(zip(headers, widths)):
        tk.Label(frame, text=h, bg=_BG, fg=_MUTED,
                 font=("Helvetica", 9, "bold"), width=w, anchor="w"
                 ).grid(row=0, column=col, padx=4, pady=(0, 6))

    tk.Frame(win, bg="#2a2a2a", height=1).pack(fill="x", padx=24)

    scroll_frame = tk.Frame(win, bg=_BG)
    scroll_frame.pack(padx=24, pady=8, fill="x")

    for i, r in enumerate(reversed(records[-20:])):
        row_bg = _CARD_BG if i % 2 == 0 else _BG
        charged = r.get("charged", 0)
        charge_color = _ACCENT if charged > 0 else "#44cc88"
        vals = [
            r.get("date", ""),
            r.get("name", ""),
            str(r.get("distractions", 0)),
            f"${charged:.2f}",
        ]
        colors = [_TEXT, _TEXT, _TEXT, charge_color]
        for col, (v, w, c) in enumerate(zip(vals, widths, colors)):
            tk.Label(scroll_frame, text=v, bg=row_bg, fg=c,
                     font=("Helvetica", 10), width=w, anchor="w"
                     ).grid(row=i, column=col, padx=4, pady=3)

    tk.Frame(win, bg="#2a2a2a", height=1).pack(fill="x", padx=24)

    tk.Button(win, text="Close", command=win.destroy,
              bg=_CARD_BG, fg=_TEXT, font=("Helvetica", 11),
              relief="flat", padx=16, pady=8, cursor="hand2",
              activebackground="#333").pack(pady=16)
