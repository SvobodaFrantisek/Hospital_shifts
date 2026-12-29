from itertools import combinations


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


def solve(config):
    schedule_cfg = config["schedule"]
    days = schedule_cfg["days"]
    doctors = config["doctors"]
    rules = config.get("rules", {})

    solutions = []
    current = []
    shift_counts = {}
    initial_streaks = {}
    for doc in doctors:
        shift_counts[doc["name"]] = 0
        initial_streaks[doc["name"]] = 0

    def backtrack(day, prev_night_docs, streaks):
        if day > days:
            for doc in doctors:
                if shift_counts[doc["name"]] < doc.get("min_shifts", 0):
                    return
            solutions.append(list(current))
            return

        weekday = get_weekday(schedule_cfg, day)
        day_needed, day_quals = get_shift_info(schedule_cfg, weekday, "day")
        night_needed, night_quals = get_shift_info(schedule_cfg, weekday, "night")

        eligible_day = []
        for doc in doctors:
            if can_work_check(doc, day, weekday, "day", prev_night_docs, shift_counts, streaks, rules):
                eligible_day.append(doc)

        for day_team in combinations(eligible_day, day_needed):
            if not has_required_quals(day_team, day_quals):
                continue
            if not team_rules_ok(day_team, rules):
                continue

            day_names = []
            for doc in day_team:
                day_names.append(doc["name"])
                shift_counts[doc["name"]] += 1

            eligible_night = []
            for doc in doctors:
                if doc["name"] in day_names:
                    continue
                if can_work_check(doc, day, weekday, "night", prev_night_docs, shift_counts, streaks, rules):
                    eligible_night.append(doc)

            for night_team in combinations(eligible_night, night_needed):
                if not has_required_quals(night_team, night_quals):
                    continue
                if not team_rules_ok(night_team, rules):
                    continue

                night_names = []
                for doc in night_team:
                    night_names.append(doc["name"])
                    shift_counts[doc["name"]] += 1

                next_streaks = {}
                for doc in doctors:
                    d_name = doc["name"]
                    if d_name in day_names or d_name in night_names:
                        next_streaks[d_name] = streaks[d_name] + 1
                    else:
                        next_streaks[d_name] = 0

                current.append((day, day_names, night_names))
                backtrack(day + 1, set(night_names), next_streaks)
                current.pop()

                for name in night_names:
                    shift_counts[name] -= 1

            for name in day_names:
                shift_counts[name] -= 1

    backtrack(1, set(), initial_streaks)
    return solutions
