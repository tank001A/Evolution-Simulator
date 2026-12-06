import random

from properties.classes.Organisms import Organism

# these are assumed simulation values, not measured data
MIN_SUITABILITY = 0.05
MIN_DENSITY = 0.05
CHECK_INTERVAL = 10
BACKGROUND_DEATH_FRACTION = 0.05
SPREAD_CHANCE = 0.02
WATER_USE_RATE = 0.00005
NUTRIENT_USE_RATE = 0.00001


class PlantPopulation(Organism):

    def __init__(self, species, organism_position, density=1.0):
        super().__init__(organism_position)

        if density < 0:
            raise ValueError("Population density cannot be negative.")

        self.species = species
        self.species_name = species.name

        self.density = float(density)

        # these come from the species so each one behaves differently
        self.carrying_capacity = species.carrying_capacity
        self.growth_rate = species.growth_rate
        self.mortality_rate = species.mortality_rate

        self.health = 1.0

        # suitability is only recalculated every few ticks to save time
        self.suitability = 0.0
        self.ticks_until_check = 0

    def record_biomass(self, tile):
        if self.alive and self.density > 0:
            tile.species_biomass[self.species_name] = self.density
        else:
            tile.species_biomass.pop(self.species_name, None)
            tile.populations.pop(self.species_name, None)

    def grow(self, tile):
        density_ratio = self.density / self.carrying_capacity

        growth = (
            self.growth_rate
            * self.density
            * (1.0 - density_ratio)
            * self.suitability
        )

        self.density = min(self.carrying_capacity, self.density + growth)

    def lose_biomass(self, tile, death_rate):
        # dead plants go back into the tile as organic matter and nutrients
        amount_dead = min(
            self.density,
            self.density * death_rate * random.uniform(0.8, 1.2)
        )

        self.density -= amount_dead

        organic_mass = amount_dead * 0.01
        tile.add_organic_matter(organic_mass)
        tile.add_nutrients(organic_mass)

    def try_spread(self, world):
        if self.density < 0.5 * self.carrying_capacity:
            return

        distance = self.species.spread_distance
        row, column = self.organism_position

        target_row = row + random.randint(-distance, distance)
        target_column = column + random.randint(-distance, distance)

        target_tile = world.get_tile_at(target_row, target_column)

        if target_tile is None:
            return

        if world.try_seed(self.species, target_tile, 1.0):
            self.density -= 1.0

    def update(self, tile, world):
        if self.density < MIN_DENSITY:
            self.density = 0.0
            self.die()
            self.record_biomass(tile)
            return

        self.ticks_until_check -= 1

        if self.ticks_until_check <= 0:
            self.suitability = self.species.get_suitability(tile)
            self.ticks_until_check = CHECK_INTERVAL

        can_live = (
            self.suitability >= MIN_SUITABILITY
            and self.species.can_establish_on(tile)
        )

        if can_live:
            self.health = min(1.0, self.health + 0.01)

            tile.remove_water(self.density * WATER_USE_RATE)
            tile.remove_nutrients(self.density * NUTRIENT_USE_RATE)

            self.grow(tile)
            self.lose_biomass(
                tile,
                self.mortality_rate * BACKGROUND_DEATH_FRACTION
            )

            if random.random() < SPREAD_CHANCE:
                self.try_spread(world)
        else:
            self.health = max(0.0, self.health - 0.05)

            if self.health <= 0:
                self.lose_biomass(tile, self.mortality_rate)

        self.record_biomass(tile)