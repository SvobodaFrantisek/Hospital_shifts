import json


def load_config(path):
    with open(path, 'r', encoding="utf-8") as f:
        data = json.load(f)

    if data["run"]["mode"] not in ("UNLIMITED", "LIMIT","TIMEOUT"):
        raise Exception("Invalid mode")
    if data["schedule"]["days"] < 1:
        raise Exception("dauys must be at least 1")
    if not data["doctors"]:
        raise Exception("No doctors found")

    return data