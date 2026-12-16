import math
import random

from properties.classes.speciesbehavior.organisms.creatures.creature import (
    MOVE_PER_SPEED,
    START_ENERGY,
    Creature
)
from properties.classes.speciesbehavior.organisms.creatures.traits import (
    TRAIT_LIMITS,
    check_traits
)

# smallest value, largest value and type of every setting the user can change
SETTING_LIMITS = {
    "starting_population": (1, 150, int),
    "food_availability": (10, 200, int),
    "food_spawn_rate": (0.0, 1.0, float),
    "mutation_rate": (0.0, 1.0, float),
    "energy_consumption": (0.1, 3.0, float),
    "hazard_count": (0, 15, int),
    "simulation_speed": (1, 5, int)
}

DEFAULT_SETTINGS = {
    "starting_population": 30,
    "food_availability": 100,
    "food_spawn_rate": 0.2,
    "mutation_rate": 0.1,
    "energy_consumption": 1.0,
    "hazard_count": 3,
    "simulation_speed": 1
}

# each pressure multiplies one setting while it is switched on
PRESSURES = {
    "famine": ("food_spawn_rate", 0.25),
    "hazard surge": ("hazard_count", 3.0),
    "high energy cost": ("energy_consumption", 1.5)
}

# creatures take one step every few world ticks, with movement and energy scaled to match
STEP_INTERVAL = 4

MAX_CREATURES = 150
MIN_FORAGE = 2.0
BITE_PER_TICK = 0.8
FORAGE_ENERGY = 0.5
HAZARD_DAMAGE = 1.2
PLANT_GRAZE_SHARE = 0.002
DEATH_ORGANIC_MATTER = 1.5

# plant cover of a tile that gives the full food supply, in biomass units
FULL_COVER = 150.0
BASE_PRODUCTIVITY = 0.2

EFFECT_INTERVAL = 200
EFFECT_SHARE = 0.05
MUTATION_LOG_LIMIT = 5000
HISTORY_LIMIT = 60000


class Grazer(Creature):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.previous_x = self.x
        self.previous_y = self.y

    def tile_of(self, layer):
        row = min(layer.height - 1, max(0, int(self.y)))
        column = min(layer.width - 1, max(0, int(self.x)))

        return row, column

    def tile_at(self, layer, x, y):
        return min(layer.height - 1, max(0, int(y))), min(layer.width - 1, max(0, int(x)))

    def choose_direction(self, layer, rng):
        row, column = self.tile_of(layer)

        # a creature standing on a hazard tile heads for the nearest safe tile
        if (row, column) in layer.hazard_tiles:
            exit_tile = None
            exit_gap = 99.0

            for r in range(max(0, row - 1), min(layer.height, row + 2)):
                for c in range(max(0, column - 1), min(layer.width, column + 2)):
                    if (r, c) not in layer.hazard_tiles:
                        gap = math.hypot(c + 0.5 - self.x, r + 0.5 - self.y)

                        if gap < exit_gap:
                            exit_gap = gap
                            exit_tile = (c + 0.5, r + 0.5)

            if exit_tile is not None:
                return math.atan2(exit_tile[1] - self.y, exit_tile[0] - self.x)

        push_x = 0.0
        push_y = 0.0

        # stay and eat if this tile already has plenty of food
        if layer.forage[row][column] >= BITE_PER_TICK * STEP_INTERVAL * 3:
            return None

        # otherwise head for the best food within sight
        reach = int(self.traits["vision"])
        best = None
        best_score = 0.0

        for r in range(max(0, row - reach), min(layer.height, row + reach + 1)):
            for c in range(max(0, column - reach), min(layer.width, column + reach + 1)):
                if (r, c) in layer.hazard_tiles:
                    continue

                amount = layer.forage[r][c]

                if amount < MIN_FORAGE:
                    continue

                gap = math.hypot(c + 0.5 - self.x, r + 0.5 - self.y)

                if gap > self.traits["vision"]:
                    continue

                score = amount / (1.0 + gap)

                if score > best_score:
                    best_score = score
                    best = (c + 0.5, r + 0.5, gap)

        if best is not None and best[2] > 0.05:
            push_x += (best[0] - self.x) / best[2]
            push_y += (best[1] - self.y) / best[2]

        if abs(push_x) > 1e-9 or abs(push_y) > 1e-9:
            return math.atan2(push_y, push_x)

        if rng.random() < 0.15:
            self.heading += rng.uniform(-0.9, 0.9)

        return self.heading

    def step_move(self, layer, rng, dt):
        direction = self.choose_direction(layer, rng)

        if direction is None:
            return

        distance = self.traits["speed"] * MOVE_PER_SPEED * dt
        new_x = self.x + math.cos(direction) * distance
        new_y = self.y + math.sin(direction) * distance

        if new_x < 0 or new_x > layer.width:
            direction = math.pi - direction
            new_x = min(max(new_x, 0.0), layer.width)

        if new_y < 0 or new_y > layer.height:
            direction = -direction
            new_y = min(max(new_y, 0.0), layer.height)

        # a creature does not walk onto a hazard tile on purpose, it slides along the edge instead
        if (self.tile_at(layer, new_x, new_y) in layer.hazard_tiles
                and self.tile_of(layer) not in layer.hazard_tiles):
            if self.tile_at(layer, new_x, self.y) not in layer.hazard_tiles:
                new_y = self.y
            elif self.tile_at(layer, self.x, new_y) not in layer.hazard_tiles:
                new_x = self.x
            else:
                new_x = self.x
                new_y = self.y
                direction += math.pi / 2

        self.heading = direction
        self.x = new_x
        self.y = new_y

    def graze(self, layer, dt):
        row, column = self.tile_of(layer)
        bite = min(layer.forage[row][column], BITE_PER_TICK * self.traits["size"] * dt)

        if bite <= 0:
            return

        layer.forage[row][column] -= bite
        self.energy += bite * FORAGE_ENERGY
        layer.graze_plants(row, column, bite)

    def update(self, layer, rng, dt):
        self.previous_x = self.x
        self.previous_y = self.y

        self.step_move(layer, rng, dt)
        self.graze(layer, dt)

        row, column = self.tile_of(layer)

        if (row, column) in layer.hazard_tiles:
            self.energy -= HAZARD_DAMAGE * dt

        self.energy -= self.energy_cost(layer.effective("energy_consumption")) * dt

        if self.energy <= 0:
            self.alive = False
            layer.deposit(row, column)

            return None

        return self.reproduce(layer, rng)


class CreatureLayer:
    # creatures that live on the same tile world where succession happens
    def __init__(self, world, settings=None, seed=None, name="Creature run"):
        self.world = world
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
        self.ticks_since_step = 0
        self.creatures = []
        self.newborns = []
        self.species = {}
        self.pressures = {}
        self.pressure_baselines = {}
        self.hazard_tiles = set()
        self.forage = [[0.0] * self.width for row in range(self.height)]

        self.history = []
        self.events = []
        self.setting_changes = []
        self.mutation_log = []
        self.warnings = []
        self.seen_species = set()
        self.last_id = 0

        self.sync_hazards()
        self.fill_forage(0.5)

    @property
    def width(self):
        return self.world.grid_width

    @property
    def height(self):
        return self.world.grid_height

    @property
    def alpha(self):
        # how far through the current step the display is, used to draw smooth movement
        return min(1.0, self.ticks_since_step / STEP_INTERVAL)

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
        self.events.append({"tick": self.tick, "category": category, "cause": cause, "effect": effect})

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

        if SETTING_LIMITS[name][2] is int:
            return int(round(value))

        return value

    def tile_cover(self, row, column):
        tile = self.world.get_tile_at(row, column)
        biomass = getattr(tile, "species_biomass", None)

        if not biomass:
            return 0.0

        return min(1.0, sum(biomass.values()) / FULL_COVER)

    def productivity(self, row, column):
        return BASE_PRODUCTIVITY + (1.0 - BASE_PRODUCTIVITY) * self.tile_cover(row, column)

    def fill_forage(self, share):
        cap = self.settings["food_availability"]

        for row in range(self.height):
            for column in range(self.width):
                self.forage[row][column] = cap * share * self.productivity(row, column)

    def update_forage(self, dt):
        cap = self.settings["food_availability"]
        rate = self.effective("food_spawn_rate") * dt

        for row in range(self.height):
            line = self.forage[row]

            for column in range(self.width):
                line[column] = min(cap, line[column] + rate * self.productivity(row, column))

    def graze_plants(self, row, column, bite):
        tile = self.world.get_tile_at(row, column)
        populations = getattr(tile, "populations", None)

        if not populations:
            return

        for population in populations.values():
            density = getattr(population, "density", None)

            if density:
                population.density = max(0.0, density * (1.0 - PLANT_GRAZE_SHARE * bite))

    def deposit(self, row, column):
        tile = self.world.get_tile_at(row, column)
        tile.organic_matter = min(100.0, tile.organic_matter + DEATH_ORGANIC_MATTER)

    def random_position(self):
        return self.rng.uniform(0, self.width), self.rng.uniform(0, self.height)

    def add_species(self, name, traits, count, near=None):
        traits = check_traits(traits)

        if name.strip() == "":
            raise ValueError("A species needs a name.")

        if name in self.species:
            raise ValueError("That species is already in this world.")

        if count < 1:
            raise ValueError("The starting population must be at least 1.")

        if len(self.creatures) + count > self.max_creatures:
            raise ValueError(f"There is room for {self.max_creatures - len(self.creatures)} more creatures.")

        self.species[name] = traits
        self.initial_species.append((name, dict(traits), count))

        for number in range(count):
            self.spawn_creature(name, traits, near)

        self.record("species", f"Species {name} released", f"{count} creatures start with the chosen traits")

    def spawn_creature(self, name, traits, near=None):
        if near is None:
            x, y = self.random_position()
        else:
            x = min(max(near[0] + self.rng.uniform(-1.0, 1.0), 0.0), self.width)
            y = min(max(near[1] + self.rng.uniform(-1.0, 1.0), 0.0), self.height)

        creature = Grazer(self.next_id(), name, x, y, traits)
        self.creatures.append(creature)

        return creature

    def set_setting(self, name, value):
        value = self.check_setting(name, value)
        old = self.settings[name]

        if value == old:
            return

        self.settings[name] = value
        self.apply_setting(name)
        self.setting_changes.append({"tick": self.tick, "parameter": name, "old": old, "new": value})
        self.record("user change", f"{name} changed from {old} to {value}", self.describe_change(name))

    def describe_change(self, name):
        return {
            "starting_population": "The number of creatures was adjusted straight away",
            "food_availability": "The most food a tile can hold changed",
            "food_spawn_rate": "Food now regrows at the new rate",
            "mutation_rate": "Offspring now mutate at the new rate",
            "energy_consumption": "Every creature now uses energy at the new rate",
            "hazard_count": "Hazard tiles were added or removed straight away",
            "simulation_speed": "The whole simulation now runs at the new speed"
        }[name]

    def apply_setting(self, name):
        if name == "food_availability":
            cap = self.settings[name]

            for line in self.forage:
                for column in range(len(line)):
                    line[column] = min(line[column], cap)

        elif name == "hazard_count":
            self.sync_hazards()

        elif name == "starting_population":
            self.match_population(self.settings[name])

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
        target = min(self.effective("hazard_count"), self.width * self.height - 1)

        while len(self.hazard_tiles) < target:
            self.hazard_tiles.add((self.rng.randrange(self.height), self.rng.randrange(self.width)))

        while len(self.hazard_tiles) > target:
            self.hazard_tiles.discard(sorted(self.hazard_tiles)[self.rng.randrange(len(self.hazard_tiles))])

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

    def mean_traits(self, creatures=None):
        if creatures is None:
            creatures = self.creatures

        if not creatures:
            return {name: 0.0 for name in TRAIT_LIMITS}

        return {name: sum(creature.traits[name] for creature in creatures) / len(creatures) for name in TRAIT_LIMITS}

    def take_baseline(self):
        return {"tick": self.tick, "population": len(self.creatures), "means": self.mean_traits()}

    def record_history(self):
        names = set(self.species)
        total_food = sum(sum(line) for line in self.forage)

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
                "food": round(total_food, 1)
            })

            if len(members) > 0:
                self.seen_species.add(name)
            elif name in self.seen_species:
                self.seen_species.discard(name)
                message = f"{name} has gone extinct at tick {self.tick}"
                self.warnings.append(message)
                self.record("extinction", "Population reached zero", message)

        if len(self.history) > HISTORY_LIMIT:
            del self.history[:len(self.history) - HISTORY_LIMIT]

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
                parts.append(f"mean {biggest[0]} {direction} from {baseline['means'][biggest[0]]:.2f} to {now['means'][biggest[0]]:.2f}")

            self.record("effect", f"{name.title()} has been on since tick {baseline['tick']}", "; ".join(parts))
            self.pressure_baselines[name] = now

    def advance(self):
        # called once for every tick of the world, most calls only count
        self.tick += 1
        self.ticks_since_step += 1

        if self.ticks_since_step >= STEP_INTERVAL:
            self.step(STEP_INTERVAL)
            self.ticks_since_step = 0

    def step(self, dt=STEP_INTERVAL):
        self.update_forage(dt)
        self.newborns = []

        for creature in self.creatures:
            child = creature.update(self, self.rng, dt)

            if child is not None:
                self.newborns.append(child)

        # dead creatures are removed after the loop so the list is never changed while it is read
        self.creatures = [creature for creature in self.creatures if creature.alive]
        self.creatures.extend(self.newborns)
        self.newborns = []

        self.record_history()
        self.check_pressure_effects()

    def reset(self):
        # the same settings, species and seed start the creatures again, the plants are not touched
        settings = dict(self.initial_settings)
        species = list(self.initial_species)
        self.__init__(self.world, settings, self.seed, self.name)

        for name, traits, count in species:
            self.add_species(name, traits, count)

    def run(self, world_ticks):
        for count in range(world_ticks):
            self.advance()

    def to_dict(self):
        return {
            "name": self.name,
            "seed": self.seed,
            "tick": self.tick,
            "settings": self.settings,
            "initial_settings": self.initial_settings,
            "species": [{"name": name, "traits": traits, "count": count} for name, traits, count in self.initial_species],
            "pressures": self.pressures,
            "history": self.history,
            "events": self.events,
            "setting_changes": self.setting_changes,
            "mutation_log": self.mutation_log
        }

    def to_save(self):
        data = self.to_dict()
        data["species_traits"] = self.species
        data["creatures"] = [
            {
                "id": creature.creature_id, "species": creature.species_name, "x": creature.x, "y": creature.y,
                "traits": creature.traits, "energy": creature.energy, "generation": creature.generation,
                "heading": creature.heading
            }
            for creature in self.creatures
        ]
        data["forage"] = self.forage
        data["hazard_tiles"] = sorted(self.hazard_tiles)
        data["last_id"] = self.last_id
        data["seen_species"] = sorted(self.seen_species)
        data["ticks_since_step"] = self.ticks_since_step
        state = self.rng.getstate()
        data["rng_state"] = [state[0], list(state[1]), state[2]]

        return data

    @classmethod
    def from_save(cls, world, data):
        layer = cls(world, data["settings"], data.get("seed"), data["name"])

        if len(data["forage"]) != layer.height or len(data["forage"][0]) != layer.width:
            raise ValueError("The saved creatures belong to a world of a different size.")

        layer.initial_settings = data.get("initial_settings", layer.settings)
        layer.initial_species = [(s["name"], s["traits"], s["count"]) for s in data["species"]]
        layer.species = data["species_traits"]
        layer.tick = data["tick"]
        layer.ticks_since_step = data.get("ticks_since_step", 0)
        layer.pressures = data.get("pressures", {})
        layer.history = data["history"]
        layer.events = data["events"]
        layer.setting_changes = data["setting_changes"]
        layer.mutation_log = data.get("mutation_log", [])
        layer.forage = data["forage"]
        layer.hazard_tiles = {tuple(tile) for tile in data["hazard_tiles"]}
        layer.last_id = data["last_id"]
        layer.seen_species = set(data.get("seen_species", []))
        layer.creatures = []

        for item in data["creatures"]:
            creature = Grazer(item["id"], item["species"], item["x"], item["y"], item["traits"], item["energy"], item["generation"])
            creature.heading = item["heading"]
            layer.creatures.append(creature)

        for name, active in layer.pressures.items():
            if active:
                layer.pressure_baselines[name] = layer.take_baseline()

        state = data["rng_state"]
        layer.rng.setstate((state[0], tuple(state[1]), state[2]))

        return layer
