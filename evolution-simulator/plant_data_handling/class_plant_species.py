import math

from plant_data_handling.plant_categories import (
    PLANT_CATEGORIES,
    get_category,
    get_csr_fractions,
    get_species_parameters
)


class PlantSpecies:
    def __init__(self, row):
        self.id = row["id"]
        self.name = row["name"]

        # plantatt environmental preferences
        self.light = row["light"]
        self.moisture = row["moisture"]
        self.soil_acidity = row["soil_acidity"]
        self.soil_fertility = row["soil_fertility"]
        self.salt = row["salt"]

        # additional characteristics
        self.leaf_thinness = row.get("leaf_thinness")
        self.leaf_area = row.get("leaf_area")
        self.growth_form = row.get("growth_form")
        self.life_form = row.get("life_form")

        self.category = get_category(self.life_form)

        if self.category not in PLANT_CATEGORIES:
            raise ValueError(
                f"{self.name} does not fit a plant category."
            )

        # use the measured csr code first then the predicted one
        code = row.get("survival_strategy")

        if not isinstance(code, str):
            code = row.get("predicted_survival_strategy")

        if not isinstance(code, str):
            code = "unknown"

        self.csr_code = code
        self.c, self.s, self.r = get_csr_fractions(code)

        # numbers that depend on the category
        category_info = PLANT_CATEGORIES[self.category]

        self.min_soil_depth = category_info["min_soil_depth"]
        self.min_water = category_info["min_water"]
        self.height_layer = category_info["height_layer"]

        # numbers that depend on the category and the csr code
        parameters = get_species_parameters(
            self.category,
            self.c,
            self.s,
            self.r
        )

        self.growth_rate = parameters["growth_rate"]
        self.carrying_capacity = parameters["carrying_capacity"]
        self.mortality_rate = parameters["mortality_rate"]
        self.spread_distance = parameters["spread_distance"]
        self.tolerance_width = parameters["tolerance_width"]

    def can_establish_on(self, tile):
        # hard limits, a tree cannot grow on a thin crust of soil
        return (
            tile.soil_depth >= self.min_soil_depth
            and tile.water_content >= self.min_water
        )

    def get_factor_score(self, tile_value, preference):
        # 1.0 when the tile matches the preference, falling smoothly as it differs
        difference = tile_value - preference
        return math.exp(-0.5 * (difference / self.tolerance_width) ** 2)

    def get_suitability(self, tile):
        indicators = tile.get_plant_indicators(self.height_layer)

        light_score = self.get_factor_score(indicators["light"], self.light)
        moisture_score = self.get_factor_score(indicators["moisture"], self.moisture)
        acidity_score = self.get_factor_score(indicators["soil_acidity"], self.soil_acidity)
        fertility_score = self.get_factor_score(indicators["soil_fertility"], self.soil_fertility)

        # salt only hurts when the tile is saltier than the plant can take
        if indicators["salt"] <= self.salt:
            salt_score = 1.0
        else:
            salt_score = self.get_factor_score(indicators["salt"], self.salt)

        return (
            light_score
            * moisture_score
            * acidity_score
            * fertility_score
            * salt_score
        )