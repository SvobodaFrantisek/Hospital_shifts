from config_loader import load_config
from solver import solve


def run():
    try:
        config = load_config("config/o4v.json")
    except (FileNotFoundError, KeyError, ValueError) as e:
        print(f"config error: {e}")
        return
    doctors = ", ".join(doc["name"] for doc in config["doctors"])
    print(f"Mode: {config['run']['mode']}")
    print(f"Workers: {config['run']['workers']}")
    print(f"Days: {config['schedule']['days']}")
    print(f"Doctors: {doctors}")

    cmd = input("type 'start' to solve: ").strip().lower()
    if cmd != "start":
        return

    solutions = solve(config)
    for index, schedule in enumerate(solutions, start=1):
        print(index)
        for day, day_doctor, night_doctor in schedule:
            day_str = ", ".join(day_doctor)
            night_str = ", ".join(night_doctor)
            print(f"day {day}| day - {day_str}, night -{night_str}")



if __name__ == "__main__":
    run()