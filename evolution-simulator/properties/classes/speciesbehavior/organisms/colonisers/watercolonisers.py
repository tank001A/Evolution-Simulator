from properties.classes.Organisms import Coloniser
from properties.utility_functions import clamp


class WaterColoniser(Coloniser):
    nutrient_use_rate = 0.00001

    def can_survive_on(self, tile):
        return tile.tile_type == "water" and super().can_survive_on(tile)

    def get_suitability(self, tile):
        water = clamp(tile.water_content / 100.0, 0.0, 1.0)
        nutrients = clamp(tile.nutrient_content / 100.0, 0.0, 1.0)

        return water * nutrients

    def consume_resources(self, tile):
        tile.remove_nutrients(self.density * self.nutrient_use_rate)


class Reeds(WaterColoniser):
    species_name = "Reeds"
    tile_requirements = {"minimum_water": 70.0, "minimum_nutrients": 5.0}


class Phytoplankton(WaterColoniser):
    species_name = "Phytoplankton"
    tile_requirements = {"minimum_water": 80.0, "minimum_nutrients": 5.0}