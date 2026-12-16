CREATE TABLE IF NOT EXISTS species (
    species_id      TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    kind            TEXT NOT NULL CHECK (kind IN ('plant', 'coloniser', 'animal')),
    growth_form     TEXT,
    light           REAL,
    moisture        REAL,
    soil_acidity    REAL,
    soil_fertility  REAL,
    salt            REAL,
    csr_code        TEXT,
    speed           REAL,
    vision          REAL,
    size            REAL,
    efficiency      REAL,
    is_custom       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS preset (
    preset_id       INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,
    habitat_type    TEXT NOT NULL CHECK (habitat_type IN ('rock', 'water', 'arena')),
    avg_temperature REAL NOT NULL,
    avg_cloud_cover REAL NOT NULL,
    start_nutrients REAL NOT NULL,
    start_soil      REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS preset_species (
    preset_id  INTEGER NOT NULL REFERENCES preset (preset_id),
    species_id TEXT    NOT NULL REFERENCES species (species_id),
    PRIMARY KEY (preset_id, species_id)
);

CREATE TABLE IF NOT EXISTS run (
    run_id     INTEGER PRIMARY KEY,
    name       TEXT NOT NULL DEFAULT '',
    preset_id  INTEGER NOT NULL REFERENCES preset (preset_id),
    mode       TEXT NOT NULL CHECK (mode IN ('primary', 'secondary', 'none')),
    seed       INTEGER,
    started_at TEXT NOT NULL,
    ticks_run  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS run_species (
    run_id           INTEGER NOT NULL REFERENCES run (run_id),
    species_id       TEXT    NOT NULL REFERENCES species (species_id),
    start_population INTEGER NOT NULL,
    PRIMARY KEY (run_id, species_id)
);

CREATE TABLE IF NOT EXISTS run_sample (
    sample_id       INTEGER PRIMARY KEY,
    run_id          INTEGER NOT NULL REFERENCES run (run_id),
    species_id      TEXT    NOT NULL REFERENCES species (species_id),
    tick            INTEGER NOT NULL,
    population      REAL    NOT NULL,
    mean_speed      REAL,
    mean_vision     REAL,
    mean_efficiency REAL
);

CREATE TABLE IF NOT EXISTS interaction_rule (
    rule_id    INTEGER PRIMARY KEY,
    run_id     INTEGER NOT NULL REFERENCES run (run_id),
    species_a  TEXT NOT NULL REFERENCES species (species_id),
    species_b  TEXT NOT NULL REFERENCES species (species_id),
    kind       TEXT NOT NULL CHECK (kind IN ('predation', 'mutualism', 'commensalism', 'parasitism')),
    strength   REAL NOT NULL CHECK (strength > 0 AND strength <= 1)
);

CREATE TABLE IF NOT EXISTS event_log (
    event_id INTEGER PRIMARY KEY,
    run_id   INTEGER NOT NULL REFERENCES run (run_id),
    tick     INTEGER NOT NULL,
    category TEXT NOT NULL,
    cause    TEXT NOT NULL,
    effect   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS setting_change (
    change_id INTEGER PRIMARY KEY,
    run_id    INTEGER NOT NULL REFERENCES run (run_id),
    tick      INTEGER NOT NULL,
    parameter TEXT NOT NULL,
    old_value REAL,
    new_value REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS saved_state (
    run_id     INTEGER NOT NULL REFERENCES run (run_id),
    slot       TEXT    NOT NULL,
    saved_at   TEXT    NOT NULL,
    state_json TEXT    NOT NULL,
    PRIMARY KEY (run_id, slot)
);
