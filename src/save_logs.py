# Author: Frantisek Michael Svoboda

import os
import threading
from datetime import datetime

log_lock = threading.Lock()


def log_event(message):
    """Append one timestamped event line to logs/solver.log and flush immediately."""
    os.makedirs("logs", exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}\n"

    with log_lock:
        with open("logs/solver.log", "a", encoding="utf-8") as log_file:
            log_file.write(line)
            log_file.flush()
