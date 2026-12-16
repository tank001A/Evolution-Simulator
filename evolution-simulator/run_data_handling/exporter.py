import csv
import os

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from run_data_handling.run_data import RunData

MAX_POINTS = 1000

TRAIT_FIELDS = [
    ("mean_speed", "Average speed"),
    ("mean_vision", "Average vision range"),
    ("mean_efficiency", "Average energy efficiency"),
    ("mean_size", "Average size")
]


def thin(xs, ys):
    # long runs are thinned so a graph file stays small and quick to draw
    if len(xs) <= MAX_POINTS:
        return xs, ys

    step = len(xs) // MAX_POINTS + 1

    return xs[::step], ys[::step]


def draw_graph(path, title, series, x_label, y_label):
    figure, axes = plt.subplots(figsize=(7, 4))

    for label, (xs, ys) in series.items():
        xs, ys = thin(xs, ys)
        axes.plot(xs, ys, label=label)

    axes.set_title(title)
    axes.set_xlabel(x_label)
    axes.set_ylabel(y_label)
    axes.grid(alpha=0.3)

    if series:
        axes.legend(fontsize=8)

    figure.tight_layout()
    figure.savefig(path, dpi=110)
    plt.close(figure)


def write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(rows)


def export_run(data, folder):
    os.makedirs(folder, exist_ok=True)
    files = []

    def add(name):
        path = os.path.join(folder, name)
        files.append(path)

        return path

    write_csv(
        add("population.csv"),
        ["tick", "species", "population", "food"],
        [[row["tick"], row["species"], row["population"], row["food"]] for row in data.history]
    )

    write_csv(
        add("traits.csv"),
        ["tick", "species", "mean_speed", "mean_vision", "mean_size", "mean_efficiency"],
        [
            [row["tick"], row["species"], row["mean_speed"], row["mean_vision"], row["mean_size"], row["mean_efficiency"]]
            for row in data.history
        ]
    )

    write_csv(
        add("events.csv"),
        ["tick", "category", "cause", "effect"],
        [[event["tick"], event["category"], event["cause"], event["effect"]] for event in data.events]
    )

    write_csv(
        add("setting_changes.csv"),
        ["tick", "parameter", "old_value", "new_value"],
        [[change["tick"], change["parameter"], change["old"], change["new"]] for change in data.setting_changes]
    )

    write_csv(
        add("mutations.csv"),
        ["tick", "creature_id", "species", "trait", "old_value", "new_value"],
        [
            [m["tick"], m["creature_id"], m["species"], m["trait"], m["old"], m["new"]]
            for m in data.mutation_log
        ]
    )

    population = {name: data.series(name, "population") for name in data.species_names()}
    draw_graph(add("population.png"), "Population over time", population, "Tick", "Creatures")

    for field, label in TRAIT_FIELDS:
        series = {name: data.series(name, field) for name in data.species_names()}
        draw_graph(add(f"{field}.png"), f"{label} over time", series, "Tick", label)

    with open(add("summary.txt"), "w", encoding="utf-8") as file:
        summary = data.summary()
        file.write(f"Run: {summary['name']}\n")
        file.write(f"Ticks run: {summary['ticks']}\n")
        file.write(f"Events logged: {summary['events']}\n\n")

        for name, values in summary["species"].items():
            file.write(f"{name}\n")

            for key, value in values.items():
                if isinstance(value, float):
                    value = round(value, 3)

                file.write(f"  {key}: {value}\n")

    # the full run is kept so it can be loaded again later
    data.save_json(add("run.json"))

    return files


def load_run(folder):
    path = os.path.join(folder, "run.json")

    if not os.path.exists(path):
        raise ValueError("That folder does not contain an exported run.")

    return RunData.load_json(path)


def compare_runs(first, second):
    # one row per measure: (measure, species, value in first run, value in second run, difference)
    rows = []
    summary_a = first.summary()["species"]
    summary_b = second.summary()["species"]

    for species in sorted(set(summary_a) | set(summary_b)):
        for measure in ("final_population", "peak_population", "mean_population", "final_speed", "final_vision", "final_efficiency", "final_size"):
            value_a = summary_a.get(species, {}).get(measure)
            value_b = summary_b.get(species, {}).get(measure)
            difference = None

            if value_a is not None and value_b is not None:
                difference = value_b - value_a

            rows.append((measure, species, value_a, value_b, difference))

    return rows


def export_comparison(first, second, folder):
    os.makedirs(folder, exist_ok=True)
    rows = compare_runs(first, second)
    csv_path = os.path.join(folder, "comparison.csv")

    write_csv(
        csv_path,
        ["measure", "species", first.name, second.name, "difference (second - first)"],
        rows
    )

    files = [csv_path]

    for field, title, filename in (
        ("population", "Population: both runs", "comparison_population.png"),
        ("mean_speed", "Average speed: both runs", "comparison_speed.png"),
        ("mean_vision", "Average vision: both runs", "comparison_vision.png"),
        ("mean_efficiency", "Average efficiency: both runs", "comparison_efficiency.png")
    ):
        series = {}

        for run in (first, second):
            for species in run.species_names():
                series[f"{run.name}: {species}"] = run.series(species, field)

        path = os.path.join(folder, filename)
        draw_graph(path, title, series, "Tick", field.replace("_", " "))
        files.append(path)

    return files
