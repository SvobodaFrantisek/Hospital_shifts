from config_loader import load_config
from solver import SolverRunner
from save_logs import log_event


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
    print("commands: start, pause, resume, status, stop, restart, show, exit")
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

        elif cmd == "exit":
            runner.stop()
            log_event("app stopped")
            break

        else:
            print("unknown command")


if __name__ == "__main__":
    run()