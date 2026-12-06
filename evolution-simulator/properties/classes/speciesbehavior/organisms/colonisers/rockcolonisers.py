from properties.classes.Organisms import Coloniser
from properties.utility_functions import clamp


class RockColoniser(Coloniser):
    water_use_rate = 0.0002
    nutrient_use_rate = 0.00001

    # share of full light needed, shade from taller plants can push them out
    minimum_light_fraction = 0.4

    def can_survive_on(self, tile):
        return (
            super().can_survive_on(tile)
            and tile.get_light_fraction(0) >= self.minimum_light_fraction
        )

    def get_suitability(self, tile):
        water = clamp(tile.water_content / 100.0, 0.0, 1.0)
        nutrients = clamp(tile.nutrient_content / 100.0, 0.0, 1.0)
        weathering = clamp(tile.weathering_progress / 10.0, 0.0, 1.0)

        return water * nutrients * weathering

    def consume_resources(self, tile):
        tile.remove_water(self.density * self.water_use_rate)
        tile.remove_nutrients(self.density * self.nutrient_use_rate)


class Moss(RockColoniser):
    species_name = "Moss"
    tile_requirements = {
        "minimum_water": 10.0,
        "minimum_nutrients": 5.0,
        "minimum_weathering": 0.1,
    }


class Lichen(RockColoniser):
    species_name = "Lichen"
    tile_requirements = {
        "minimum_water": 5.0,
        "minimum_nutrients": 3.0,
        "minimum_weathering": 0.1,
    }
    nutrient_use_rate = 0.00002
    minimum_light_fraction = 0.6