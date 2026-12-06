import random

from properties.utility_functions import clamp


class Organism:

    def __init__(self, organism_position, tile_requirements=None):
        self.organism_position = organism_position
        self.alive = True

        self.tile_requirements = (
            dict(tile_requirements) if tile_requirements is not None else {}
        )

    def die(self):
        self.alive = False

    def can_survive_on(self, tile):
        requirements = self.tile_requirements

        return (
            tile.water_content >= requirements.get("minimum_water", 0.0)
            and tile.nutrient_content >= requirements.get("minimum_nutrients", 0.0)
            and tile.weathering_progress >= requirements.get("minimum_weathering", 0.0)
        )


class Coloniser(Organism):
    species_name = None
    tile_requirements = {}

    # these are assumed simulation values, not measured species data
    water_use_rate = 0.0
    nutrient_use_rate = 0.0
    spread_threshold = 100.0
    spread_amount = 10.0

    # fraction of the population that dies each tick on a suitable tile
    natural_death_rate = 0.0005

    def __init__(
        self,
        organism_position,
        density=100.0,
        carrying_capacity=1000.0,
        growth_rate=0.02,
        mortality_rate=0.05
    ):
        if self.species_name is None:
            raise TypeError("create a specific species such as Moss or Reeds")

        if density < 0:
            raise ValueError("Density cannot be negative.")

        if carrying_capacity <= 0:
            raise ValueError("Carrying capacity must be positive.")

        if density > carrying_capacity:
            raise ValueError("Density cannot exceed carrying capacity.")

        if not 0 <= growth_rate <= 1:
            raise ValueError("Growth rate must be between 0 and 1.")

        if not 0 <= mortality_rate <= 1:
            raise ValueError("Mortality rate must be between 0 and 1.")

        super().__init__(
            organism_position,
            tile_requirements=self.tile_requirements
        )

        self.density = float(density)
        self.carrying_capacity = float(carrying_capacity)
        self.growth_rate = growth_rate
        self.mortality_rate = mortality_rate
        self.health = 1.0

    # subclasses override these three
    def get_suitability(self, tile):
        return 1.0

    def consume_resources(self, tile):
        pass

    def can_survive_on(self, tile):
        return super().can_survive_on(tile)

    def record_biomass(self, tile):
        if self.alive and self.density > 0:
            tile.species_biomass[self.species_name] = self.density
        else:
            tile.species_biomass.pop(self.species_name, None)

    def reproduce(self, tile):
        density_ratio = self.density / self.carrying_capacity

        growth = (
            self.growth_rate
            * self.density
            * (1.0 - density_ratio)
            * self.get_suitability(tile)
        )

        self.density = min(self.carrying_capacity, self.density + growth)
        self.record_biomass(tile)

        return growth

    def lose_biomass(self, tile, death_rate):
        # dead biomass goes back into the tile as organic matter and nutrients
        amount_dead = min(
            self.density,
            self.density * death_rate * random.uniform(0.8, 1.2)
        )

        self.density -= amount_dead

        organic_mass = amount_dead * 0.01
        tile.add_organic_matter(organic_mass)
        tile.add_nutrients(organic_mass)

        if self.density <= 0:
            self.density = 0.0
            self.die()

        self.record_biomass(tile)

        return organic_mass

    def receive(self, amount):
        available_capacity = max(0.0, self.carrying_capacity - self.density)
        accepted = clamp(amount, 0.0, available_capacity)
        self.density += accepted

        return accepted

    def spawn_offspring(self, position, density):
        return type(self)(
            organism_position=position,
            density=density,
            carrying_capacity=self.carrying_capacity,
            growth_rate=self.growth_rate,
            mortality_rate=self.mortality_rate
        )

    def find_same_species_at(self, world, position):
        for organism in world.all_organisms:
            if (
                type(organism) is type(self)
                and organism.alive
                and organism.organism_position == position
            ):
                return organism

        return None

    def try_spread(self, world):
        if self.density < self.spread_threshold:
            return False

        row, column = self.organism_position

        suitable_tiles = [
            tile
            for tile in world.get_neighbouring_tiles(row, column)
            if self.can_survive_on(tile)
        ]

        if not suitable_tiles:
            return False

        target_tile = random.choice(suitable_tiles)
        target_position = (target_tile.row, target_tile.column)

        amount = min(self.spread_amount, self.density)

        neighbour = self.find_same_species_at(world, target_position)

        if neighbour is not None:
            transferred = neighbour.receive(amount)
            neighbour.record_biomass(target_tile)
        else:
            offspring = self.spawn_offspring(target_position, amount)
            world.add_organism(offspring)
            offspring.record_biomass(target_tile)
            transferred = offspring.density

        self.density -= transferred

        source_tile = world.get_tile_at(row, column)

        if source_tile is not None:
            self.record_biomass(source_tile)

        return transferred > 0

    def update(self, tile, world):
        if self.density <= 0:
            self.density = 0.0
            self.die()
            self.record_biomass(tile)
            return

        if self.can_survive_on(tile):
            self.health = min(1.0, self.health + 0.01)

            self.consume_resources(tile)
            self.reproduce(tile)
            self.lose_biomass(tile, self.natural_death_rate)

            if self.alive and random.random() < 0.05:
                self.try_spread(world)
        else:
            self.health = max(0.0, self.health - 0.05)

            if self.health <= 0:
                self.lose_biomass(tile, self.mortality_rate)