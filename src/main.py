from datetime import datetime
from config_loader import load_config
from save_logs import log_event
from solver import SolverRunner, get_weekday


def run():
    file_name = "r5x.json"

    try:
        config = load_config("config/" + file_name)
    except (FileNotFoundError, KeyError, ValueError) as e:
        print(f"config error: {e}")
        log_event(f"config error:{e} ")
        return

    doctors = ", ".join(doc["name"] for doc in config["doctors"])
    print(f"Mode: {config['run']['mode']}")
    print(f"Workers: {config['run']['workers']}")
    print(f"Days: {config['schedule']['days']}")
    print(f"Doctors: {doctors}")
    print("commands: start, pause, resume, status, stop, restart, show, export, exit")
    log_event("loaded config")
    runner = SolverRunner(config)

    while True:
        cmd = input("").strip().lower()

        if cmd == "":
            continue

        elif cmd == "start":
            if runner.start():
                print("started")
            else:
                print("already running")

        elif cmd == "pause":
            if runner.pause():
                print("paused")
            else:
                print("cannot pause")

        elif cmd == "resume":
            if runner.resume():
                print("resumed")
            else:
                print("not paused")

        elif cmd == "status":
            st = runner.get_status()
            print(f"state: {st['state']}, found: {st['found']}, workers: {st['alive_workers']}/{st['total_workers']}, time: {st['elapsed']}s")

        elif cmd == "stop":
            if runner.stop():
                print("stopped")
            else:
                print("not running")

        elif cmd == "restart":
            runner.restart()
            print("restarted")

        elif cmd == "show" or cmd == "show all":
            solutions = runner.get_solutions()
            print(f"Total found: {len(solutions)}")
            if cmd == "show":
                to_print = solutions[:10]
            else:
                to_print = solutions

            for index, schedule in enumerate(to_print, start=1):
                print(index)
                for day, day_doctor, night_doctor in schedule:
                    day_str = ", ".join(day_doctor)
                    night_str = ", ".join(night_doctor)
                    print(f"day {day}| day - {day_str}, night -{night_str}")

        elif cmd == "export":
            solutions = runner.get_solutions()
            if not solutions:
                print("nothing to export")
                continue
            now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            out_path = f"exports/schedule_{now}.txt"
            st = runner.get_status()
            day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

            with open(out_path, "w", encoding="utf-8") as f:
                f.write(f"Config : {file_name}\n")
                f.write(f"Exported : {now}\n")
                f.write(f"total schedules : {len(solutions)} | Time: {st['elapsed']:.2f}s\n")
                for index, schedule in enumerate(solutions, start=1):
                    f.write(f"SCHEDULE number: {index}\n")
                    f.write("By day:\n")
                    for day, day_doctor, night_doctor in schedule:
                        wd = get_weekday(config["schedule"], day)
                        wd_name = day_names[wd - 1]
                        day_str = ", ".join(day_doctor)
                        night_str = ", ".join(night_doctor)
                        f.write(f"  Day {day} - {wd_name} | day: {day_str} | night: {night_str}\n")
                    f.write("By doctor:\n")
                    for doc in config["doctors"]:
                        name = doc["name"]
                        shifts = []
                        for day, day_doctor, night_doctor in schedule:
                            wd = get_weekday(config["schedule"], day)
                            wd_name = day_names[wd - 1]
                            if name in day_doctor:
                                shifts.append(f"Day {day} - {wd_name} - day shift")
                            elif name in night_doctor:
                                shifts.append(f"Day {day} - {wd_name} - night shift")
                        f.write(f"  {name} - {len(shifts)} shifts:\n")
                        if not shifts:
                            f.write("    no shifts\n")
                        else:
                            for s in shifts:
                                f.write(f"-{s}\n")
            log_event(f"Exported {len(solutions)} schedules to {out_path}")

        elif cmd == "exit":
            runner.stop()
            log_event("app stopped")
            break

        else:
            print("unknown command")


if __name__ == "__main__":
    run()