import math
import random

from properties.classes.speciesbehavior.organisms.creatures.creature import SAFE_FOOD_GAP, Creature
from properties.classes.speciesbehavior.organisms.creatures.traits import (
    TRAIT_LIMITS,
    check_traits
)

# smallest value, largest value and the type of every setting the user can change
SETTING_LIMITS = {
    "starting_population": (1, 200, int),
    "food_availability": (0, 150, int),
    "food_spawn_rate": (0.0, 2.0, float),
    "mutation_rate": (0.0, 1.0, float),
    "energy_consumption": (0.1, 3.0, float),
    "hazard_count": (0, 20, int),
    "simulation_speed": (1, 20, int),
    "world_size": (5, 30, int)
}

DEFAULT_SETTINGS = {
    "starting_population": 20,
    "food_availability": 60,
    "food_spawn_rate": 0.5,
    "mutation_rate": 0.1,
    "energy_consumption": 1.0,
    "hazard_count": 3,
    "simulation_speed": 1,
    "world_size": 10
}

# each pressure multiplies one setting while it is switched on
PRESSURES = {
    "famine": ("food_spawn_rate", 0.25),
    "hazard surge": ("hazard_count", 3.0),
    "high energy cost": ("energy_consumption", 1.5)
}

MAX_CREATURES = 300
EFFECT_INTERVAL = 200
EFFECT_SHARE = 0.05
MUTATION_LOG_LIMIT = 5000


# uneaten food rots after this many ticks, so old food never fills the arena
FOOD_LIFETIME = 600


class Food:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.age = 0


class Hazard:
    def __init__(self, x, y):
        self.x = x
        self.y = y


class CreatureWorld:
    def __init__(self, settings=None, seed=None, name="Creature run"):
        self.name = name
        self.seed = seed
        self.rng = random.Random(seed)

        self.settings = dict(DEFAULT_SETTINGS)

        if settings is not None:
            for key, value in settings.items():
                self.settings[key] = self.check_setting(key, value)

        self.initial_settings = dict(self.settings)
        self.initial_species = []
        self.max_creatures = MAX_CREATURES

        self.tick = 0
        self.creatures = []
        self.newborns = []
        self.food = []
        self.safe_food = []
        self.hazards = []
        self.species = {}
        self.pressures = {}
        self.pressure_baselines = {}

        self.history = []
        self.events = []
        self.setting_changes = []
        self.mutation_log = []
        self.warnings = []
        self.seen_species = set()
        self.paused = False
        self.last_id = 0

        self.sync_hazards()

    @property
    def width(self):
        return self.settings["world_size"]

    @property
    def height(self):
        return self.settings["world_size"]

    def next_id(self):
        self.last_id += 1
        return self.last_id

    def check_setting(self, name, value):
        if name not in SETTING_LIMITS:
            raise ValueError(f"'{name}' is not a setting.")

        smallest, largest, kind = SETTING_LIMITS[name]

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a number.")

        if value < smallest or value > largest:
            raise ValueError(f"{name} must be between {smallest} and {largest}.")

        return kind(value)

    def record(self, category, cause, effect):
        self.events.append({
            "tick": self.tick,
            "category": category,
            "cause": cause,
            "effect": effect
        })

    def record_mutations(self, child, changes):
        for trait, old, new in changes:
            if len(self.mutation_log) < MUTATION_LOG_LIMIT:
                self.mutation_log.append({
                    "tick": self.tick,
                    "creature_id": child.creature_id,
                    "species": child.species_name,
                    "trait": trait,
                    "old": old,
                    "new": new
                })

    def effective(self, name):
        value = self.settings[name]

        for pressure, active in self.pressures.items():
            if active and PRESSURES[pressure][0] == name:
                value = value * PRESSURES[pressure][1]

        kind = SETTING_LIMITS[name][2]

        if kind is int:
            return int(round(value))

        return value

    def random_position(self):
        return self.rng.uniform(0, self.width), self.rng.uniform(0, self.height)

    def safe_position(self):
        # new food is not placed next to a hazard, though it may be after a few failed tries
        for attempt in range(6):
            x, y = self.random_position()

            if all(math.hypot(x - hazard.x, y - hazard.y) >= SAFE_FOOD_GAP for hazard in self.hazards):
                return x, y

        return x, y

    def add_species(self, name, traits, count):
        traits = check_traits(traits)

        if name.strip() == "":
            raise ValueError("A species needs a name.")

        if count < 1:
            raise ValueError("The starting population must be at least 1.")

        self.species[name] = traits
        self.initial_species.append((name, dict(traits), count))

        for number in range(count):
            self.spawn_creature(name, traits)

        self.record("species", f"Species {name} added", f"{count} creatures start with the chosen traits")

    def spawn_creature(self, name, traits):
        x, y = self.random_position()
        creature = Creature(self.next_id(), name, x, y, traits)
        self.creatures.append(creature)

        return creature

    def set_setting(self, name, value):
        value = self.check_setting(name, value)
        old = self.settings[name]

        if value == old:
            return

        self.settings[name] = value
        self.apply_setting(name)

        self.setting_changes.append({
            "tick": self.tick,
            "parameter": name,
            "old": old,
            "new": value
        })

        self.record("user change", f"{name} changed from {old} to {value}", self.describe_change(name))

    def describe_change(self, name):
        descriptions = {
            "starting_population": "The number of creatures was adjusted straight away",
            "food_availability": "The most food allowed at once changed",
            "food_spawn_rate": "New food now appears at the new rate",
            "mutation_rate": "Offspring now mutate at the new rate",
            "energy_consumption": "Every creature now uses energy at the new rate",
            "hazard_count": "Hazards were added or removed straight away",
            "simulation_speed": "The simulation now runs at the new speed",
            "world_size": "The arena was resized straight away"
        }

        return descriptions[name]

    # a change must work at once, so the world is brought into line with the new value
    def apply_setting(self, name):
        if name == "food_availability":
            del self.food[self.effective("food_availability"):]

        elif name == "hazard_count":
            self.sync_hazards()

        elif name == "world_size":
            for thing in self.creatures + self.food + self.hazards:
                thing.x = min(thing.x, self.width)
                thing.y = min(thing.y, self.height)

        elif name == "starting_population":
            self.match_population(self.settings["starting_population"])

    def match_population(self, target):
        if not self.species:
            return

        names = list(self.species)

        while len(self.creatures) < target and len(self.creatures) < self.max_creatures:
            name = names[len(self.creatures) % len(names)]
            self.spawn_creature(name, self.species[name])

        if len(self.creatures) > target:
            self.creatures.sort(key=lambda creature: creature.energy, reverse=True)
            del self.creatures[target:]

    def sync_hazards(self):
        target = self.effective("hazard_count")

        while len(self.hazards) < target:
            x, y = self.random_position()
            self.hazards.append(Hazard(x, y))

        del self.hazards[target:]

    def set_pressure(self, name, active):
        if name not in PRESSURES:
            raise ValueError(f"'{name}' is not a pressure.")

        if bool(self.pressures.get(name, False)) == bool(active):
            return

        self.pressures[name] = bool(active)
        setting = PRESSURES[name][0]

        if active:
            self.pressure_baselines[name] = self.take_baseline()
            self.record("pressure", f"{name.title()} switched on", f"{setting} is now multiplied by {PRESSURES[name][1]}")
        else:
            self.pressure_baselines.pop(name, None)
            self.record("pressure", f"{name.title()} switched off", f"{setting} returns to its normal value")

        if setting == "hazard_count":
            self.sync_hazards()

    def spawn_food(self):
        rate = self.effective("food_spawn_rate")
        limit = self.effective("food_availability")
        number = int(rate)

        if self.rng.random() < rate - number:
            number += 1

        for count in range(number):
            if len(self.food) < limit:
                x, y = self.safe_position()
                self.food.append(Food(x, y))

    def mean_traits(self, creatures=None):
        if creatures is None:
            creatures = self.creatures

        if not creatures:
            return {name: 0.0 for name in TRAIT_LIMITS}

        return {
            name: sum(creature.traits[name] for creature in creatures) / len(creatures)
            for name in TRAIT_LIMITS
        }

    def take_baseline(self):
        return {
            "tick": self.tick,
            "population": len(self.creatures),
            "means": self.mean_traits()
        }

    def record_history(self):
        names = set(self.species)

        for creature in self.creatures:
            names.add(creature.species_name)

        for name in sorted(names):
            members = [creature for creature in self.creatures if creature.species_name == name]
            means = self.mean_traits(members)

            self.history.append({
                "tick": self.tick,
                "species": name,
                "population": len(members),
                "mean_speed": means["speed"],
                "mean_vision": means["vision"],
                "mean_size": means["size"],
                "mean_efficiency": means["efficiency"],
                "food": len(self.food)
            })

            if len(members) > 0:
                self.seen_species.add(name)
            elif name in self.seen_species:
                self.seen_species.discard(name)
                message = f"{name} has gone extinct at tick {self.tick}"
                self.warnings.append(message)
                self.record("extinction", "Population reached zero", message)

    def check_pressure_effects(self):
        for name, baseline in self.pressure_baselines.items():
            if self.tick - baseline["tick"] < EFFECT_INTERVAL:
                continue

            now = self.take_baseline()
            biggest = None

            for trait, (smallest, largest) in TRAIT_LIMITS.items():
                change = now["means"][trait] - baseline["means"][trait]

                if abs(change) >= EFFECT_SHARE * (largest - smallest):
                    if biggest is None or abs(change) > abs(biggest[1]):
                        biggest = (trait, change)

            parts = [f"population {baseline['population']} to {now['population']}"]

            if biggest is not None:
                direction = "rose" if biggest[1] > 0 else "fell"
                parts.append(
                    f"mean {biggest[0]} {direction} from {baseline['means'][biggest[0]]:.2f} "
                    f"to {now['means'][biggest[0]]:.2f}"
                )

            self.record("effect", f"{name.title()} has been on since tick {baseline['tick']}", "; ".join(parts))
            self.pressure_baselines[name] = now

    def step(self):
        self.tick += 1

        for food in self.food:
            food.age += 1

        self.food = [food for food in self.food if food.age <= FOOD_LIFETIME]
        self.spawn_food()
        self.newborns = []
        self.safe_food = self.find_safe_food()

        for creature in self.creatures:
            child = creature.update(self, self.rng)

            if child is not None:
                self.newborns.append(child)

        # dead creatures are removed after the loop so the list is never changed while it is read
        self.creatures = [creature for creature in self.creatures if creature.alive]
        self.creatures.extend(self.newborns)
        self.newborns = []

        self.record_history()
        self.check_pressure_effects()

    def find_safe_food(self):
        safe = []

        for food in self.food:
            danger = False

            for hazard in self.hazards:
                if math.hypot(food.x - hazard.x, food.y - hazard.y) < SAFE_FOOD_GAP:
                    danger = True
                    break

            if not danger:
                safe.append(food)

        return safe

    def run(self, ticks):
        for count in range(ticks):
            self.step()

    def reset(self):
        # the same settings, species and seed give exactly the same run again
        settings = dict(self.initial_settings)
        species = list(self.initial_species)
        self.__init__(settings, self.seed, self.name)

        for name, traits, count in species:
            self.add_species(name, traits, count)

    def to_dict(self):
        return {
            "name": self.name,
            "seed": self.seed,
            "tick": self.tick,
            "settings": self.settings,
            "initial_settings": self.initial_settings,
            "species": [
                {"name": name, "traits": traits, "count": count}
                for name, traits, count in self.initial_species
            ],
            "pressures": self.pressures,
            "history": self.history,
            "events": self.events,
            "setting_changes": self.setting_changes,
            "mutation_log": self.mutation_log
        }
