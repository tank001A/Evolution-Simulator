# each trait has a smallest and largest allowed value
TRAIT_LIMITS = {
    "speed": (0.2, 3.0),
    "vision": (1.0, 6.0),
    "size": (0.5, 3.0),
    "efficiency": (0.5, 2.0)
}

DEFAULT_TRAITS = {
    "speed": 1.0,
    "vision": 3.0,
    "size": 1.0,
    "efficiency": 1.0
}

# a mutation moves a trait by a random amount, normally within this share of its range
MUTATION_STEP = 0.08


def clamp(value, smallest, largest):
    return max(smallest, min(largest, value))


def check_traits(traits):
    # used when a user designs a species, so bad input is refused with a clear message
    checked = {}

    for name, (smallest, largest) in TRAIT_LIMITS.items():
        if name not in traits:
            raise ValueError(f"The trait '{name}' is missing.")

        value = traits[name]

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name.title()} must be a number.")

        if value < smallest or value > largest:
            raise ValueError(f"{name.title()} must be between {smallest} and {largest}.")

        checked[name] = float(value)

    for name in traits:
        if name not in TRAIT_LIMITS:
            raise ValueError(f"'{name}' is not a trait.")

    return checked


def mutate_traits(traits, mutation_rate, rng):
    # returns the new traits and a list of (trait, old value, new value) for every change
    child = dict(traits)
    changes = []

    for name, (smallest, largest) in TRAIT_LIMITS.items():
        if rng.random() < mutation_rate:
            step = rng.gauss(0.0, MUTATION_STEP * (largest - smallest))
            new_value = clamp(traits[name] + step, smallest, largest)

            if new_value != traits[name]:
                child[name] = new_value
                changes.append((name, traits[name], new_value))

    return child, changes
