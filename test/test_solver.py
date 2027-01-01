# Autor: Frantisek Michael Svoboda
"""Zakladni unittest testy pro Hospital Shifts."""

import json
import os
import sys
import tempfile
import unittest

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_dir = os.path.join(project_root, "src")
config_dir = os.path.join(project_root, "config")
sys.path.insert(0, src_dir)

from config_loader import load_config
from solver import get_weekday, is_available, solve


class TestConfigLoader(unittest.TestCase):
    def save_temp_config(self, directory, file_name, content):
        path = os.path.join(directory, file_name)
        with open(path, "w", encoding="utf-8") as config_file:
            if isinstance(content, str):
                config_file.write(content)
            else:
                json.dump(content, config_file)
        return path

    def test_load_valid_config(self):
        config = load_config(os.path.join(config_dir, "basic.json"))
        self.assertEqual(config["run"]["mode"], "UNLIMITED")
        self.assertEqual(config["schedule"]["days"], 2)

    def test_invalid_configs(self):
        invalid_cases = {
            "broken_json.json": "{neni to platny json",
            "bad_mode.json": {
                "run": {"mode": "invalid", "workers": 1},
                "schedule": {"days": 1},
                "doctors": [{"name": "Adam"}],
            },
            "zero_workers.json": {
                "run": {"mode": "UNLIMITED", "workers": 0},
                "schedule": {"days": 1},
                "doctors": [{"name": "Adam"}],
            },
            "bad_limit.json": {
                "run": {"mode": "LIMIT", "limit_count": 0, "workers": 1},
                "schedule": {"days": 1},
                "doctors": [{"name": "Adam"}],
            },
            "bad_timeout.json": {
                "run": {"mode": "TIMEOUT", "timeout_sec": 0, "workers": 1},
                "schedule": {"days": 1},
                "doctors": [{"name": "Adam"}],
            },
            "zero_days.json": {
                "run": {"mode": "UNLIMITED", "workers": 1},
                "schedule": {"days": 0},
                "doctors": [{"name": "Adam"}],
            },
            "empty_doctors.json": {
                "run": {"mode": "UNLIMITED", "workers": 1},
                "schedule": {"days": 1},
                "doctors": [],
            },
            "duplicate_doctors.json": {
                "run": {"mode": "UNLIMITED", "workers": 1},
                "schedule": {"days": 1},
                "doctors": [{"name": "Adam"}, {"name": "Adam"}],
            },
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            for file_name, content in invalid_cases.items():
                path = self.save_temp_config(temp_dir, file_name, content)
                with self.subTest(case=file_name):
                    with self.assertRaises(ValueError):
                        load_config(path)


class TestSolverRules(unittest.TestCase):
    def test_get_weekday(self):
        schedule_config = {"start_weekday": 5}
        self.assertEqual(get_weekday(schedule_config, 1), 5)
        self.assertEqual(get_weekday(schedule_config, 3), 7)
        self.assertEqual(get_weekday(schedule_config, 4), 1)

    def test_is_available(self):
        doctor = {
            "name": "Adam",
            "unavailable_days": [2],
            "unavailable_weekdays": [7],
            "unavailable_ranges": [[4, 5]],
            "available_days_override": [4],
        }
        self.assertTrue(is_available(doctor, 1, 1))
        self.assertFalse(is_available(doctor, 2, 2))
        self.assertFalse(is_available(doctor, 3, 7))
        self.assertTrue(is_available(doctor, 4, 4))
        self.assertFalse(is_available(doctor, 5, 5))


class TestSolverRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(project_root)

    def test_unlimited_configs(self):
        expected_counts = {
            "basic.json": 4,
            "availability.json": 8,
            "qualifications.json": 4,
            "rules.json": 4,
        }
        for file_name, expected in expected_counts.items():
            with self.subTest(config=file_name):
                config = load_config(os.path.join(config_dir, file_name))
                solutions, reason, _ = solve(config)
                self.assertEqual(reason, "completed")
                self.assertEqual(len(solutions), expected)
                for schedule in solutions:
                    for _, day_doctors, night_doctors in schedule:
                        for doctor in day_doctors:
                            self.assertNotIn(doctor, night_doctors)

    def test_limit_mode(self):
        config = load_config(os.path.join(config_dir, "availability.json"))
        config["run"]["mode"] = "LIMIT"
        config["run"]["limit_count"] = 2
        solutions, reason, _ = solve(config)
        self.assertEqual(reason, "limit")
        self.assertEqual(len(solutions), 2)

    def test_timeout_mode(self):
        config = load_config(os.path.join(config_dir, "large.json"))
        config["run"]["mode"] = "TIMEOUT"
        config["run"]["timeout_sec"] = 1
        _, reason, run_time = solve(config)
        self.assertEqual(reason, "timeout")
        self.assertGreaterEqual(run_time, 0.9)

    def test_impossible_schedule(self):
        config = {
            "run": {"mode": "UNLIMITED", "workers": 1},
            "schedule": {"days": 1},
            "doctors": [{"name": "Adam"}],
        }
        solutions, reason, _ = solve(config)
        self.assertEqual(reason, "completed")
        self.assertEqual(len(solutions), 0)


if __name__ == "__main__":
    unittest.main()
