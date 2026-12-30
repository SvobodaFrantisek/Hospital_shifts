import threading
from datetime import datetime


log_lock = threading.Lock()




def log_event(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}\n"

    with log_lock:
        with open("logs/solver.log", "a", encoding="utf-8")as f:
            f.write(line)
            f.flush()
