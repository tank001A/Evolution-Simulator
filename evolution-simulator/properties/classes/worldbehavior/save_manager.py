import json
import os
import random
import time

from plant_data_handling.class_plant_population import PlantPopulation
from plant_data_handling.plant_data import load_species
from properties.classes.worldbehavior.class_world import World
from properties.classes.worldbehavior.other.tiles.rock_tile import RockTile
from properties.classes.worldbehavior.other.tiles.water_tile import WaterTile
from properties.classes.speciesbehavior.organisms.colonisers.rockcolonisers import (
    Moss,
    Lichen
)
from properties.classes.speciesbehavior.organisms.colonisers.watercolonisers import (
    Reeds,
    Phytoplankton
)

# change this number if the save format ever changes
# an old save with a different number is refused instead of loaded wrongly
SAVE_VERSION = 1

COLONISER_CLASSES = {
    "Moss": Moss,
    "Lichen": Lichen,
    "Reeds": Reeds,
    "Phytoplankton": Phytoplankton
}

# the numbers stored for every tile
TILE_FIELDS = [
    "water_content",
    "nutrient_content",
    "organic_matter",
    "weathering_progress",
    "soil_depth",
    "soil_ph",
    "salt_level"
]

# keys that every save file must contain
REQUIRED_KEYS = [
    "version",
    "name",
    "environment_type",
    "grid_height",
    "grid_width",
    "simulation_time",
    "cloud_cover",
    "temperature",
    "tiles",
    "organisms",
    "climax",
    "history",
    "random_state"
]


def make_save_data(world):
    tiles = []

    for row in world.grid:
        for tile in row:
            record = {
                "row": tile.row,
                "column": tile.column,
                "lithology": tile.lithology,
                "species_ids": [str(species.id) for species in world.species_pool],
            }

            for field in TILE_FIELDS:
                record[field] = float(getattr(tile, field))

            tiles.append(record)

    organisms = []

    for organism in world.all_organisms:
        if not organism.alive:
            continue

        row, column = organism.organism_position

        record = {
            "row": row,
            "column": column,
            "density": float(organism.density),
            "health": float(organism.health)
        }

        if hasattr(organism, "species"):
            record["kind"] = "plant"
            record["species_id"] = str(organism.species.id)
            record["suitability"] = float(organism.suitability)
            record["ticks_until_check"] = int(organism.ticks_until_check)
        else:
            record["kind"] = "coloniser"
            record["class_name"] = organism.species_name
            record["carrying_capacity"] = float(organism.carrying_capacity)
            record["growth_rate"] = float(organism.growth_rate)
            record["mortality_rate"] = float(organism.mortality_rate)

        organisms.append(record)

    detector = world.climax_detector

    climax = {
        "previous_totals": detector.previous_totals,
        "last_change": detector.last_change,
        "stable_count": detector.stable_count,
        "climax_year": detector.climax_year
    }

    # this lets the loaded world carry on exactly as the saved one would have
    state = random.getstate()

    return {
        "version": SAVE_VERSION,
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "name": world.name,
        "environment_type": world.environment_type,
        "grid_height": world.grid_height,
        "grid_width": world.grid_width,
        "simulation_time": world.simulation_time,
        "cloud_cover": float(world.cloud_cover),
        "temperature": float(world.temperature),
        "community_stage": world.community_stage,
        "tiles": tiles,
        "organisms": organisms,
        "climax": climax,
        "history": world.history,
        "random_state": [state[0], list(state[1]), state[2]]
    }


def save_world(world, file_path):
    data = make_save_data(world)

    folder = os.path.dirname(file_path)

    if folder != "":
        os.makedirs(folder, exist_ok=True)

    with open(file_path, "w") as file:
        json.dump(data, file)


def check_save_data(data):
    # a save file could have been edited or damaged so it is checked first
    if not isinstance(data, dict):
        raise ValueError("This is not a save file.")

    for key in REQUIRED_KEYS:
        if key not in data:
            raise ValueError(f"The save file is missing '{key}'.")

    if data["version"] != SAVE_VERSION:
        raise ValueError("This save was made by a different version.")

    if data["environment_type"] not in ("rock", "water"):
        raise ValueError("The save has an unknown environment.")

    expected_tiles = data["grid_height"] * data["grid_width"]

    if len(data["tiles"]) != expected_tiles:
        raise ValueError("The number of tiles does not match the grid size.")


def load_world(file_path):
    with open(file_path, "r") as file:
        data = json.load(file)

    check_save_data(data)

    environment_type = data["environment_type"]

    if environment_type == "water":
        tile_class = WaterTile
    else:
        tile_class = RockTile

    world = World(
        data["name"],
        data["grid_height"],
        data["grid_width"],
        data["simulation_time"],
        environment_type,
        tile_class
    )

    # the plant data is not saved, it is loaded from the spreadsheet again
    species_pool = load_species(environment_type)

    species_by_id = {}

    for species in species_pool.values():
        species_by_id[str(species.id)] = species

    # older saves have no list, so they use every species
    if "species_ids" in data:
        chosen_species = {}

        for species_id in data["species_ids"]:
            species = species_by_id.get(species_id)

            if species is None:
                raise ValueError(f"Unknown plant species {species_id}.")

            chosen_species[species.id] = species

        world.set_species_pool(chosen_species)
    else:
        world.set_species_pool(species_pool)

    # weather
    world.cloud_cover = data["cloud_cover"]
    world.temperature = data["temperature"]
    world.calculate_weather_effects()

    for row in world.grid:
        for tile in row:
            tile.update_light(world.cloud_cover)

    # tiles
    for record in data["tiles"]:
        tile = world.get_tile_at(record["row"], record["column"])

        if tile is None:
            raise ValueError("The save has a tile outside the grid.")

        if tile.tile_type == "rock":
            tile.set_lithology(record["lithology"])

        for field in TILE_FIELDS:
            setattr(tile, field, record[field])

    # organisms
    for record in data["organisms"]:
        tile = world.get_tile_at(record["row"], record["column"])

        if tile is None:
            raise ValueError("The save has an organism outside the grid.")

        position = (record["row"], record["column"])

        if record["kind"] == "plant":
            species = species_by_id.get(record["species_id"])

            if species is None:
                raise ValueError(
                    f"Unknown plant species {record['species_id']}."
                )

            organism = PlantPopulation(species, position, record["density"])
            organism.suitability = record["suitability"]
            organism.ticks_until_check = record["ticks_until_check"]

            tile.populations[species.name] = organism

        else:
            coloniser_class = COLONISER_CLASSES.get(record["class_name"])

            if coloniser_class is None:
                raise ValueError(
                    f"Unknown coloniser {record['class_name']}."
                )

            organism = coloniser_class(
                organism_position=position,
                density=record["density"],
                carrying_capacity=record["carrying_capacity"],
                growth_rate=record["growth_rate"],
                mortality_rate=record["mortality_rate"]
            )

        organism.health = record["health"]

        world.add_organism(organism)
        organism.record_biomass(tile)

    # climax detector and chart history
    detector = world.climax_detector
    climax = data["climax"]

    detector.previous_totals = climax["previous_totals"]
    detector.last_change = climax["last_change"]
    detector.stable_count = climax["stable_count"]
    detector.climax_year = climax["climax_year"]

    world.history = data["history"]
    world.update_community_stage()

    # last of all so nothing above changes the random numbers
    state = data["random_state"]
    random.setstate((state[0], tuple(state[1]), state[2]))

    return world