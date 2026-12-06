import random

import pygame

from properties.classes.worldbehavior.display_colours import (
    LAYER_COLOURS,
    LAYER_NAMES,
    COLONISER_COLOURS,
    get_overlay_colour,
    get_dominant_layer_colour,
    get_plant_shape_count,
    get_coloniser_dot_count,
    get_tile_signature,
    get_shape_seed
)
from properties.utility_functions import clamp

# zoom levels at or above this draw the individual plants
SHAPE_ZOOM = 16

CATEGORY_COLOURS = {
    "annual": (170, 215, 90),
    "perennial_herb": (120, 190, 80),
    "dwarf_shrub": (140, 150, 60),
    "marsh": (110, 160, 90),
    "shrub": (70, 130, 55),
    "tree": (35, 95, 45),
    "aquatic": (90, 190, 150)
}

# circle size as a share of the tile size
CATEGORY_RADIUS = {
    "perennial_herb": 0.07,
    "dwarf_shrub": 0.10,
    "shrub": 0.14,
    "aquatic": 0.06
}

# finished tile pictures, stored by (row, column)
tile_pictures = {}


def vary_colour(colour, rng):
    # a small change so different species look slightly different
    change = rng.randint(-15, 15)

    red = int(clamp(colour[0] + change, 0, 255))
    green = int(clamp(colour[1] + change, 0, 255))
    blue = int(clamp(colour[2] + change, 0, 255))

    return red, green, blue


def draw_plant_shape(picture, category, colour, x, y, zoom):
    if category == "annual":
        height = max(2, int(zoom * 0.15))
        pygame.draw.line(picture, colour, (x, y), (x, y - height), 1)

    elif category == "marsh":
        height = max(3, int(zoom * 0.3))
        width = max(1, zoom // 24)
        pygame.draw.line(picture, colour, (x, y), (x, y - height), width)

    elif category == "tree":
        trunk_width = max(1, int(zoom * 0.05))
        trunk_height = max(2, int(zoom * 0.12))
        radius = max(2, int(zoom * 0.2))

        trunk = (x - trunk_width // 2, y, trunk_width, trunk_height)
        pygame.draw.rect(picture, (90, 65, 40), trunk)
        pygame.draw.circle(picture, colour, (x, y), radius)

    else:
        share = CATEGORY_RADIUS.get(category, 0.07)
        radius = max(1, int(zoom * share))
        pygame.draw.circle(picture, colour, (x, y), radius)


def make_tile_picture(tile, zoom, ground_colour):
    picture = pygame.Surface((zoom + 1, zoom + 1))
    picture.fill(ground_colour)

    # pioneers are drawn first as small dots
    for name, biomass in tile.species_biomass.items():
        if name in tile.populations:
            continue

        colour = COLONISER_COLOURS.get(name, (110, 140, 100))
        rng = random.Random(get_shape_seed(tile.row, tile.column, name))

        for dot in range(get_coloniser_dot_count(biomass)):
            x = int(rng.random() * zoom)
            y = int(rng.random() * zoom)
            pygame.draw.circle(picture, colour, (x, y), max(1, int(zoom * 0.04)))

    # then the plants from the lowest layer to the tallest
    for layer in range(1, 5):
        for population in tile.populations.values():
            if population.species.height_layer != layer:
                continue

            category = population.species.category
            rng = random.Random(
                get_shape_seed(tile.row, tile.column, population.species_name)
            )
            colour = vary_colour(CATEGORY_COLOURS[category], rng)

            for shape in range(get_plant_shape_count(population)):
                x = int(rng.random() * zoom)
                y = int(rng.random() * zoom)
                draw_plant_shape(picture, category, colour, x, y, zoom)

    return picture


def draw_tile(surface, tile, tile_rect, zoom, overlay=None, refresh_stamp=0):
    if overlay is not None:
        pygame.draw.rect(surface, get_overlay_colour(tile, overlay), tile_rect)
        return

    ground_colour = tile.get_colour()

    # zoomed out the whole tile is one colour based on the dominant layer
    if zoom < SHAPE_ZOOM:
        colour = get_dominant_layer_colour(tile, ground_colour)
        pygame.draw.rect(surface, colour, tile_rect)
        return

    # zoomed in each tile has a saved picture
    # it is only checked again when the refresh stamp or the zoom changes
    key = (tile.row, tile.column)
    saved = tile_pictures.get(key)

    if saved is not None and saved[2] == refresh_stamp and saved[3] == zoom:
        picture = saved[1]
    else:
        signature = get_tile_signature(tile, zoom, ground_colour)

        if saved is not None and saved[0] == signature:
            picture = saved[1]
        else:
            picture = make_tile_picture(tile, zoom, ground_colour)

        tile_pictures[key] = (signature, picture, refresh_stamp, zoom)

    surface.blit(picture, tile_rect.topleft)


def draw_chart(surface, chart_rect, history, font):
    pygame.draw.rect(surface, (20, 20, 20), chart_rect)
    pygame.draw.rect(surface, (90, 90, 90), chart_rect, 1)

    title = font.render("Biomass by layer", True, (220, 220, 220))
    surface.blit(title, (chart_rect.x + 6, chart_rect.y + 4))

    # a letter for each layer: P H L S T
    legend_x = chart_rect.x + 130

    for layer in range(5):
        square = (legend_x, chart_rect.y + 7, 8, 8)
        pygame.draw.rect(surface, LAYER_COLOURS[layer], square)

        letter = font.render(LAYER_NAMES[layer][0], True, (220, 220, 220))
        surface.blit(letter, (legend_x + 11, chart_rect.y + 4))

        legend_x += 32

    if len(history) < 2:
        return

    # the bottom 16 pixels are kept for the labels under the chart
    plot = pygame.Rect(
        chart_rect.x + 6,
        chart_rect.y + 22,
        chart_rect.width - 12,
        chart_rect.height - 44
    )

    biggest = 0.0

    for years, totals in history:
        biggest = max(biggest, sum(totals))

    if biggest <= 0:
        return

    count = len(history)
    lower_edge = [plot.bottom] * count

    # each layer is a band between the previous layers and itself
    for layer in range(5):
        upper_points = []

        for index in range(count):
            years, totals = history[index]
            stacked = sum(totals[:layer + 1])

            x = plot.x + plot.width * index / (count - 1)
            y = plot.bottom - plot.height * stacked / biggest
            upper_points.append((x, y))

        lower_points = []

        for index in range(count - 1, -1, -1):
            x = plot.x + plot.width * index / (count - 1)
            lower_points.append((x, lower_edge[index]))

        pygame.draw.polygon(surface, LAYER_COLOURS[layer], upper_points + lower_points)

        lower_edge = [point[1] for point in upper_points]

    # labels: year at the left end, the biggest total, year now at the right end
    label_y = plot.bottom + 3

    first_year = history[0][0]
    last_year = history[-1][0]

    left_label = font.render(f"Year {first_year:.0f}", True, (200, 200, 200))
    middle_label = font.render(f"peak {biggest:.0f}", True, (200, 200, 200))
    right_label = font.render(f"Year {last_year:.0f}", True, (200, 200, 200))

    surface.blit(left_label, (plot.x, label_y))
    surface.blit(
        middle_label,
        (plot.x + plot.width // 2 - middle_label.get_width() // 2, label_y)
    )
    surface.blit(
        right_label,
        (plot.x + plot.width - right_label.get_width(), label_y)
    )