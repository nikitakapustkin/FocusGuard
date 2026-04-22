import tkinter as tk

_BG      = "#0d0d0d"
_CARD_BG = "#1a1a1a"
_ACCENT  = "#cc2200"
_TEXT    = "#ffffff"
_MUTED   = "#888888"
_GREEN   = "#44cc88"


def show_summary(state):
    root = tk.Tk()
    root.title("FocusGuard — Session Summary")
    root.configure(bg=_BG)
    root.resizable(False, False)

    tk.Label(root, text="💀  Session Complete", bg=_BG, fg=_ACCENT,
             font=("Helvetica", 24, "bold")).pack(pady=(28, 2))
    tk.Label(root, text="Stay Focused or Pay the Price", bg=_BG, fg=_MUTED,
             font=("Helvetica", 11, "italic")).pack(pady=(0, 18))

    card = tk.Frame(root, bg=_CARD_BG, padx=36, pady=20)
    card.pack(padx=32, pady=0, fill="x")

    def row(label, value, value_color=_TEXT):
        f = tk.Frame(card, bg=_CARD_BG)
        f.pack(fill="x", pady=7)
        tk.Label(f, text=label, bg=_CARD_BG, fg=_MUTED,
                 font=("Helvetica", 10)).pack(side="left")
        tk.Label(f, text=value, bg=_CARD_BG, fg=value_color,
                 font=("Helvetica", 13, "bold")).pack(side="right")

    row("User", state.config.name)
    row("Total distractions", str(state.distraction_count))
    row("Free distractions", str(state.config.free_limit))

    paid = state.distraction_count - state.config.free_limit
    row("Paid distractions", str(max(0, paid)),
        value_color=_ACCENT if paid > 0 else _TEXT)

    row("Total charged",
        f"${state.total_charged:.2f}",
        value_color=_ACCENT if state.total_charged > 0 else _GREEN)

    tk.Button(
        root, text="Close", command=root.destroy,
        bg=_ACCENT, fg=_TEXT, font=("Helvetica", 13, "bold"),
        relief="flat", padx=20, pady=10, cursor="hand2",
        activebackground="#ff3300", activeforeground=_TEXT,
    ).pack(pady=24, ipadx=10)

    root.mainloop()
