import pandas as pd

from pathlib import Path

from plant_data_handling.class_plant_species import PlantSpecies
from plant_data_handling.plant_categories import (
    PLANT_CATEGORIES,
    get_category
)

FILE_NAME = Path(__file__).parent / "simulationdataset_final.xlsx"

# True = only species with a measured csr code
# False = also allow species that only have a predicted csr code
ONLY_MEASURED_CSR = True

# which categories can arrive in each environment
PRESET_CATEGORIES = {
    "rock": [
        "annual",
        "perennial_herb",
        "dwarf_shrub",
        "shrub",
        "tree"
    ],
    "water": [
        "aquatic",
        "marsh",
        "perennial_herb",
        "shrub",
        "tree"
    ]
}


def load_data():
    return pd.read_excel(FILE_NAME)


def clean_data(df):
    required_columns = [
        "id",
        "name",
        "light",
        "moisture",
        "soil_acidity",
        "soil_fertility",
        "salt",
        "life_form"
    ]

    df = df.dropna(subset=required_columns)

    if ONLY_MEASURED_CSR:
        df = df.dropna(subset=["survival_strategy"])
    else:
        has_measured = df["survival_strategy"].notna()
        has_predicted = df["predicted_survival_strategy"].notna()
        df = df[has_measured | has_predicted]

    # copy so pandas does not warn when a new column is added
    df = df.copy()
    df["category"] = df["life_form"].apply(get_category)

    # this also removes climbers because they have no category table entry
    df = df[df["category"].isin(list(PLANT_CATEGORIES.keys()))]

    return df


def filter_by_preset(df, preset_name):
    if preset_name in PRESET_CATEGORIES:
        allowed = PRESET_CATEGORIES[preset_name]
        return df[df["category"].isin(allowed)]

    # return everything if preset isn't recognised, useful for testing
    return df


def load_species(preset_name):
    df = load_data()
    df = clean_data(df)
    df = filter_by_preset(df, preset_name)

    species = {}

    for index, row in df.iterrows():
        plant_species = PlantSpecies(row)
        species[plant_species.id] = plant_species

    return species
