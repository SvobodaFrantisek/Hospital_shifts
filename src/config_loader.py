import json


def load_config(path):
    with open(path, 'r', encoding="utf-8") as f:
        data = json.load(f)

    if data["run"]["mode"] not in ("UNLIMITED", "LIMIT","TIMEOUT"):
        raise Exception("Invalid mode")
    if data["run"].get("workers",1) < 1:
        raise Exception("worker count must be >= 1")
    if data["run"]["mode"] == "LIMIT" and data["run"].get("limit_count", 0) < 1:
        raise ValueError("mode LIMIT requires limit count at leadt 1")
    if data["run"]["mode"] == "TIMEOUT" and data["run"].get("timeout_sec", 0) <= 0:
        raise ValueError("timeout must be more than 0")

    if data["schedule"]["days"] < 1:
        raise Exception("dauys must be at least 1")
    if not data["doctors"]:
        raise Exception("No doctors found")

    return data