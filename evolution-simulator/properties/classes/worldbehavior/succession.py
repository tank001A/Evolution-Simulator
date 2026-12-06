# measuring the whole community, naming its stage and finding the climax
# nothing in this file needs pygame so it is easy to test

# a snapshot of the community is taken this many years apart
SNAPSHOT_YEARS = 5

# two snapshots count as the same if they differ by less than this (0 to 1)
STABLE_DISSIMILARITY = 0.05

# how many stable comparisons in a row are needed to call it a climax
SNAPSHOTS_NEEDED = 6

# a community with less biomass than this is too small to judge
MIN_TOTAL_BIOMASS = 100.0

# a group has to make up this share of the cover to name the stage after it
GROUP_SHARE_NEEDED = 0.10

# coloniser populations have no species data so they share one capacity
PIONEER_CAPACITY = 1000.0

# plant groups from the tallest to the shortest
GROUP_ORDER = [
    "tree",
    "shrub",
    "dwarf_shrub",
    "marsh",
    "perennial_herb",
    "annual",
    "aquatic",
    "pioneer"
]

ROCK_STAGES = {
    "tree": "Woodland",
    "shrub": "Scrub",
    "dwarf_shrub": "Heath",
    "marsh": "Wet grassland",
    "perennial_herb": "Grassland",
    "annual": "Grassland",
    "aquatic": "Grassland",
    "pioneer": "Pioneer community"
}

WATER_STAGES = {
    "tree": "Woodland",
    "shrub": "Wet woodland (carr)",
    "dwarf_shrub": "Fen",
    "marsh": "Reed swamp",
    "perennial_herb": "Fen",
    "annual": "Fen",
    "aquatic": "Water plants",
    "pioneer": "Open water"
}


def get_species_totals(world):
    # total biomass of each species across the whole world
    totals = {}

    for row in world.grid:
        for tile in row:
            for name, biomass in tile.species_biomass.items():
                totals[name] = totals.get(name, 0.0) + biomass

    return totals


def get_dissimilarity(first, second):
    # bray-curtis dissimilarity
    # 0 means the two communities are identical and 1 means they share nothing
    names = set(first) | set(second)

    difference = 0.0
    total = 0.0

    for name in names:
        amount_first = first.get(name, 0.0)
        amount_second = second.get(name, 0.0)

        difference += abs(amount_first - amount_second)
        total += amount_first + amount_second

    if total == 0:
        return 1.0

    return difference / total


def get_group_shares(world):
    # share of the total cover held by each plant group
    # cover is density divided by capacity so big trees do not win automatically
    cover = {}

    for row in world.grid:
        for tile in row:
            for name, biomass in tile.species_biomass.items():
                population = tile.populations.get(name)

                if population is None:
                    group = "pioneer"
                    amount = biomass / PIONEER_CAPACITY
                else:
                    group = population.species.category
                    amount = population.density / population.carrying_capacity

                cover[group] = cover.get(group, 0.0) + amount

    total = sum(cover.values())

    if total == 0:
        return {}

    shares = {}

    for group in cover:
        shares[group] = cover[group] / total

    return shares


def get_stage_name(world):
    shares = get_group_shares(world)

    if world.environment_type == "water":
        names = WATER_STAGES
        empty_name = "Open water"
    else:
        names = ROCK_STAGES
        empty_name = "Bare rock"

    # the stage is named after the tallest group with enough cover
    for group in GROUP_ORDER:
        if shares.get(group, 0.0) >= GROUP_SHARE_NEEDED:
            return names[group]

    return empty_name


class ClimaxDetector:
    def __init__(self):
        self.previous_totals = None
        self.last_change = None
        self.stable_count = 0
        self.climax_year = None

    def take_snapshot(self, world):
        totals = get_species_totals(world)
        big_enough = sum(totals.values()) >= MIN_TOTAL_BIOMASS

        if self.previous_totals is not None and big_enough:
            self.last_change = get_dissimilarity(self.previous_totals, totals)

            if self.last_change < STABLE_DISSIMILARITY:
                self.stable_count += 1
            else:
                self.stable_count = 0
        else:
            self.last_change = None
            self.stable_count = 0

        self.previous_totals = totals

        if self.climax_year is None and self.stable_count >= SNAPSHOTS_NEEDED:
            self.climax_year = world.get_years_elapsed()

    def get_summary(self):
        if self.climax_year is not None:
            return f"Climax confirmed in year {self.climax_year:.0f}"

        return f"No climax yet (stable {self.stable_count}/{SNAPSHOTS_NEEDED})"