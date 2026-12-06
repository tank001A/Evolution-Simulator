

# layer 0 is the pioneers (moss, lichen, reeds, plankton) then the plant layers
LAYER_COLOURS = [
    (120, 150, 110),
    (150, 205, 95),
    (120, 165, 60),
    (70, 130, 50),
    (30, 90, 40)
]

LAYER_NAMES = [
    "Pioneers",
    "Herbs",
    "Low shrubs",
    "Shrubs",
    "Trees"
]

COLONISER_COLOURS = {
    "Moss": (90, 140, 70),
    "Lichen": (175, 175, 120),
    "Reeds": (120, 150, 70),
    "Phytoplankton": (60, 170, 130)
}

# name shown on screen, lowest value, highest value
OVERLAY_SETTINGS = {
    "soil": ("Soil depth", 0.0, 100.0),
    "water": ("Water", 0.0, 100.0),
    "light": ("Light at the ground", 0.0, 100.0),
    "ph": ("Soil pH", 3.5, 8.5),
    "diversity": ("Number of species", 0.0, 10.0)
}

OVERLAY_LOW_COLOUR = (30, 40, 110)
OVERLAY_HIGH_COLOUR = (240, 220, 90)

# total biomass on a tile that counts as fully covered
COVER_SCALE = 300.0


def mix_colours(first, second, amount):
    # amount 0 gives the first colour and amount 1 gives the second
    amount = max(0.0, min(1.0, amount))

    red = int(first[0] + (second[0] - first[0]) * amount)
    green = int(first[1] + (second[1] - first[1]) * amount)
    blue = int(first[2] + (second[2] - first[2]) * amount)

    return red, green, blue


def get_overlay_value(tile, overlay):
    if overlay == "soil":
        return tile.soil_depth

    if overlay == "water":
        return tile.water_content

    if overlay == "light":
        return tile.light_level * tile.get_light_fraction(0)

    if overlay == "ph":
        return tile.soil_ph

    if overlay == "diversity":
        return len(tile.species_biomass)

    return 0.0


def get_overlay_colour(tile, overlay):
    name, minimum, maximum = OVERLAY_SETTINGS[overlay]

    value = get_overlay_value(tile, overlay)
    amount = (value - minimum) / (maximum - minimum)

    return mix_colours(OVERLAY_LOW_COLOUR, OVERLAY_HIGH_COLOUR, amount)


def get_dominant_layer_colour(tile, ground_colour):
    totals = tile.get_layer_biomass()
    total = sum(totals)

    if total < 0.01:
        return ground_colour

    best_layer = 0

    for layer in range(5):
        if totals[layer] > totals[best_layer]:
            best_layer = layer

    # the more biomass there is the more of the layer colour shows
    cover = min(1.0, total / COVER_SCALE)

    return mix_colours(
        ground_colour,
        LAYER_COLOURS[best_layer],
        0.3 + 0.7 * cover
    )


def get_plant_shape_count(population):
    ratio = population.density / population.carrying_capacity
    return 1 + int(ratio * 4)


def get_coloniser_dot_count(biomass):
    return 1 + min(9, int(biomass / 100))


def get_tile_signature(tile, zoom, ground_colour):
    # if this does not change then the tile picture does not need redrawing
    parts = [zoom, ground_colour]

    for name in sorted(tile.species_biomass):
        population = tile.populations.get(name)

        if population is None:
            count = get_coloniser_dot_count(tile.species_biomass[name])
        else:
            count = get_plant_shape_count(population)

        parts.append((name, count))

    return tuple(parts)


def get_shape_seed(row, column, name):
    # the same tile and species always give the same number
    # so the shapes do not jump around between frames
    # having a plain "row + column" would not work because the program would not be able to differentiate between tile (2,3) and tile (3,2)  so having a really big number emphasizes that difference.
    # JUSTIFY IN IMPLEMENTATION AND DESIGN?????????????
    return row * 1000003 + column * 1009 + sum(ord(letter) for letter in name)