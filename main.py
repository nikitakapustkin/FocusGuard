import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app"))

from setup_screen import run_setup
from monitor import run_monitor
from summary_screen import show_summary
from history import save_session


def main():
    config = run_setup()
    if config is None:
        return
    state = run_monitor(config)
    if state is not None:
        save_session(state)
        show_summary(state)


if __name__ == "__main__":
    main()
