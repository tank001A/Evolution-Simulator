# lookup tables that turn the spreadsheet text into simulation numbers
# every number in this file is an assumed simulation value, not measured data

# spelling mistakes found in the life form column
LIFE_FORM_TYPO_FIXES = {
    "hemicryprophyte": "hemicryptophyte",
    "hemicyptophyte": "hemicryptophyte"
}

# min_soil_depth: soil depth needed to establish (tile.soil_depth, 0-100)
# min_water: water needed to establish (tile.water_content, 0-100)
# height_layer: 1 = ground, 2 = low, 3 = shrub, 4 = canopy (used for shading later)
PLANT_CATEGORIES = {
    "annual": {
        "min_soil_depth": 5.0,
        "min_water": 0.0,
        "growth_rate": 0.06,
        "carrying_capacity": 80.0,
        "mortality_rate": 0.02,
        "spread_distance": 3,
        "height_layer": 1
    },
    "perennial_herb": {
        "min_soil_depth": 5.0,
        "min_water": 0.0,
        "growth_rate": 0.03,
        "carrying_capacity": 150.0,
        "mortality_rate": 0.008,
        "spread_distance": 2,
        "height_layer": 1
    },
    "dwarf_shrub": {
        "min_soil_depth": 10.0,
        "min_water": 0.0,
        "growth_rate": 0.015,
        "carrying_capacity": 200.0,
        "mortality_rate": 0.005,
        "spread_distance": 1,
        "height_layer": 2
    },
    "shrub": {
        "min_soil_depth": 20.0,
        "min_water": 0.0,
        "growth_rate": 0.01,
        "carrying_capacity": 300.0,
        "mortality_rate": 0.003,
        "spread_distance": 2,
        "height_layer": 3
    },
    "tree": {
        "min_soil_depth": 50.0,
        "min_water": 0.0,
        "growth_rate": 0.005,
        "carrying_capacity": 1000.0,
        "mortality_rate": 0.001,
        "spread_distance": 3,
        "height_layer": 4
    },
    "marsh": {
        "min_soil_depth": 0.0,
        "min_water": 70.0,
        "growth_rate": 0.03,
        "carrying_capacity": 200.0,
        "mortality_rate": 0.01,
        "spread_distance": 2,
        "height_layer": 2
    },
    "aquatic": {
        "min_soil_depth": 0.0,
        "min_water": 90.0,
        "growth_rate": 0.04,
        "carrying_capacity": 100.0,
        "mortality_rate": 0.02,
        "spread_distance": 2,
        "height_layer": 1
    }
}


def split_life_form(text):
    # "hemicryptophyte / helophyte" becomes ["hemicryptophyte", "helophyte"]
    parts = []

    for part in str(text).split("/"):
        part = part.strip().lower()
        part = LIFE_FORM_TYPO_FIXES.get(part, part)
        parts.append(part)

    return parts


def get_category(life_form_text):
    if not isinstance(life_form_text, str):
        return None

    parts = split_life_form(life_form_text)

    # climbers and epiphytes do not fit any category so they are left out
    if "vine" in parts or "epiphyte" in parts:
        return "climber"

    # water types are checked first so reed does not become a land herb
    if "hydrophyte" in parts:
        return "aquatic"

    if "helophyte" in parts:
        return "marsh"

    first = parts[0]

    if first == "therophyte":
        return "annual"

    if first == "hemicryptophyte" or first == "geophyte":
        return "perennial_herb"

    if first == "chamaephyte":
        return "dwarf_shrub"

    if first == "phanerophyte":
        if "tree" in parts:
            return "tree"
        return "shrub"

    return None


def get_csr_fractions(code):
    # turns a code like "CR" or "S/CSR" into three fractions that add up to 1
    # C = competitor, S = stress tolerator, R = ruderal
    if not isinstance(code, str) or code.strip() == "":
        # if the plant does not have a CSR classification, assign equal fractions and use C, S, R as a default
        return 1 / 3, 1 / 3, 1 / 3

    totals = {"C": 0.0, "S": 0.0, "R": 0.0}
    options = code.replace(" ", "").upper().split("/")

    for option in options:
        for letter in option:
            if letter in totals:
                totals[letter] += 1 / len(option)

    count = len(options)

    return (
        totals["C"] / count,
        totals["S"] / count,
        totals["R"] / count
    )


def get_species_parameters(category, c, s, r):
    base = PLANT_CATEGORIES[category]

    # ruderals grow faster and stress tolerators grow slower
    growth_rate = base["growth_rate"] * (1 + 0.5 * r - 0.5 * s)

    # competitors get bigger, ruderals stay smaller
    carrying_capacity = base["carrying_capacity"] * (1 + 0.5 * c - 0.25 * r)

    # ruderals die young, stress tolerators live long
    mortality_rate = base["mortality_rate"] * (1 + 0.5 * r - 0.5 * s)

    # ruderals spread further
    spread_distance = max(1, round(base["spread_distance"] * (1 + r)))

    # stress tolerators cope with conditions further from their preference
    tolerance_width = 2.0 * (1 + 0.5 * s)

    return {
        "growth_rate": growth_rate,
        "carrying_capacity": carrying_capacity,
        "mortality_rate": mortality_rate,
        "spread_distance": spread_distance,
        "tolerance_width": tolerance_width
    }