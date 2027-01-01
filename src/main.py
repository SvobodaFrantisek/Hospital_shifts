"""Interactive CLI entry point for Hospital Shifts. Author: Frantisek Michael Svoboda."""

from datetime import datetime
import os
import sys
from config_loader import load_config
from save_logs import log_event
from solver import ShiftPlanner, get_weekday


def get_config_path(file_name):
    """Resolve config path either directly or inside the config/ directory."""
    if os.path.exists(file_name):
        return file_name
    return os.path.join("config", file_name)


def pick_config_file():
    """Select config file from CLI argument or interactively from config/."""
    if len(sys.argv) > 1:
        return sys.argv[1]

    if os.path.isdir("config"):
        config_files = []
        for name in os.listdir("config"):
            if name.endswith(".json"):
                config_files.append(name)
        config_files.sort()
        if config_files:
            print("Available configs: " + ", ".join(config_files))

    selected = input("Config file - Enter = large.json: ").strip()
    if selected == "":
        return "large.json"
    return selected


def print_config_info(file_name, config):
    """Print basic summary of the loaded configuration."""
    doctors = ", ".join(doctor["name"] for doctor in config["doctors"])
    print(f"Config: {file_name}")
    print(f"Mode: {config['run']['mode']}")
    print(f"Workers: {config['run'].get('workers', 1)}")
    print(f"Days: {config['schedule']['days']}")
    print(f"Doctors: {doctors}")


def export_schedules(file_name, config, planner):
    """Export all found schedules to a readable text file in exports/."""
    solutions = planner.get_solutions()
    if not solutions:
        print("nothing to export")
        return

    os.makedirs("exports", exist_ok=True)
    now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_path = f"exports/schedule_{now}.txt"
    status = planner.get_status()
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    with open(output_path, "w", encoding="utf-8") as export_file:
        export_file.write(f"Config: {file_name}\n")
        export_file.write(f"Exported: {now}\n")
        export_file.write(f"Total schedules: {len(solutions)} | Total found: {status['found']} | Time: {status['time']:.2f}s\n")

        for index, schedule in enumerate(solutions, start=1):
            export_file.write(f"schedule {index}\n")
            export_file.write("By day:\n")
            for day, day_doctors, night_doctors in schedule:
                weekday = get_weekday(config["schedule"], day)
                weekday_name = day_names[weekday - 1]
                day_text = ", ".join(day_doctors)
                night_text = ", ".join(night_doctors)
                export_file.write(f"  Day {day} - {weekday_name} | day: {day_text} | night: {night_text}\n")

            export_file.write("By doctor:\n")
            for doctor in config["doctors"]:
                name = doctor["name"]
                shifts = []
                for day, day_doctors, night_doctors in schedule:
                    weekday = get_weekday(config["schedule"], day)
                    weekday_name = day_names[weekday - 1]
                    if name in day_doctors:
                        shifts.append(f"Day {day} - {weekday_name} - day shift")
                    elif name in night_doctors:
                        shifts.append(f"Day {day} - {weekday_name} - night shift")

                export_file.write(f"  {name} - {len(shifts)} shifts:\n")
                if not shifts:
                    export_file.write("    no shifts\n")
                else:
                    for shift_text in shifts:
                        export_file.write(f"    - {shift_text}\n")

    log_event(f"Exported {len(solutions)} schedules to {output_path}")
    print(f"exported to {output_path}")


def main():
    """Run interactive console loop for controlling the schedule solver."""
    file_name = pick_config_file()

    try:
        config = load_config(get_config_path(file_name))
    except (FileNotFoundError, KeyError, ValueError, TypeError, OSError) as error:
        print(f"config error: {error}")
        log_event(f"config error: {error}")
        return

    print_config_info(file_name, config)
    print("commands: start, pause, resume, status, stop, restart, show, show all, export, load <file>, exit")
    log_event(f"loaded config: {file_name}")
    planner = ShiftPlanner(config)

    while True:
        try:
            user_input = input("").strip()
        except (KeyboardInterrupt, EOFError):
            planner.stop()
            log_event("app stopped")
            break

        if user_input == "":
            continue

        command = user_input.lower()

        if command == "start":
            if planner.start():
                print("started")
            else:
                print("already running")

        elif command == "pause":
            if planner.pause():
                print("paused")
            else:
                print("cannot pause")

        elif command == "resume":
            if planner.resume():
                print("resumed")
            else:
                print("not paused")

        elif command == "status":
            status = planner.get_status()
            print(
                f"state: {status['state']}, found: {status['found']}, "
                f"workers: {status['alive_workers']}/{status['total_workers']}, "
                f"time: {status['time']:.2f}s"
            )
            for worker in status["workers"]:
                if not worker["alive"]:
                    worker_state = "done"
                elif status["state"] == "paused":
                    worker_state = "paused"
                else:
                    worker_state = "working"
                print(f"  {worker['name']} | pid {worker['pid']} - {worker_state}")

        elif command == "stop":
            if planner.stop():
                print("stopped")
            else:
                print("not running")

        elif command == "restart":
            planner.restart()
            print("restarted")

        elif command == "show" or command == "show all":
            solutions = planner.get_solutions()
            status = planner.get_status()
            print(f"Total found: {status['found']}, stored: {len(solutions)}")
            if command == "show":
                to_print = solutions[:10]
            else:
                to_print = solutions

            for index, schedule in enumerate(to_print, start=1):
                print(index)
                for day, day_doctors, night_doctors in schedule:
                    day_text = ", ".join(day_doctors)
                    night_text = ", ".join(night_doctors)
                    print(f"day {day} | day: {day_text} | night: {night_text}")

        elif command == "export":
            export_schedules(file_name, config, planner)

        elif command.startswith("load "):
            new_file = user_input[5:].strip()
            try:
                new_config = load_config(get_config_path(new_file))
            except (FileNotFoundError, KeyError, ValueError, TypeError, OSError) as error:
                print(f"config error: {error}")
                log_event(f"config error: {error}")
                continue
            planner.stop()
            file_name = new_file
            config = new_config
            planner = ShiftPlanner(config)
            print_config_info(file_name, config)
            log_event(f"loaded config: {file_name}")

        elif command == "exit":
            planner.stop()
            log_event("app stopped")
            break

        else:
            print("unknown command")


if __name__ == "__main__":
    main()
