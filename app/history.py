import json
import os
import threading
from datetime import datetime

_HISTORY_FILE  = os.path.join(os.path.dirname(__file__), "..", "sessions.json")
_DASHBOARD_URL = os.getenv("FOCUSGUARD_DASHBOARD_URL", "")


def save_session(state) -> None:
    record = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "name": state.config.name,
        "distractions": state.distraction_count,
        "free_limit": state.config.free_limit,
        "charged": round(state.total_charged, 2),
    }
    records = load_sessions()
    records.append(record)
    with open(_HISTORY_FILE, "w") as f:
        json.dump(records, f, indent=2)

    if _DASHBOARD_URL:
        threading.Thread(target=_post_remote, args=(record,), daemon=True).start()


def _post_remote(record: dict) -> None:
    try:
        import urllib.request
        url  = _DASHBOARD_URL.rstrip("/") + "/api/sessions"
        data = json.dumps(record).encode()
        req  = urllib.request.Request(url, data=data,
                                      headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def load_sessions() -> list:
    if not os.path.exists(_HISTORY_FILE):
        return []
    try:
        with open(_HISTORY_FILE) as f:
            return json.load(f)
    except Exception:
        return []
