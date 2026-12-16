import json


class RunData:
    # everything that is known about one finished or running simulation
    def __init__(self, data):
        self.name = data["name"]
        self.seed = data.get("seed")
        self.tick = data["tick"]
        self.settings = data["settings"]
        self.initial_settings = data.get("initial_settings", data["settings"])
        self.species = data["species"]
        self.pressures = data.get("pressures", {})
        self.history = data["history"]
        self.events = data["events"]
        self.setting_changes = data["setting_changes"]
        self.mutation_log = data.get("mutation_log", [])

    @classmethod
    def from_world(cls, world):
        return cls(world.to_dict())

    def to_dict(self):
        return {
            "name": self.name,
            "seed": self.seed,
            "tick": self.tick,
            "settings": self.settings,
            "initial_settings": self.initial_settings,
            "species": self.species,
            "pressures": self.pressures,
            "history": self.history,
            "events": self.events,
            "setting_changes": self.setting_changes,
            "mutation_log": self.mutation_log
        }

    def save_json(self, path):
        with open(path, "w", encoding="utf-8") as file:
            json.dump(self.to_dict(), file)

    @classmethod
    def load_json(cls, path):
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)

        for key in ("name", "tick", "settings", "species", "history", "events", "setting_changes"):
            if key not in data:
                raise ValueError(f"The run file is missing '{key}'.")

        return cls(data)

    def species_names(self):
        names = []

        for row in self.history:
            if row["species"] not in names:
                names.append(row["species"])

        return names

    def series(self, species, field):
        ticks = []
        values = []

        for row in self.history:
            if row["species"] == species:
                ticks.append(row["tick"])
                values.append(row[field])

        return ticks, values

    def last_row(self, species):
        last = None

        for row in self.history:
            if row["species"] == species:
                last = row

        return last

    def summary(self):
        result = {"name": self.name, "ticks": self.tick, "species": {}}

        for species in self.species_names():
            ticks, populations = self.series(species, "population")
            last = self.last_row(species)

            result["species"][species] = {
                "final_population": populations[-1],
                "peak_population": max(populations),
                "mean_population": sum(populations) / len(populations),
                "final_speed": last["mean_speed"],
                "final_vision": last["mean_vision"],
                "final_size": last["mean_size"],
                "final_efficiency": last["mean_efficiency"],
                "extinct": populations[-1] == 0
            }

        result["events"] = len(self.events)

        return result
