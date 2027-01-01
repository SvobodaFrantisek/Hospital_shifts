"""JSON configuration loader and validator. Author: Frantisek Michael Svoboda."""

import json


def load_config(path):
    """Load and validate a hospital schedule configuration from a JSON file."""
    with open(path, "r", encoding="utf-8") as config_file:
        data = json.load(config_file)

    if data["run"]["mode"] not in ("UNLIMITED", "LIMIT", "TIMEOUT"):
        raise ValueError("Invalid mode - allowed: UNLIMITED, LIMIT, TIMEOUT")
    if data["run"].get("workers", 1) < 1:
        raise ValueError("Worker count must be at least 1")
    if data["run"]["mode"] == "LIMIT" and data["run"].get("limit_count", 0) < 1:
        raise ValueError("Mode LIMIT requires limit_count at least 1")
    if data["run"]["mode"] == "TIMEOUT" and data["run"].get("timeout_sec", 0) <= 0:
        raise ValueError("Mode TIMEOUT requires timeout_sec greater than 0")

    if data["schedule"]["days"] < 1:
        raise ValueError("Days must be at least 1")
    if not data["doctors"]:
        raise ValueError("No doctors found")

    used_names = set()
    for doctor in data["doctors"]:
        name = doctor["name"]
        if not name:
            raise ValueError("Doctor name cannot be empty")
        if name in used_names:
            raise ValueError(f"Duplicate doctor name: {name}")
        used_names.add(name)

    return data
