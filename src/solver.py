"""Parallel backtracking solver for hospital shifts. Author: Frantisek Michael Svoboda."""

from itertools import combinations
import multiprocessing
import queue
import threading
import time
from save_logs import log_event


def get_weekday(schedule_config, day):
    """Return weekday number (1=Monday .. 7=Sunday) for a given schedule day."""
    start_weekday = schedule_config.get("start_weekday", 1)
    return ((start_weekday - 1 + day - 1) % 7) + 1


def is_available(doctor, day, weekday):
    """Check whether a doctor is available on the given day and weekday."""
    if day in doctor.get("available_days_override", []):
        return True
    if day in doctor.get("unavailable_days", []):
        return False
    if weekday in doctor.get("unavailable_weekdays", []):
        return False
    for start_day, end_day in doctor.get("unavailable_ranges", []):
        if start_day <= day <= end_day:
            return False
    return True


def can_work_check(doctor, day, weekday, shift, previous_night_doctors, shift_counts, days_in_row, rules):
    """Check all individual rules for assigning a doctor to a specific shift."""
    name = doctor["name"]

    if not is_available(doctor, day, weekday):
        return False

    allowed_shifts = doctor.get("allowed_shifts", ["day", "night"])
    if shift not in allowed_shifts:
        return False

    if rules.get("no_day_after_night", False) and shift == "day" and name in previous_night_doctors:
        return False

    no_consecutive_nights = doctor.get("no_consecutive_nights", rules.get("no_consecutive_nights", False))
    if no_consecutive_nights and shift == "night" and name in previous_night_doctors:
        return False

    max_days_in_row = doctor.get("max_consecutive_days", rules.get("max_consecutive_days"))
    if max_days_in_row is not None and days_in_row[name] >= max_days_in_row:
        return False

    max_shifts = doctor.get("max_shifts")
    if max_shifts is not None and shift_counts[name] >= max_shifts:
        return False

    return True


def has_required_qualifications(team, required_qualifications):
    """Check that the shift team meets all required qualification counts."""
    for qualification, needed in required_qualifications.items():
        count = 0
        for doctor in team:
            if qualification in doctor.get("qualifications", []):
                count += 1
        if count < needed:
            return False
    return True


def team_rules_ok(team, rules):
    """Check team relationship rules (cannot/must work together, supervision)."""
    names = set()
    for doctor in team:
        names.add(doctor["name"])

    for pair in rules.get("cannot_work_together", []):
        if pair[0] in names and pair[1] in names:
            return False

    for pair in rules.get("must_work_together", []):
        has_first = pair[0] in names
        has_second = pair[1] in names
        if has_first != has_second:
            return False

    for doctor in team:
        supervisors = doctor.get("must_work_with_any", [])
        if supervisors:
            found = False
            for supervisor in supervisors:
                if supervisor in names:
                    found = True
                    break
            if not found:
                return False

    return True


def get_shift_info(schedule_config, weekday, shift_name):
    """Return required doctor count and required qualifications for a shift."""
    is_weekend = weekday >= 6
    shifts = schedule_config.get("shifts", {})
    info = shifts.get(shift_name, {})

    if is_weekend:
        needed = info.get("weekend_count", 1)
    else:
        needed = info.get("weekday_count", 1)

    required_qualifications = info.get("required_quals", {})
    return needed, required_qualifications


def get_day_options(config, day, previous_night_doctors, shift_counts, days_in_row):
    """Generate all valid (day_names, night_names) combinations for one day."""
    schedule_config = config["schedule"]
    doctors = config["doctors"]
    rules = config.get("rules", {})
    weekday = get_weekday(schedule_config, day)
    day_needed, day_qualifications = get_shift_info(schedule_config, weekday, "day")
    night_needed, night_qualifications = get_shift_info(schedule_config, weekday, "night")

    valid_day_doctors = []
    for doctor in doctors:
        if can_work_check(doctor, day, weekday, "day", previous_night_doctors, shift_counts, days_in_row, rules):
            valid_day_doctors.append(doctor)

    for day_team in combinations(valid_day_doctors, day_needed):
        if not has_required_qualifications(day_team, day_qualifications):
            continue
        if not team_rules_ok(day_team, rules):
            continue

        day_names = []
        for doctor in day_team:
            day_names.append(doctor["name"])

        valid_night_doctors = []
        for doctor in doctors:
            if doctor["name"] in day_names:
                continue
            if can_work_check(doctor, day, weekday, "night", previous_night_doctors, shift_counts, days_in_row, rules):
                valid_night_doctors.append(doctor)

        for night_team in combinations(valid_night_doctors, night_needed):
            if not has_required_qualifications(night_team, night_qualifications):
                continue
            if not team_rules_ok(night_team, rules):
                continue

            night_names = []
            for doctor in night_team:
                night_names.append(doctor["name"])
            yield day_names, night_names


def has_impossible_day(config):
    """Check if any day lacks enough available or qualified doctors."""
    schedule_config = config["schedule"]
    days = schedule_config["days"]
    doctors = config["doctors"]

    for day in range(1, days + 1):
        weekday = get_weekday(schedule_config, day)
        day_needed, day_qualifications = get_shift_info(schedule_config, weekday, "day")
        night_needed, night_qualifications = get_shift_info(schedule_config, weekday, "night")

        available_doctors = []
        day_doctors = []
        night_doctors = []
        for doctor in doctors:
            if not is_available(doctor, day, weekday):
                continue
            available_doctors.append(doctor)
            allowed_shifts = doctor.get("allowed_shifts", ["day", "night"])
            if "day" in allowed_shifts:
                day_doctors.append(doctor)
            if "night" in allowed_shifts:
                night_doctors.append(doctor)

        if len(available_doctors) < day_needed + night_needed:
            return True
        if len(day_doctors) < day_needed or len(night_doctors) < night_needed:
            return True
        if not has_required_qualifications(day_doctors, day_qualifications):
            return True
        if not has_required_qualifications(night_doctors, night_qualifications):
            return True

    return False


def get_day_one_options(config):
    """Build independent day-1 options to split work across worker processes."""
    doctors = config["doctors"]
    zero_counts = {}
    zero_days_in_row = {}
    for doctor in doctors:
        zero_counts[doctor["name"]] = 0
        zero_days_in_row[doctor["name"]] = 0
    return list(get_day_options(config, 1, set(), zero_counts, zero_days_in_row))


def wait_if_paused(run_event, stop_event):
    """Block worker while paused; return False if stop was requested."""
    while not run_event.is_set():
        if stop_event.is_set():
            return False
        run_event.wait(timeout=0.05)
    return not stop_event.is_set()


def worker_task(worker_id, config, day_one_options, result_queue, stop_event, run_event):
    """Run backtracking search over assigned day-1 options in a worker process."""
    days = config["schedule"]["days"]
    doctors = config["doctors"]
    log_event(f"Worker-{worker_id} started | options: {len(day_one_options)}")

    for day_names, night_names in day_one_options:
        if not wait_if_paused(run_event, stop_event):
            break

        shift_counts = {}
        days_in_row = {}
        for doctor in doctors:
            name = doctor["name"]
            if name in day_names or name in night_names:
                shift_counts[name] = 1
                days_in_row[name] = 1
            else:
                shift_counts[name] = 0
                days_in_row[name] = 0

        current_schedule = [(1, day_names, night_names)]

        def backtrack(day, previous_night_doctors, current_days_in_row):
            if not wait_if_paused(run_event, stop_event):
                return

            if day > days:
                for doctor in doctors:
                    if shift_counts[doctor["name"]] < doctor.get("min_shifts", 0):
                        return
                while not stop_event.is_set():
                    try:
                        result_queue.put(list(current_schedule), timeout=0.05)
                        break
                    except queue.Full:
                        pass
                return

            days_left = days - day + 1
            for doctor in doctors:
                if shift_counts[doctor["name"]] + days_left < doctor.get("min_shifts", 0):
                    return

            for next_day_names, next_night_names in get_day_options(
                config, day, previous_night_doctors, shift_counts, current_days_in_row
            ):
                if stop_event.is_set():
                    return

                for name in next_day_names:
                    shift_counts[name] += 1
                for name in next_night_names:
                    shift_counts[name] += 1

                next_days_in_row = {}
                for doctor in doctors:
                    name = doctor["name"]
                    if name in next_day_names or name in next_night_names:
                        next_days_in_row[name] = current_days_in_row[name] + 1
                    else:
                        next_days_in_row[name] = 0

                current_schedule.append((day, next_day_names, next_night_names))
                backtrack(day + 1, set(next_night_names), next_days_in_row)
                current_schedule.pop()

                for name in next_night_names:
                    shift_counts[name] -= 1
                for name in next_day_names:
                    shift_counts[name] -= 1

        backtrack(2, set(night_names), days_in_row)

    log_event(f"Worker-{worker_id} finished")


class ShiftPlanner:
    """Manages parallel worker processes, synchronization, and runtime control."""

    def __init__(self, config):
        self._config = config
        self._max_stored = config["run"].get("max_stored", 10000)
        self._lock = threading.Lock()
        self._result_queue = None
        self._stop_event = None
        self._run_event = None
        self._reader_thread = None
        self._running = False
        self._reset_state()

    def _reset_state(self):
        """Reset run state before a new search."""
        self._solutions = []
        self._found_count = 0
        self._processes = []
        self._paused = False
        self._finished = False
        self._stop_reason = "idle"
        self._start_time = None
        self._pause_started = None
        self._paused_total = 0.0
        self._final_time = 0.0

    def _get_time(self):
        """Return active run time in seconds (caller must hold self._lock)."""
        if self._finished:
            return self._final_time
        if self._start_time is None:
            return 0.0
        now = self._pause_started if self._pause_started is not None else time.monotonic()
        return max(0.0, now - self._start_time - self._paused_total)

    def start(self):
        """Start parallel schedule search. Returns False if already running."""
        with self._lock:
            if self._running:
                return False
            self._reset_state()
            self._stop_reason = "completed"
            self._start_time = time.monotonic()

        if has_impossible_day(self._config):
            day_one_options = []
        else:
            day_one_options = get_day_one_options(self._config)
        if not day_one_options:
            with self._lock:
                self._final_time = time.monotonic() - self._start_time
                self._finished = True
                run_time = self._final_time
            print(f"done | completed | found: 0 | time: {run_time:.2f}s")
            log_event(f"solver finished | reason: completed | found: 0 | time: {run_time:.2f}s")
            return True

        wanted_workers = self._config["run"].get("workers", 2)
        worker_count = min(wanted_workers, len(day_one_options))

        self._result_queue = multiprocessing.Queue(maxsize=1000)
        self._stop_event = multiprocessing.Event()
        self._run_event = multiprocessing.Event()
        self._run_event.set()

        for worker_index in range(worker_count):
            worker_part = []
            for option_index in range(worker_index, len(day_one_options), worker_count):
                worker_part.append(day_one_options[option_index])
            worker_args = (worker_index + 1, self._config, worker_part, self._result_queue, self._stop_event, self._run_event)
            process = multiprocessing.Process(target=worker_task, name=f"Worker-{worker_index + 1}", args=worker_args)
            process.start()
            self._processes.append(process)

        with self._lock:
            self._running = True

        self._reader_thread = threading.Thread(target=self._read_results, daemon=True)
        self._reader_thread.start()
        log_event(
            f"solver started | mode: {self._config['run']['mode']} | workers: {worker_count} | options: {len(day_one_options)}"
        )
        return True

    def _any_worker_alive(self):
        """Return True if at least one worker process is still running."""
        for process in self._processes:
            if process.is_alive():
                return True
        return False

    def _read_results(self):
        """Collect solutions from worker queue and enforce LIMIT / TIMEOUT modes."""
        run_config = self._config["run"]
        mode = run_config["mode"]
        limit_count = run_config.get("limit_count", 0)
        timeout_sec = run_config.get("timeout_sec", 0)

        while self._any_worker_alive() or not self._result_queue.empty():
            try:
                item = self._result_queue.get(timeout=0.05)
                with self._lock:
                    if mode == "LIMIT" and self._found_count >= limit_count:
                        self._stop_event.set()
                    else:
                        self._found_count += 1
                        if len(self._solutions) < self._max_stored:
                            self._solutions.append(item)
                        if mode == "LIMIT" and self._found_count >= limit_count:
                            self._stop_reason = "limit"
                            self._stop_event.set()
            except queue.Empty:
                pass

            if mode == "TIMEOUT":
                with self._lock:
                    if not self._paused and self._get_time() >= timeout_sec:
                        if self._stop_reason == "completed":
                            self._stop_reason = "timeout"
                        self._stop_event.set()

        for process in self._processes:
            process.join()

        while True:
            try:
                item = self._result_queue.get_nowait()
                with self._lock:
                    if mode != "LIMIT" or self._found_count < limit_count:
                        self._found_count += 1
                        if len(self._solutions) < self._max_stored:
                            self._solutions.append(item)
            except queue.Empty:
                break

        with self._lock:
            self._final_time = self._get_time()
            self._running = False
            self._paused = False
            self._finished = True
            found = self._found_count
            reason = self._stop_reason
            run_time = self._final_time

        print(f"done | {reason} | found: {found} | time: {run_time:.2f}s")
        log_event(f"solver finished | reason: {reason} | found: {found} | time: {run_time:.2f}s")

    def pause(self):
        """Pause all workers. Returns False if not running or already paused."""
        with self._lock:
            if not self._running or self._paused:
                return False
            self._paused = True
            self._pause_started = time.monotonic()
            self._run_event.clear()
            log_event("paused")
            return True

    def resume(self):
        """Resume paused workers. Returns False if not paused."""
        with self._lock:
            if not self._running or not self._paused:
                return False
            self._paused_total += time.monotonic() - self._pause_started
            self._pause_started = None
            self._paused = False
            self._run_event.set()
            log_event("resumed")
            return True

    def stop(self, reason="stopped"):
        """Stop all workers and reader thread cleanly."""
        with self._lock:
            if not self._running:
                return False
            if self._pause_started is not None:
                self._paused_total += time.monotonic() - self._pause_started
                self._pause_started = None
            self._paused = False
            if self._stop_reason == "completed":
                self._stop_reason = reason
        self._stop_event.set()
        self._run_event.set()
        self.wait()
        log_event(f"stopped | reason: {reason}")
        return True

    def restart(self):
        """Stop current computation and start again from the beginning."""
        self.stop(reason="restarted")
        self.start()

    def wait(self):
        """Wait until the reader thread finishes."""
        if self._reader_thread is not None:
            self._reader_thread.join()

    def get_status(self):
        """Return a snapshot of solver state, timing, and individual workers."""
        with self._lock:
            workers_status = []
            alive = 0
            for process in self._processes:
                is_alive = process.is_alive()
                if is_alive:
                    alive += 1
                workers_status.append({
                    "name": process.name,
                    "pid": process.pid,
                    "alive": is_alive,
                })
            total = len(workers_status)

            if self._running:
                state = "paused" if self._paused else "running"
            elif self._finished:
                state = f"finished - {self._stop_reason}"
            else:
                state = "idle"

            return {
                "state": state,
                "stop_reason": self._stop_reason,
                "found": self._found_count,
                "alive_workers": alive,
                "total_workers": total,
                "workers": workers_status,
                "time": self._get_time(),
            }

    def get_solutions(self):
        """Return a copy of all currently found schedules."""
        with self._lock:
            return list(self._solutions)


def solve(config):
    """Run the solver to completion and return (solutions, stop_reason, run_time)."""
    planner = ShiftPlanner(config)
    planner.start()
    planner.wait()
    status = planner.get_status()
    return planner.get_solutions(), status["stop_reason"], status["time"]
