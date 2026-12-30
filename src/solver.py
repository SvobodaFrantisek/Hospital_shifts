from itertools import combinations
import time
import queue
import multiprocessing
import threading
from save_logs import log_event


def get_weekday(schedule_cfg, day):
    start_weekday = schedule_cfg.get("start_weekday", 1)
    return ((start_weekday - 1 + day - 1) % 7) + 1


def is_available(doctor, day, weekday):
    if day in doctor.get("available_days_override", []):
        return True
    if day in doctor.get("unavailable_days", []):
        return False
    if weekday in doctor.get("unavailable_weekdays", []):
        return False
    for start, end in doctor.get("unavailable_ranges", []):
        if start <= day <= end:
            return False
    return True


def can_work_check(doctor, day, weekday, shift, prev_night_docs, shift_counts, streaks, rules):
    name = doctor["name"]

    if not is_available(doctor, day, weekday):
        return False

    allowed = doctor.get("allowed_shifts", ["day", "night"])
    if shift not in allowed:
        return False

    if rules.get("no_day_after_night", False) and shift == "day" and name in prev_night_docs:
        return False

    if rules.get("no_consecutive_nights", False) and shift == "night" and name in prev_night_docs:
        return False

    max_consec = rules.get("max_consecutive_days")
    if max_consec is not None and streaks[name] >= max_consec:
        return False

    max_shifts = doctor.get("max_shifts")
    if max_shifts is not None and shift_counts[name] >= max_shifts:
        return False

    return True


def has_required_quals(team, required_quals):
    for qual, needed in required_quals.items():
        count = 0
        for doc in team:
            if qual in doc.get("qualifications", []):
                count += 1
        if count < needed:
            return False
    return True


def team_rules_ok(team, rules):
    names = set()
    for doc in team:
        names.add(doc["name"])

    for pair in rules.get("cannot_work_together", []):
        if pair[0] in names and pair[1] in names:
            return False

    for pair in rules.get("must_work_together", []):
        has_first = pair[0] in names
        has_second = pair[1] in names
        if has_first != has_second:
            return False

    for doc in team:
        supervisors = doc.get("must_work_with_any", [])
        if supervisors:
            found = False
            for sup in supervisors:
                if sup in names:
                    found = True
                    break
            if not found:
                return False

    return True


def get_shift_info(schedule_cfg, weekday, shift_name):
    is_weekend = weekday >= 6
    shifts = schedule_cfg.get("shifts", {})
    info = shifts.get(shift_name, {})

    if is_weekend:
        needed = info.get("weekend_count", 1)
    else:
        needed = info.get("weekday_count", 1)

    required_quals = info.get("required_quals", {})
    return needed, required_quals

def get_first_day_branches(config):
    schedule_cfg = config["schedule"]
    doctors = config["doctors"]
    rules = config.get("rules", {})
    weekday = get_weekday(schedule_cfg, 1)
    day_needed, day_quals = get_shift_info(schedule_cfg, weekday, "day")
    night_needed, night_quals = get_shift_info(schedule_cfg, weekday, "night")
    zero_counts = {}
    zero_streaks = {}
    for doc in doctors:
        zero_counts[doc["name"]] = 0
        zero_streaks[doc["name"]] = 0

    eligible_day = []
    for doc in doctors:
        if can_work_check(doc, 1, weekday, "day", set(), zero_counts, zero_streaks, rules):
            eligible_day.append(doc)

    branches = []
    for day_team in combinations(eligible_day, day_needed):
        if not has_required_quals(day_team, day_quals):
            continue
        if not team_rules_ok(day_team, rules):
            continue

        day_names = []
        for doc in day_team:
            day_names.append(doc["name"])

        eligible_night = []
        for doc in doctors:
            if doc["name"] in day_names:
                continue
            if can_work_check(doc, 1, weekday, "night", set(), zero_counts, zero_streaks, rules):
                eligible_night.append(doc)

        for night_team in combinations(eligible_night, night_needed):
            if not has_required_quals(night_team, night_quals):
                continue
            if not team_rules_ok(night_team, rules):
                continue

            night_names = []
            for doc in night_team:
                night_names.append(doc["name"])
            branches.append((day_names, night_names))

    return branches


def wait_if_paused(run_event, stop_event):
    while not run_event.is_set():
        if stop_event.is_set():
            return False
        time.sleep(0.05)
    return not stop_event.is_set()


def worker_task(config, branches, result_queue, stop_event, run_event):
    schedule_cfg = config["schedule"]
    days = schedule_cfg["days"]
    doctors = config["doctors"]
    rules = config.get("rules", {})

    for day_names, night_names in branches:
        if not wait_if_paused(run_event, stop_event):
            break

        shift_counts = {}
        streaks = {}
        for doc in doctors:
            name = doc["name"]
            if name in day_names or name in night_names:
                shift_counts[name] = 1
                streaks[name] = 1
            else:
                shift_counts[name] = 0
                streaks[name] = 0
        current = [(1, day_names, night_names)]

        def backtrack(day, prev_night_docs, cur_streaks):
            if not wait_if_paused(run_event, stop_event):
                return

            if day > days:
                for doc in doctors:
                    if shift_counts[doc["name"]] < doc.get("min_shifts", 0):
                        return
                result_queue.put(list(current))
                return

            weekday = get_weekday(schedule_cfg, day)
            day_needed, day_quals = get_shift_info(schedule_cfg, weekday, "day")
            night_needed, night_quals = get_shift_info(schedule_cfg, weekday, "night")

            eligible_day = []
            for doc in doctors:
                if can_work_check(doc, day, weekday, "day", prev_night_docs, shift_counts, cur_streaks, rules):
                    eligible_day.append(doc)

            for day_team in combinations(eligible_day, day_needed):
                if stop_event.is_set():
                    return
                if not has_required_quals(day_team, day_quals):
                    continue
                if not team_rules_ok(day_team, rules):
                    continue

                d_names = []
                for doc in day_team:
                    d_names.append(doc["name"])
                    shift_counts[doc["name"]] += 1

                eligible_night = []
                for doc in doctors:
                    if doc["name"] in d_names:
                        continue
                    if can_work_check(doc, day, weekday, "night", prev_night_docs, shift_counts, cur_streaks, rules):
                        eligible_night.append(doc)

                for night_team in combinations(eligible_night, night_needed):
                    if stop_event.is_set():
                        break
                    if not has_required_quals(night_team, night_quals):
                        continue
                    if not team_rules_ok(night_team, rules):
                        continue

                    n_names = []
                    for doc in night_team:
                        n_names.append(doc["name"])
                        shift_counts[doc["name"]] += 1

                    next_streaks = {}
                    for doc in doctors:
                        d_name = doc["name"]
                        if d_name in d_names or d_name in n_names:
                            next_streaks[d_name] = cur_streaks[d_name] + 1
                        else:
                            next_streaks[d_name] = 0

                    current.append((day, d_names, n_names))
                    backtrack(day + 1, set(n_names), next_streaks)
                    current.pop()

                    for name in n_names:
                        shift_counts[name] -= 1

                for name in d_names:
                    shift_counts[name] -= 1

        backtrack(2, set(night_names), streaks)


class SolverRunner:

    def __init__(self, config):
        self.config = config
        self.lock = threading.Lock()
        self.solutions = []
        self.processes = []
        self.result_queue = None
        self.stop_event = None
        self.run_event = None
        self.collector_thread = None
        self.running = False
        self.paused = False
        self.finished = False
        self.stop_reason = "idle"
        self.start_time = None
        self.pause_started = None
        self.paused_total = 0.0
        self.elapsed_final = 0.0

    def get_elapsed(self):
        if self.finished:
            return self.elapsed_final
        if self.start_time is None:
            return 0.0
        now = self.pause_started if self.pause_started is not None else time.monotonic()
        return max(0.0, now - self.start_time - self.paused_total)

    def start(self):
        with self.lock:
            if self.running:
                return False
            self.solutions = []
            self.processes = []
            self.paused = False
            self.finished = False
            self.stop_reason = "completed"
            self.paused_total = 0.0
            self.pause_started = None
            self.elapsed_final = 0.0
            self.start_time = time.monotonic()

        branches = get_first_day_branches(self.config)
        if not branches:
            with self.lock:
                self.elapsed_final = time.monotonic() - self.start_time
                self.finished = True
            return True

        num_workers = self.config["run"].get("workers", 2)
        actual_workers = min(num_workers, len(branches))

        self.result_queue = multiprocessing.Queue()
        self.stop_event = multiprocessing.Event()
        self.run_event = multiprocessing.Event()
        self.run_event.set()

        for i in range(actual_workers):
            chunk = []
            for j in range(i, len(branches), actual_workers):
                chunk.append(branches[j])
            proc = multiprocessing.Process(
                target=worker_task,
                args=(self.config, chunk, self.result_queue, self.stop_event, self.run_event),
            )
            proc.start()
            self.processes.append(proc)

        with self.lock:
            self.running = True

        self.collector_thread = threading.Thread(target=self.collect_loop, daemon=True)
        self.collector_thread.start()
        log_event(f"solver started with mode :{self.config['run']['mode']}| workers :{actual_workers}| branches : {len(branches)} ")
        return True

    def collect_loop(self):
        run_cfg = self.config["run"]
        mode = run_cfg["mode"]
        limit_count = run_cfg.get("limit_count", 0)
        timeout_sec = run_cfg.get("timeout_sec", 0)

        while any(p.is_alive() for p in self.processes) or not self.result_queue.empty():
            try:
                item = self.result_queue.get(timeout=0.05)
                with self.lock:
                    if mode == "LIMIT" and len(self.solutions) >= limit_count:
                        self.stop_event.set()
                    else:
                        self.solutions.append(item)
                        if mode == "LIMIT" and len(self.solutions) >= limit_count:
                            self.stop_reason = "limit"
                            self.stop_event.set()
            except queue.Empty:
                pass

            if mode == "TIMEOUT" and not self.paused and self.get_elapsed() >= timeout_sec:
                with self.lock:
                    if self.stop_reason == "completed":
                        self.stop_reason = "timeout"
                self.stop_event.set()

        for proc in self.processes:
            proc.join()

        while True:
            try:
                item = self.result_queue.get_nowait()
                with self.lock:
                    if mode != "LIMIT" or len(self.solutions) < limit_count:
                        self.solutions.append(item)
            except queue.Empty:
                break

        with self.lock:
            self.elapsed_final = self.get_elapsed()
            self.running = False
            self.paused = False
            self.finished = True
            found = len(self.solutions)
            reason = self.stop_reason
            elapsed = self.elapsed_final

        print(f"[Done] {reason} | Found: {found} | Time: {elapsed}s")
        log_event(f"solver finished | reason : {reason} | found : {found} | time: {elapsed}s")

    def pause(self):
        with self.lock:
            if not self.running or self.paused:
                return False
            self.paused = True
            self.pause_started = time.monotonic()
            self.run_event.clear()
            log_event("paused")
            return True


    def resume(self):
        with self.lock:
            if not self.running or not self.paused:
                return False
            self.paused_total += time.monotonic() - self.pause_started
            self.pause_started = None
            self.paused = False
            self.run_event.set()
            log_event("resumed")
            return True


    def stop(self, reason="stopped"):
        with self.lock:
            if not self.running:
                return False
            if self.pause_started is not None:
                self.paused_total += time.monotonic() - self.pause_started
                self.pause_started = None
            self.paused = False
            if self.stop_reason == "completed":
                self.stop_reason = reason
        self.stop_event.set()
        self.run_event.set()
        if self.collector_thread is not None:
            self.collector_thread.join()
        log_event(f"stoped \ reason : {reason}")
        return True


    def restart(self):
        self.stop(reason="restarted")
        self.start()

    def get_status(self):
        with self.lock:
            alive = sum(1 for p in self.processes if p.is_alive())
            total = len(self.processes)
            if self.running:
                state = "paused" if self.paused else "running"
            elif self.finished:
                state = f"finished ({self.stop_reason})"
            else:
                state = "idle"
            return {
                "state": state,
                "found": len(self.solutions),
                "alive_workers": alive,
                "total_workers": total,
                "elapsed": self.get_elapsed(),
            }

    def get_solutions(self):
        with self.lock:
            return list(self.solutions)


def solve(config):
    runner = SolverRunner(config)
    runner.start()
    if runner.collector_thread is not None:
        runner.collector_thread.join()
    return runner.solutions, runner.stop_reason, runner.elapsed_final


