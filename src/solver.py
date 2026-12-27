def solve(config):
    days = config["schedule"]["days"]
    doctors = [doc["name"] for doc in config["doctors"]]
    solutions= []
    current = []

    def backtray(day):
        if day > days:
            solutions.append(list(current))
            return
        for dooctor_day in doctors:
            for doctor_night in doctors:
                if dooctor_day == doctor_night:
                    continue
                current.append((day,dooctor_day,doctor_night))
                backtray(day+1)
                current.pop()

    backtray(1)
    return solutions