from config_loader import load_config
from solver import solve


def run():
    try:
        config = load_config("config/vo1.json")
    except (FileNotFoundError, KeyError, ValueError) as e:
        print(f"config error: {e}")
        return
    doctors = ", ".join(doc["name"] for doc in config["doctors"])
    print(f"Mode: {config['run']['mode']}")
    print(f"Workers: {config['run']['workers']}")
    print(f"Days: {config['schedule']['days']}")
    print(f"Doctors: {doctors}")

    cmd = input("type 'start' to solve").strip().lower()
    if cmd != "start":
        return

    solutions = solve(config)
    for index, schedule in enumerate(solutions, start=1):
        lines = [f"day {d}: day={day_d}, night={night_d}" for d, day_d, night_d in schedule]
        print(f"{index} "+ " |" .join(lines))



if __name__ == "__main__":
    run()