import json
import math
import os
import random
import sqlite3
import time
from datetime import datetime

import pygame

from account_handling.accounts import check_login, create_account, get_save_file
from plant_data_handling.plant_data import load_species
from properties.classes.speciesbehavior.organisms.colonisers.rockcolonisers import (
    Moss,
    Lichen
)
from properties.classes.speciesbehavior.organisms.colonisers.watercolonisers import (
    Reeds,
    Phytoplankton
)
from properties.classes.speciesbehavior.organisms.creatures.traits import (
    DEFAULT_TRAITS,
    TRAIT_LIMITS,
    check_traits
)
from properties.classes.worldbehavior.class_world import World
from properties.classes.worldbehavior.creature_layer import (
    PRESSURES,
    SETTING_LIMITS,
    CreatureLayer
)
from properties.classes.worldbehavior.display_colours import (
    OVERLAY_SETTINGS,
    LAYER_COLOURS
)
from properties.classes.worldbehavior.help_page import draw_help, HELP_PAGES
from properties.classes.worldbehavior.other.tiles.rock_tile import RockTile
from properties.classes.worldbehavior.other.tiles.water_tile import WaterTile
from properties.classes.worldbehavior.save_manager import save_world, load_world
from properties.classes.worldbehavior.world_drawing import draw_chart, tile_pictures
from properties.utility_functions import clamp
from run_data_handling import exporter
from run_data_handling.run_data import RunData
from run_data_handling.run_database import (
    compare_runs_sql,
    list_runs,
    load_run,
    open_database,
    save_run
)

# window dimensions are pixels while grid dimensions count tiles
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700
SCREEN_TITLE = "Evolution Simulator"

GRID_WIDTH = 30
GRID_HEIGHT = 30

TARGET_FPS = 45

# the colours of the menu screens, kept together so the look is easy to change
BACKGROUND_COLOUR = (15, 15, 15)
BUTTON_COLOUR = (45, 65, 55)
BUTTON_HOVER_COLOUR = (75, 105, 85)
BUTTON_OFF_COLOUR = (30, 34, 32)
TEXT_COLOUR = (255, 255, 255)
TEXT_OFF_COLOUR = (110, 110, 110)
HINT_COLOUR = (190, 190, 190)
WARNING_COLOUR = (255, 200, 120)


class Stack:
    def __init__(self):
        self.items = []

    def push(self, item):
        self.items.append(item)

    def pop(self):
        if self.is_empty():
            raise IndexError("The stack is empty.")

        return self.items.pop()

    def peek(self):
        if self.is_empty():
            raise IndexError("The stack is empty.")

        return self.items[-1]

    def is_empty(self):
        return len(self.items) == 0

    def size(self):
        return len(self.items)


class Screen:
    def __init__(self, app):
        self.app = app

    def on_enter(self):
        pass

    # called when the screen above this one is removed
    def on_resume(self):
        pass

    # called when the window is closed while this screen is on top
    def on_quit(self):
        pass

    def handle_event(self, event):
        pass

    def update(self, delta_time):
        pass

    def draw(self, surface):
        pass


class ScreenStack:
    def __init__(self):
        self.screens = Stack()

    def push(self, screen):
        self.screens.push(screen)
        screen.on_enter()

    def pop(self):
        self.screens.pop()

        if not self.screens.is_empty():
            self.screens.peek().on_resume()

    def current(self):
        return self.screens.peek()

    def is_empty(self):
        return self.screens.is_empty()

    def size(self):
        return self.screens.size()


def get_menu_rect(index, count):
    # the same layout as the old menu: a centred column of wide buttons
    # it is worked out again every frame because the window can be resized
    width, height = pygame.display.get_surface().get_size()

    button_width = min(400, max(120, width - 40))
    first_y = max(100, height // 2 - 35 * count)

    return pygame.Rect(
        (width - button_width) // 2,
        first_y + index * 85,
        button_width,
        65
    )


def draw_title(surface, font, text, count):
    width = surface.get_width()
    first_rect = get_menu_rect(0, count)

    title = font.render(text, True, TEXT_COLOUR)
    surface.blit(title, title.get_rect(center=(width // 2, first_rect.y - 40)))


def draw_footer(surface, app, count, message, instructions):
    width = surface.get_width()
    last_rect = get_menu_rect(count - 1, count)

    if message != "":
        text = app.font.render(message, True, WARNING_COLOUR)
        surface.blit(text, text.get_rect(center=(width // 2, last_rect.bottom + 30)))

    hint = app.small_font.render(instructions, True, HINT_COLOUR)
    surface.blit(hint, hint.get_rect(center=(width // 2, last_rect.bottom + 58)))


class Button:
    def __init__(self, text, value=None):
        self.text = text
        self.value = value
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.enabled = True

    def draw(self, surface, font):
        if not self.enabled:
            colour = BUTTON_OFF_COLOUR
            text_colour = TEXT_OFF_COLOUR
        elif self.rect.collidepoint(pygame.mouse.get_pos()):
            # a hover colour makes it clearer that the rectangles are buttons
            colour = BUTTON_HOVER_COLOUR
            text_colour = TEXT_COLOUR
        else:
            colour = BUTTON_COLOUR
            text_colour = TEXT_COLOUR

        pygame.draw.rect(surface, colour, self.rect, border_radius=8)

        label = font.render(self.text, True, text_colour)
        surface.blit(label, label.get_rect(center=self.rect.center))

    def is_clicked(self, event):
        return (
            self.enabled
            and event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )


class TextBox:
    def __init__(self, hidden=False, max_length=20):
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.text = ""
        self.hidden = hidden
        self.max_length = max_length

    def handle_key(self, event):
        if event.key == pygame.K_BACKSPACE:
            self.text = self.text[:-1]
        elif (
            event.unicode != ""
            and event.unicode.isprintable()
            and len(self.text) < self.max_length
        ):
            self.text += event.unicode

    def draw(self, surface, font, active):
        if active:
            border = BUTTON_HOVER_COLOUR
        else:
            border = BUTTON_COLOUR

        pygame.draw.rect(surface, (25, 25, 25), self.rect, border_radius=8)
        pygame.draw.rect(surface, border, self.rect, 2, border_radius=8)

        if self.hidden:
            shown_text = "*" * len(self.text)
        else:
            shown_text = self.text

        label = font.render(shown_text, True, TEXT_COLOUR)
        surface.blit(label, label.get_rect(midleft=(self.rect.x + 12, self.rect.centery)))


class ButtonScreen(Screen):
    # a page that is a column of buttons, like the old environment menu
    # each page says what its buttons are and what to do when one is clicked
    instructions = "click on an option - press esc to go back"

    def __init__(self, app):
        super().__init__(app)
        self.message = ""

    def get_title(self):
        return ""

    def get_options(self):
        # a list of (label, value, enabled)
        return []

    def on_choose(self, value):
        pass

    def on_escape(self):
        self.app.stack.pop()

    def make_buttons(self):
        options = self.get_options()
        buttons = []

        for index, (label, value, enabled) in enumerate(options):
            button = Button(label, value)
            button.enabled = enabled
            button.rect = get_menu_rect(index, len(options))
            buttons.append(button)

        return buttons

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.on_escape()
            return

        for button in self.make_buttons():
            if button.is_clicked(event):
                self.on_choose(button.value)
                return

    def draw(self, surface):
        surface.fill(BACKGROUND_COLOUR)

        buttons = self.make_buttons()

        draw_title(surface, self.app.font, self.get_title(), len(buttons))

        for button in buttons:
            button.draw(surface, self.app.font)

        draw_footer(surface, self.app, len(buttons), self.message, self.instructions)


def create_starting_organism(world, species_class):
    row = world.grid_height // 2
    column = world.grid_width // 2

    tile = world.get_tile_at(row, column)

    if world.environment_type == "rock":
        # a prepared patch lets the selected pioneer survive immediately
        # this is not an entirely untouched primary succession starting point
        tile.water_content = 30.0
        tile.nutrient_content = 20.0
        tile.weathering_progress = 10.0

    # the menu supplies a class so this creates exactly the selected species
    # no alternative populations are created in the background
    organism = species_class(
        organism_position=(row, column),
        density=100.0
    )

    organism.record_biomass(tile)
    world.add_organism(organism)


def create_new_world(environment_type, species_class, chosen_species):
    if environment_type == "water":
        tile_class = WaterTile
    else:
        tile_class = RockTile

    world = World(
        name=f"{environment_type.title()} environment",
        grid_height=GRID_HEIGHT,
        grid_width=GRID_WIDTH,
        environment_type=environment_type,
        tile_class=tile_class
    )

    world.set_species_pool(chosen_species)

    create_starting_organism(world, species_class)

    return world


class LoginScreen(Screen):
    def __init__(self, app):
        super().__init__(app)

        self.username_box = TextBox(hidden=False, max_length=20)
        self.password_box = TextBox(hidden=True, max_length=40)
        self.active_box = self.username_box

        self.login_button = Button("Log in")
        self.create_button = Button("Create account")

        self.message = ""

    def on_resume(self):
        # back here after logging out
        self.password_box.text = ""
        self.active_box = self.username_box
        self.message = "Logged out."

    def place(self):
        self.username_box.rect = get_menu_rect(0, 4).inflate(0, -15)
        self.password_box.rect = get_menu_rect(1, 4).inflate(0, -15)
        self.login_button.rect = get_menu_rect(2, 4)
        self.create_button.rect = get_menu_rect(3, 4)

    def log_in(self):
        success, result = check_login(
            self.username_box.text,
            self.password_box.text
        )

        if success:
            self.app.current_user = result
            self.password_box.text = ""
            self.message = ""
            self.app.stack.push(MenuScreen(self.app))
        else:
            self.message = result

    def make_account(self):
        success, result = create_account(
            self.username_box.text,
            self.password_box.text
        )

        if success:
            self.message = "Account created. Now log in."
        else:
            self.message = result

    def handle_event(self, event):
        self.place()

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.app.running = False
            elif event.key == pygame.K_TAB:
                if self.active_box is self.username_box:
                    self.active_box = self.password_box
                else:
                    self.active_box = self.username_box
            elif event.key == pygame.K_RETURN:
                self.log_in()
            else:
                self.active_box.handle_key(event)

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.username_box.rect.collidepoint(event.pos):
                self.active_box = self.username_box
            elif self.password_box.rect.collidepoint(event.pos):
                self.active_box = self.password_box

        if self.login_button.is_clicked(event):
            self.log_in()
        elif self.create_button.is_clicked(event):
            self.make_account()

    def draw(self, surface):
        self.place()
        surface.fill(BACKGROUND_COLOUR)

        font = self.app.font

        draw_title(surface, font, "Log in or create an account", 4)

        for box, label in (
            (self.username_box, "Username"),
            (self.password_box, "Password")
        ):
            text = self.app.small_font.render(label, True, HINT_COLOUR)
            surface.blit(text, (box.rect.x + 4, box.rect.y - 16))
            box.draw(surface, font, box is self.active_box)

        self.login_button.draw(surface, font)
        self.create_button.draw(surface, font)

        draw_footer(
            surface,
            self.app,
            4,
            self.message,
            "tab switches box - enter logs in - esc quits"
        )


class MenuScreen(ButtonScreen):
    instructions = "click on an option - press esc to log out"

    def get_title(self):
        return f"Welcome, {self.app.current_user}"

    def get_options(self):
        has_save = os.path.exists(get_save_file(self.app.current_user))

        return [
            ("New rocky world", "rock", True),
            ("New water world", "water", True),
            ("Saved creature runs", "runs", True),
            ("Continue saved world", "continue", has_save),
            ("Log out", "logout", True)
        ]

    def on_choose(self, value):
        if value == "rock" or value == "water":
            self.app.stack.push(ColoniserScreen(self.app, value))
        elif value == "runs":
            self.app.stack.push(RunListScreen(self.app))
        elif value == "continue":
            self.continue_world()
        elif value == "logout":
            self.log_out()

    def on_escape(self):
        self.log_out()

    def continue_world(self):
        try:
            world = load_world(get_save_file(self.app.current_user))
        except (OSError, ValueError, KeyError) as error:
            self.message = f"Could not load: {error}"
            return

        self.message = ""
        screen = SimulationScreen(self.app, world)
        screen.load_layer()
        self.app.stack.push(screen)

    def log_out(self):
        self.app.current_user = None
        self.app.stack.pop()


CHOICES = {
    "rock": [
        ("Moss", Moss),
        ("Lichen", Lichen)
    ],
    "water": [
        ("Phytoplankton", Phytoplankton),
        ("Reeds", Reeds)
    ]
}


class ColoniserScreen(ButtonScreen):
    def __init__(self, app, environment_type):
        super().__init__(app)
        self.environment_type = environment_type

    def get_title(self):
        return "Choose a starting coloniser"

    def get_options(self):
        options = []

        for label, species_class in CHOICES[self.environment_type]:
            options.append((label, species_class, True))

        options.append(("Back", None, True))

        return options

    def on_choose(self, value):
        if value is None:
            self.app.stack.pop()
        else:
            self.app.stack.push(
                SpeciesScreen(self.app, self.environment_type, value)
            )


ROW_HEIGHT = 26
LIST_TOP = 110
BOTTOM_SPACE = 110


class SpeciesScreen(Screen):
    def __init__(self, app, environment_type, species_class):
        super().__init__(app)

        self.environment_type = environment_type
        self.species_class = species_class

        species_dictionary = load_species(environment_type)
        self.all_species = sorted(
            species_dictionary.values(),
            key=lambda species: (species.category, species.name)
        )

        self.categories = ["all"]

        for species in self.all_species:
            if species.category not in self.categories:
                self.categories.append(species.category)

        self.category_buttons = []

        for category in self.categories:
            self.category_buttons.append(Button(category))

        self.category_index = 0
        self.chosen = set()
        self.scroll = 0

        self.select_button = Button("Select shown")
        self.clear_button = Button("Clear shown")
        self.start_button = Button("Start")
        self.back_button = Button("Back")

        self.message = ""

    def get_shown_species(self):
        category = self.categories[self.category_index]

        if category == "all":
            return self.all_species

        shown = []

        for species in self.all_species:
            if species.category == category:
                shown.append(species)

        return shown

    def get_rows_per_page(self):
        height = pygame.display.get_surface().get_height()
        return max(1, (height - BOTTOM_SPACE - LIST_TOP) // ROW_HEIGHT)

    def keep_scroll_in_range(self):
        most = max(0, len(self.get_shown_species()) - self.get_rows_per_page())
        self.scroll = int(clamp(self.scroll, 0, most))

    def place(self):
        width, height = pygame.display.get_surface().get_size()

        for index, button in enumerate(self.category_buttons):
            button.rect = pygame.Rect(20 + index * 140, 56, 130, 34)

        bottom = height - 80
        self.select_button.rect = pygame.Rect(20, bottom, 140, 44)
        self.clear_button.rect = pygame.Rect(170, bottom, 140, 44)
        self.back_button.rect = pygame.Rect(width - 310, bottom, 140, 44)
        self.start_button.rect = pygame.Rect(width - 160, bottom, 140, 44)

    def get_row_rect(self, row):
        width = pygame.display.get_surface().get_width()
        return pygame.Rect(20, LIST_TOP + row * ROW_HEIGHT, width - 40, ROW_HEIGHT - 2)

    def toggle_row_at(self, position):
        for row in range(self.get_rows_per_page()):
            index = self.scroll + row
            shown = self.get_shown_species()

            if index >= len(shown):
                return

            if self.get_row_rect(row).collidepoint(position):
                species_id = shown[index].id

                if species_id in self.chosen:
                    self.chosen.remove(species_id)
                else:
                    self.chosen.add(species_id)

                return

    def start(self):
        if len(self.chosen) == 0:
            self.message = "Choose at least one plant first."
            return

        chosen_species = {}

        for species in self.all_species:
            if species.id in self.chosen:
                chosen_species[species.id] = species

        world = create_new_world(
            self.environment_type,
            self.species_class,
            chosen_species
        )

        # remove this screen and the coloniser screen so that
        # going back from the simulation returns to the menu
        self.app.stack.pop()
        self.app.stack.pop()
        self.app.stack.push(SimulationScreen(self.app, world))

    def handle_event(self, event):
        self.place()

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.stack.pop()
            return

        if event.type == pygame.MOUSEWHEEL:
            self.scroll -= event.y * 3
            self.keep_scroll_in_range()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.toggle_row_at(event.pos)

        for index, button in enumerate(self.category_buttons):
            if button.is_clicked(event):
                self.category_index = index
                self.scroll = 0

        if self.select_button.is_clicked(event):
            for species in self.get_shown_species():
                self.chosen.add(species.id)
        elif self.clear_button.is_clicked(event):
            for species in self.get_shown_species():
                self.chosen.discard(species.id)
        elif self.back_button.is_clicked(event):
            self.app.stack.pop()
        elif self.start_button.is_clicked(event):
            self.start()

    def draw(self, surface):
        self.place()
        self.keep_scroll_in_range()
        surface.fill(BACKGROUND_COLOUR)

        font = self.app.font
        width, height = surface.get_size()

        title = f"Choose the plants that can arrive ({self.environment_type} world)"
        title_text = font.render(title, True, TEXT_COLOUR)
        surface.blit(title_text, title_text.get_rect(center=(width // 2, 28)))

        for index, button in enumerate(self.category_buttons):
            # the category being shown looks switched off
            button.enabled = index != self.category_index
            button.draw(surface, font)

        shown = self.get_shown_species()
        mouse_position = pygame.mouse.get_pos()

        for row in range(self.get_rows_per_page()):
            index = self.scroll + row

            if index >= len(shown):
                break

            species = shown[index]
            row_rect = self.get_row_rect(row)

            if row_rect.collidepoint(mouse_position):
                pygame.draw.rect(surface, BUTTON_HOVER_COLOUR, row_rect, border_radius=6)
            elif species.id in self.chosen:
                pygame.draw.rect(surface, BUTTON_COLOUR, row_rect, border_radius=6)

            if species.id in self.chosen:
                mark = "[x]"
            else:
                mark = "[ ]"

            surface.blit(font.render(f"{mark} {species.name}", True, TEXT_COLOUR), (row_rect.x + 10, row_rect.y + 4))
            surface.blit(font.render(species.category, True, HINT_COLOUR), (width - 440, row_rect.y + 4))

            values = f"L{species.light:.0f} M{species.moisture:.0f} F{species.soil_fertility:.0f}"
            surface.blit(font.render(values, True, HINT_COLOUR), (width - 260, row_rect.y + 4))

        counter = f"Chosen: {len(self.chosen)}   Showing: {len(shown)}"
        surface.blit(font.render(counter, True, TEXT_COLOUR), (330, self.select_button.rect.y + 14))

        if self.message != "":
            warning = font.render(self.message, True, WARNING_COLOUR)
            surface.blit(warning, (330, self.select_button.rect.y - 22))

        self.select_button.draw(surface, font)
        self.clear_button.draw(surface, font)
        self.back_button.draw(surface, font)
        self.start_button.draw(surface, font)

        hint = self.app.small_font.render(
            "click a plant to choose it - mouse wheel scrolls - esc goes back",
            True,
            HINT_COLOUR
        )
        surface.blit(hint, hint.get_rect(center=(width // 2, height - 16)))


def get_run_database_path(user):
    folder = os.path.dirname(get_save_file(user))

    if folder == "":
        folder = "."

    os.makedirs(folder, exist_ok=True)

    return os.path.join(folder, "runs.db")


def get_export_folder(user, name):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = "".join(char if char.isalnum() else "_" for char in name)

    return os.path.join("exports", str(user), f"{safe_name}_{stamp}")


# colours that stay distinguishable for most colour-blind users
SPECIES_COLOURS = [
    (230, 159, 0),
    (86, 180, 233),
    (0, 158, 115),
    (240, 228, 66),
    (0, 114, 178),
    (213, 94, 0),
    (204, 121, 167)
]

CHART_BACKGROUND = (30, 30, 30)
FOOD_COLOUR = (120, 220, 120)
HAZARD_COLOUR = (190, 60, 60)
ARENA_COLOUR = (22, 28, 24)

SETTING_LABELS = {
    "starting_population": "Population",
    "food_availability": "Max food",
    "food_spawn_rate": "Food regrowth",
    "mutation_rate": "Mutation rate",
    "energy_consumption": "Energy use",
    "hazard_count": "Hazard tiles",
    "simulation_speed": "Speed"
}

SETTING_STEPS = {
    "starting_population": (5, 0),
    "food_availability": (10, 0),
    "food_spawn_rate": (0.05, 2),
    "mutation_rate": (0.05, 2),
    "energy_consumption": (0.1, 2),
    "hazard_count": (1, 0),
    "simulation_speed": (1, 0)
}

SETTING_TIPS = {
    "starting_population": "Creatures are added or removed straight away to match this number.",
    "food_availability": "The most food one tile can hold. Plants make a tile produce more.",
    "food_spawn_rate": "How fast food grows back on a tile with full plant cover. Lower values make food scarce.",
    "mutation_rate": "The chance that each trait changes when a creature has offspring.",
    "energy_consumption": "How quickly all creatures use up energy. Higher means harsher.",
    "hazard_count": "Hazard tiles drain the energy of any creature standing on them.",
    "simulation_speed": "How fast the whole simulation runs, plants and creatures together ([ and ] change it)."
}

PRESSURE_SHORT_NAMES = {
    "famine": "Famine",
    "hazard surge": "Hazards",
    "high energy cost": "Energy cost"
}

PRESSURE_TIPS = {
    "famine": "Famine: new food appears four times less often.",
    "hazard surge": "Hazard surge: three times as many hazards.",
    "high energy cost": "High energy cost: every creature uses 50% more energy."
}

TRAIT_STEPS = {
    "speed": (0.1, 1),
    "vision": (0.5, 1),
    "size": (0.1, 1),
    "efficiency": (0.1, 1)
}

TRAIT_TIPS = {
    "speed": "Speed: how far the creature moves each tick. Faster creatures use more energy.",
    "vision": "Vision range: how far away the creature can see food and hazards.",
    "size": "Size: bigger creatures touch food from further away but use more energy.",
    "efficiency": "Energy efficiency: higher values mean less energy is used each tick."
}

FRAME_TIME_BUDGET = 0.022
MAX_SPECIES = 4


class Stepper:
    # a label with a minus button, the value and a plus button
    def __init__(self, label, tip, get_value, set_value, step, decimals):
        self.label = label
        self.tip = tip
        self.get_value = get_value
        self.set_value = set_value
        self.step = step
        self.decimals = decimals
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.minus = pygame.Rect(0, 0, 0, 0)
        self.plus = pygame.Rect(0, 0, 0, 0)

    def place(self, x, y, width, height=24):
        self.rect = pygame.Rect(x, y, width, height)
        self.minus = pygame.Rect(x + width - 120, y, 26, height)
        self.plus = pygame.Rect(x + width - 26, y, 26, height)

    def format_value(self):
        value = self.get_value()

        if self.decimals == 0:
            return str(int(value))

        return f"{value:.{self.decimals}f}"

    def draw(self, surface, font):
        hovered = self.rect.collidepoint(pygame.mouse.get_pos())

        if hovered:
            pygame.draw.rect(surface, (40, 48, 44), self.rect, border_radius=4)

        surface.blit(font.render(self.label, True, TEXT_COLOUR), (self.rect.x + 6, self.rect.y + 5))

        for button, symbol in ((self.minus, "-"), (self.plus, "+")):
            colour = BUTTON_HOVER_COLOUR if button.collidepoint(pygame.mouse.get_pos()) else BUTTON_COLOUR
            pygame.draw.rect(surface, colour, button, border_radius=5)
            text = font.render(symbol, True, TEXT_COLOUR)
            surface.blit(text, text.get_rect(center=button.center))

        value = font.render(self.format_value(), True, TEXT_COLOUR)
        surface.blit(value, value.get_rect(center=((self.minus.right + self.plus.left) // 2, self.rect.centery)))

    # returns 1 or -1 when a button was clicked, otherwise 0
    def click_direction(self, position):
        if self.plus.collidepoint(position):
            return 1

        if self.minus.collidepoint(position):
            return -1

        return 0

    def change(self, direction, smallest, largest):
        value = self.get_value() + direction * self.step
        value = round(max(smallest, min(largest, value)), 4)
        self.set_value(value)


def draw_tooltip(surface, font, text, position):
    words = text.split(" ")
    lines = []
    line = ""

    for word in words:
        if len(line) + len(word) + 1 > 38:
            lines.append(line)
            line = word
        else:
            line = (line + " " + word).strip()

    lines.append(line)

    width = max(font.render(line, True, TEXT_COLOUR).get_width() for line in lines) + 12
    height = len(lines) * 18 + 8
    x = min(position[0] + 14, surface.get_width() - width - 4)
    y = min(position[1] + 14, surface.get_height() - height - 4)

    pygame.draw.rect(surface, (15, 15, 15), (x, y, width, height), border_radius=5)
    pygame.draw.rect(surface, HINT_COLOUR, (x, y, width, height), 1, border_radius=5)

    for index, line in enumerate(lines):
        surface.blit(font.render(line, True, TEXT_COLOUR), (x + 6, y + 4 + index * 18))


def draw_line_chart(surface, rect, title, series, font):
    # series is a list of (label, xs, ys, colour)
    pygame.draw.rect(surface, CHART_BACKGROUND, rect)
    pygame.draw.rect(surface, HINT_COLOUR, rect, 1)
    surface.blit(font.render(title, True, TEXT_COLOUR), (rect.x + 6, rect.y + 3))

    plot = pygame.Rect(rect.x + 34, rect.y + 20, rect.width - 42, rect.height - 34)
    all_x = [x for label, xs, ys, colour in series for x in (xs[0], xs[-1]) if xs]
    all_y = [y for label, xs, ys, colour in series for y in ys]

    if not all_x or not all_y:
        return

    x_min, x_max = min(all_x), max(all_x)
    y_min, y_max = min(0.0, min(all_y)), max(all_y)

    if x_max == x_min:
        x_max = x_min + 1

    if y_max == y_min:
        y_max = y_min + 1

    surface.blit(font.render(f"{y_max:.3g}", True, HINT_COLOUR), (rect.x + 2, plot.y - 4))
    surface.blit(font.render(f"{y_min:.3g}", True, HINT_COLOUR), (rect.x + 2, plot.bottom - 10))
    surface.blit(font.render(str(int(x_max)), True, HINT_COLOUR), (plot.right - 30, plot.bottom + 2))

    for label, xs, ys, colour in series:
        if len(xs) < 2:
            continue

        stride = max(1, len(xs) // max(1, plot.width))
        points = []

        for index in range(0, len(xs), stride):
            px = plot.x + (xs[index] - x_min) / (x_max - x_min) * plot.width
            py = plot.bottom - (ys[index] - y_min) / (y_max - y_min) * plot.height
            points.append((px, py))

        if len(points) >= 2:
            pygame.draw.lines(surface, colour, False, points, 2)


class SeriesCache:
    # keeps chart lines up to date by reading only the history rows added since last time
    def __init__(self):
        self.read = 0
        self.lines = {}

    def update(self, history):
        # a reset or a shorter history means the lines must be built again
        if len(history) < self.read:
            self.read = 0
            self.lines = {}

        for row in history[self.read:]:
            lines = self.lines.setdefault(row["species"], {"tick": []})

            for field in ("population", "mean_speed", "mean_vision", "mean_efficiency", "mean_size"):
                lines.setdefault(field, []).append(row[field])

            lines["tick"].append(row["tick"])

        self.read = len(history)

    def series(self, field, species_names):
        result = []

        for index, name in enumerate(species_names):
            if name in self.lines:
                lines = self.lines[name]
                colour = SPECIES_COLOURS[index % len(SPECIES_COLOURS)]
                result.append((name, lines["tick"], lines[field], colour))

        return result


class CreatureDesignScreen(Screen):
    def __init__(self, app, on_release):
        super().__init__(app)

        self.on_release = on_release
        self.name_box = TextBox(max_length=16)
        self.name_box.text = "Grazer"
        self.traits = dict(DEFAULT_TRAITS)
        self.count = 20
        self.designs = []
        self.message = ""

        self.steppers = []

        for trait in TRAIT_LIMITS:
            step, decimals = TRAIT_STEPS[trait]
            self.steppers.append((trait, Stepper(
                trait.title(),
                TRAIT_TIPS[trait],
                lambda trait=trait: self.traits[trait],
                lambda value, trait=trait: self.traits.__setitem__(trait, value),
                step,
                decimals
            )))

        self.count_stepper = Stepper(
            "Starting count",
            "How many creatures of this species are released into the world.",
            lambda: self.count,
            lambda value: setattr(self, "count", int(value)),
            5,
            0
        )

        self.add_button = Button("Add to list")
        self.start_button = Button("Release")
        self.back_button = Button("Back")

    def place(self):
        width, height = pygame.display.get_surface().get_size()
        left = max(20, width // 2 - 230)

        self.name_box.rect = pygame.Rect(left + 130, 90, 220, 34)

        y = 150

        for trait, stepper in self.steppers:
            stepper.place(left, y, 460)
            y += 34

        self.count_stepper.place(left, y, 460)

        self.add_button.rect = pygame.Rect(left, y + 50, 220, 40)
        self.start_button.rect = pygame.Rect(left + 240, y + 50, 105, 40)
        self.back_button.rect = pygame.Rect(left + 355, y + 50, 105, 40)

    def all_steppers(self):
        return [stepper for trait, stepper in self.steppers] + [self.count_stepper]

    def current_design(self):
        name = self.name_box.text.strip()

        if name == "":
            raise ValueError("Give the species a name.")

        if any(design[0] == name for design in self.designs):
            raise ValueError("That name is already in the list.")

        return name, check_traits(self.traits), self.count

    def add_current(self):
        if len(self.designs) >= MAX_SPECIES:
            raise ValueError(f"No more than {MAX_SPECIES} species at once.")

        self.designs.append(self.current_design())
        self.message = f"Added {self.designs[-1][0]}. Change the traits to design another."

    def release(self):
        if not self.designs:
            self.add_current()

        self.on_release(self.designs)
        self.app.stack.pop()

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.app.stack.pop()
            else:
                self.name_box.handle_key(event)

            return

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        self.place()

        try:
            for trait, stepper in self.steppers:
                direction = stepper.click_direction(event.pos)

                if direction != 0:
                    smallest, largest = TRAIT_LIMITS[trait]
                    stepper.change(direction, smallest, largest)
                    self.message = ""

            direction = self.count_stepper.click_direction(event.pos)

            if direction != 0:
                self.count_stepper.change(direction, 1, 100)

            if self.add_button.rect.collidepoint(event.pos):
                self.add_current()
            elif self.start_button.rect.collidepoint(event.pos):
                self.release()
            elif self.back_button.rect.collidepoint(event.pos):
                self.app.stack.pop()
        except ValueError as error:
            self.message = str(error)

    def draw(self, surface):
        self.place()
        surface.fill(BACKGROUND_COLOUR)
        font = self.app.font
        width = surface.get_width()
        left = max(20, width // 2 - 230)

        title = font.render("Design a species to release into the world", True, TEXT_COLOUR)
        surface.blit(title, title.get_rect(center=(width // 2, 50)))
        surface.blit(font.render("Species name", True, TEXT_COLOUR), (left, 99))
        self.name_box.draw(surface, font, True)

        for stepper in self.all_steppers():
            stepper.draw(surface, font)

        self.add_button.draw(surface, font)
        self.start_button.draw(surface, font)
        self.back_button.draw(surface, font)

        y = self.back_button.rect.bottom + 20

        if self.designs:
            surface.blit(font.render("Species in this release:", True, TEXT_COLOUR), (left, y))

            for index, (name, traits, count) in enumerate(self.designs):
                text = f"{name}: {count} creatures, speed {traits['speed']:.1f}, vision {traits['vision']:.1f}, size {traits['size']:.1f}, efficiency {traits['efficiency']:.1f}"
                colour = SPECIES_COLOURS[index % len(SPECIES_COLOURS)]
                surface.blit(self.app.small_font.render(text, True, colour), (left, y + 24 + index * 20))

        if self.message != "":
            surface.blit(font.render(self.message, True, WARNING_COLOUR), (left, surface.get_height() - 60))

        hint = self.app.small_font.render(
            "hover over a trait for help - creatures appear near the selected tile - esc goes back",
            True,
            HINT_COLOUR
        )
        surface.blit(hint, hint.get_rect(center=(width // 2, surface.get_height() - 20)))

        for stepper in self.all_steppers():
            if stepper.rect.collidepoint(pygame.mouse.get_pos()):
                draw_tooltip(surface, self.app.small_font, stepper.tip, pygame.mouse.get_pos())


class CreaturePanel:
    # the right-hand panel that controls the creatures living on the succession map
    TRAIT_FIELDS = ["mean_speed", "mean_vision", "mean_efficiency", "mean_size"]

    def __init__(self, screen):
        self.screen = screen
        self.trait_index = 0
        self.message = ""
        self.message_timer = 0.0

        self.add_button = Button("Add")
        self.reset_button = Button("Reset")
        self.export_button = Button("Export")
        self.save_button = Button("Save")
        self.buttons = [self.add_button, self.reset_button, self.export_button, self.save_button]
        self.pressure_buttons = {name: Button(PRESSURE_SHORT_NAMES[name]) for name in PRESSURES}
        self.chart_rects = []

        self.steppers = []

        for name in SETTING_LABELS:
            step, decimals = SETTING_STEPS[name]
            self.steppers.append((name, Stepper(
                SETTING_LABELS[name],
                SETTING_TIPS[name],
                lambda name=name: self.screen.get_layer().settings[name],
                lambda value, name=name: self.screen.get_layer().set_setting(name, value),
                step,
                decimals
            )))

    def show_message(self, text):
        self.message = text
        self.message_timer = 4.0

    def place(self, panel):
        x = panel.x + 10
        width = panel.width - 20

        button_width = (width - 3 * 4) // 4

        for index, button in enumerate(self.buttons):
            button.rect = pygame.Rect(x + index * (button_width + 4), 58, button_width, 26)

        pressure_width = (width - 2 * 4) // 3

        for index, button in enumerate(self.pressure_buttons.values()):
            button.rect = pygame.Rect(x + index * (pressure_width + 4), 90, pressure_width, 26)

        y = 122

        for name, stepper in self.steppers:
            stepper.place(x, y, width, 22)
            y += 24

        self.chart_top = y + 6
        chart_width = width
        self.chart_rects = [
            pygame.Rect(x, self.chart_top, chart_width, 84),
            pygame.Rect(x, self.chart_top + 90, chart_width, 84)
        ]
        self.log_top = self.chart_top + 182

    def click(self, position):
        layer = self.screen.get_layer()

        if self.add_button.rect.collidepoint(position):
            self.screen.open_design()
            return True

        if layer is None:
            return False

        if self.reset_button.rect.collidepoint(position):
            layer.reset()
            self.screen.cache = SeriesCache()
            self.screen.warnings_shown = 0
            self.screen.selected_creature_id = None
            self.show_message("Creatures reset to their starting numbers")
            return True

        if self.export_button.rect.collidepoint(position):
            self.screen.export_creatures()
            return True

        if self.save_button.rect.collidepoint(position):
            self.screen.save_creature_run()
            return True

        for name, button in self.pressure_buttons.items():
            if button.rect.collidepoint(position):
                layer.set_pressure(name, not layer.pressures.get(name, False))
                return True

        for name, stepper in self.steppers:
            direction = stepper.click_direction(position)

            if direction != 0:
                smallest, largest, kind = SETTING_LIMITS[name]
                stepper.change(direction, smallest, largest)
                self.show_message(f"{SETTING_LABELS[name]} is now {stepper.format_value()}")
                return True

        for rect in self.chart_rects[1:]:
            if rect.collidepoint(position):
                self.trait_index = (self.trait_index + 1) % len(self.TRAIT_FIELDS)
                return True

        return False

    def draw(self, surface, panel):
        self.place(panel)
        layer = self.screen.get_layer()
        small = self.app_small()
        font = self.screen.app.font

        pygame.draw.rect(surface, (25, 25, 25), panel)
        surface.blit(font.render("Creatures", True, TEXT_COLOUR), (panel.x + 12, 10))

        if self.message_timer > 0:
            self.message_timer -= 0.02

        self.add_button.draw(surface, small)

        if layer is None:
            lines = [
                "No creatures live in this world yet.",
                "",
                "Press Add (or B) to design a species",
                "and release it. If plants have started",
                "to grow, the creatures graze on them.",
                "Their food supply depends on how much",
                "of each tile the plants cover, so the",
                "creatures change as succession moves on.",
                "",
                "G switches back to the tile panel."
            ]

            for index, line in enumerate(lines):
                surface.blit(small.render(line, True, HINT_COLOUR), (panel.x + 12, 100 + index * 18))

            return

        names = list(layer.species)
        counts = {}

        for creature in layer.creatures:
            counts[creature.species_name] = counts.get(creature.species_name, 0) + 1

        text_x = panel.x + 12
        text_y = 34

        for index, name in enumerate(names):
            label = small.render(f"{name}: {counts.get(name, 0)}", True, SPECIES_COLOURS[index % len(SPECIES_COLOURS)])

            if text_x + label.get_width() > panel.right - 8:
                text_x = panel.x + 12
                text_y += 0

            surface.blit(label, (text_x, text_y))
            text_x += label.get_width() + 12

        for button in self.buttons[1:]:
            button.draw(surface, small)

        for name, button in self.pressure_buttons.items():
            button.text = ("[x] " if layer.pressures.get(name, False) else "[ ] ") + PRESSURE_SHORT_NAMES[name]
            button.draw(surface, small)

        for name, stepper in self.steppers:
            stepper.draw(surface, small)

        cache = self.screen.cache
        cache.update(layer.history)

        draw_line_chart(surface, self.chart_rects[0], "Creatures over time", cache.series("population", names), small)

        field = self.TRAIT_FIELDS[self.trait_index]
        draw_line_chart(
            surface,
            self.chart_rects[1],
            field.replace("mean_", "Average ").title() + " (click to change)",
            cache.series(field, names),
            small
        )

        surface.blit(small.render("Timeline", True, TEXT_COLOUR), (panel.x + 12, self.log_top))
        lines = max(1, (surface.get_height() - self.log_top - 44) // 15)

        for index, event in enumerate(layer.events[-lines:]):
            text = f"{event['tick']}: {event['cause']} - {event['effect']}"
            surface.blit(small.render(text[:44], True, HINT_COLOUR), (panel.x + 12, self.log_top + 16 + index * 15))

        if self.message_timer > 0:
            surface.blit(small.render(self.message[:44], True, (255, 255, 120)), (panel.x + 12, surface.get_height() - 18))

    def app_small(self):
        return self.screen.app.small_font

    def tooltip(self, surface, position):
        layer = self.screen.get_layer()
        small = self.app_small()

        if self.add_button.rect.collidepoint(position):
            draw_tooltip(surface, small, "Design a new species and release it into this world (B).", position)
            return True

        if layer is None:
            return False

        for name, stepper in self.steppers:
            if stepper.rect.collidepoint(position):
                draw_tooltip(surface, small, stepper.tip, position)
                return True

        for name, button in self.pressure_buttons.items():
            if button.rect.collidepoint(position):
                draw_tooltip(surface, small, PRESSURE_TIPS[name], position)
                return True

        tips = {
            self.reset_button: "Put the creatures back to their starting numbers. Plants are not changed.",
            self.export_button: "Write graphs, event log and data files to the exports folder.",
            self.save_button: "Save this creature run to your database so it can be compared later."
        }

        for button, tip in tips.items():
            if button.rect.collidepoint(position):
                draw_tooltip(surface, small, tip, position)
                return True

        return False


class CreatureSupport:
    # everything the simulation screen needs to show and control creatures on the map
    def init_creatures(self):
        self.panel_mode = "tile"
        self.creature_panel = CreaturePanel(self)
        self.cache = SeriesCache()
        self.selected_creature_id = None
        self.show_food = False
        self.warning = ""
        self.warning_timer = 0.0
        self.warnings_shown = 0
        self.base_speed = 1
        self.hazard_surface = None
        self.food_surface = None
        self.surface_zoom = 0

    def get_layer(self):
        return getattr(self.world, "creature_layer", None)

    def get_speed(self):
        layer = self.get_layer()

        if layer is not None:
            return layer.settings["simulation_speed"]

        return self.base_speed

    def change_speed(self, direction):
        layer = self.get_layer()
        speed = max(1, min(5, self.get_speed() + direction))

        if layer is not None:
            layer.set_setting("simulation_speed", speed)
        else:
            self.base_speed = speed

        self.show_message(f"Speed x{speed}")

    def toggle_panel_mode(self):
        self.panel_mode = "tile" if self.panel_mode == "creatures" else "creatures"

    def open_design(self):
        self.app.stack.push(CreatureDesignScreen(self.app, self.release_species))

    def release_species(self, designs):
        layer = self.get_layer()

        if layer is None:
            layer = CreatureLayer(self.world, seed=random.randrange(1, 10 ** 6), name=f"{self.world.name} creatures")
            layer.settings["simulation_speed"] = self.base_speed
            layer.initial_settings["simulation_speed"] = self.base_speed
            self.world.creature_layer = layer
            self.cache = SeriesCache()

        near = None

        if self.selected_position is not None:
            row, column = self.selected_position
            near = (column + 0.5, row + 0.5)

        for name, traits, count in designs:
            layer.add_species(name, traits, count, near)

        self.panel_mode = "creatures"
        self.show_message("Creatures released")

    def get_creature_file(self):
        folder = os.path.dirname(get_save_file(self.app.current_user))

        if folder == "":
            folder = "."

        return os.path.join(folder, "creatures.json")

    def save_layer(self):
        path = self.get_creature_file()
        layer = self.get_layer()

        # a world without creatures must not inherit the creatures of an older world
        if layer is None:
            if os.path.exists(path):
                os.remove(path)

            return

        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        temporary = path + ".tmp"

        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(layer.to_save(), file)

        os.replace(temporary, path)

    def load_layer(self):
        path = self.get_creature_file()
        self.world.creature_layer = None
        self.cache = SeriesCache()
        self.selected_creature_id = None

        if not os.path.exists(path):
            return

        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)

            self.world.creature_layer = CreatureLayer.from_save(self.world, data)
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.show_message(f"Creatures could not be loaded: {error}")

    def export_creatures(self):
        layer = self.get_layer()
        folder = get_export_folder(self.app.current_user, layer.name)

        try:
            exporter.export_run(RunData.from_world(layer), folder)
            self.creature_panel.show_message(f"Exported to {folder}")
        except (OSError, ValueError) as error:
            self.creature_panel.show_message(f"Could not export: {error}")

    def save_creature_run(self):
        layer = self.get_layer()

        try:
            connection = open_database(get_run_database_path(self.app.current_user))

            try:
                run_id = save_run(connection, RunData.from_world(layer))
            finally:
                connection.close()

            self.creature_panel.show_message(f"Run saved as number {run_id}")
        except (OSError, sqlite3.Error, ValueError) as error:
            self.creature_panel.show_message(f"Could not save: {error}")

    def get_toggle_rect(self):
        panel = self.get_panel_rect()

        return pygame.Rect(panel.right - 96, 6, 90, 22)

    def draw_panel_toggle(self):
        screen = self.get_screen()
        rect = self.get_toggle_rect()
        hovered = rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(screen, BUTTON_HOVER_COLOUR if hovered else BUTTON_COLOUR, rect, border_radius=5)

        label = "Land (G)" if self.panel_mode == "creatures" else "Creatures (G)"
        text = self.small_font.render(label, True, TEXT_COLOUR)
        screen.blit(text, text.get_rect(center=rect.center))

    def handle_creature_click(self, position):
        if self.get_toggle_rect().collidepoint(position):
            self.toggle_panel_mode()
            return True

        panel = self.get_panel_rect()

        if self.panel_mode == "creatures" and panel.collidepoint(position):
            self.creature_panel.place(panel)
            self.creature_panel.click(position)
            return True

        return False

    def world_to_screen(self, x, y):
        viewport = self.get_map_viewport()

        return (
            viewport.x + (x - self.camera_x) * self.zoom,
            viewport.y + (y - self.camera_y) * self.zoom
        )

    def creature_position(self, creature, alpha):
        return (
            creature.previous_x + (creature.x - creature.previous_x) * alpha,
            creature.previous_y + (creature.y - creature.previous_y) * alpha
        )

    def creature_at(self, position):
        layer = self.get_layer()

        if layer is None:
            return None

        best = None
        best_gap = 1e9
        alpha = layer.alpha

        for creature in layer.creatures:
            x, y = self.creature_position(creature, alpha)
            px, py = self.world_to_screen(x, y)
            gap = ((px - position[0]) ** 2 + (py - position[1]) ** 2) ** 0.5
            reach = max(8, creature.radius * self.zoom + 4)

            if gap < reach and gap < best_gap:
                best = creature
                best_gap = gap

        return best

    def make_surfaces(self):
        if self.surface_zoom == self.zoom:
            return

        size = max(1, int(self.zoom))
        self.hazard_surface = pygame.Surface((size, size), pygame.SRCALPHA)
        self.hazard_surface.fill((200, 50, 50, 110))

        if size >= 12:
            pygame.draw.line(self.hazard_surface, (255, 120, 120, 200), (3, 3), (size - 4, size - 4), 2)
            pygame.draw.line(self.hazard_surface, (255, 120, 120, 200), (size - 4, 3), (3, size - 4), 2)

        self.food_surface = pygame.Surface((size, size))
        self.food_surface.fill((90, 200, 90))
        self.surface_zoom = self.zoom

    def draw_creature_layer(self):
        layer = self.get_layer()

        if layer is None:
            return

        screen = self.get_screen()
        viewport = self.get_map_viewport()
        previous_clip = screen.get_clip()
        screen.set_clip(viewport)
        self.make_surfaces()

        try:
            if self.show_food:
                cap = max(1.0, layer.settings["food_availability"])

                for row in range(layer.height):
                    for column in range(layer.width):
                        px, py = self.world_to_screen(column, row)

                        if px + self.zoom < viewport.x or px > viewport.right or py + self.zoom < viewport.y or py > viewport.bottom:
                            continue

                        self.food_surface.set_alpha(int(150 * min(1.0, layer.forage[row][column] / cap)))
                        screen.blit(self.food_surface, (px, py))

            for row, column in layer.hazard_tiles:
                px, py = self.world_to_screen(column, row)
                screen.blit(self.hazard_surface, (px, py))

            names = list(layer.species)
            alpha = layer.alpha

            for creature in layer.creatures:
                x, y = self.creature_position(creature, alpha)
                px, py = self.world_to_screen(x, y)
                radius = max(2, int(creature.radius * self.zoom))

                if px < viewport.x - radius or px > viewport.right + radius or py < viewport.y - radius or py > viewport.bottom + radius:
                    continue

                index = names.index(creature.species_name) if creature.species_name in names else 0
                colour = SPECIES_COLOURS[index % len(SPECIES_COLOURS)]
                dark = (colour[0] // 2, colour[1] // 2, colour[2] // 2)
                centre = (int(px), int(py))

                pygame.draw.circle(screen, colour, centre, radius)
                pygame.draw.circle(screen, dark, centre, radius, 1)

                if self.zoom >= 16:
                    tip = (
                        int(px + math.cos(creature.heading) * radius * 1.6),
                        int(py + math.sin(creature.heading) * radius * 1.6)
                    )
                    pygame.draw.line(screen, dark, centre, tip, 2)

                if self.zoom >= 24:
                    width = radius * 2
                    share = max(0.0, min(1.0, creature.energy / 150.0))
                    top = int(py - radius - 6)
                    pygame.draw.rect(screen, (40, 40, 40), (int(px - radius), top, width, 3))
                    pygame.draw.rect(screen, (230, 200, 60) if share < 0.3 else (120, 220, 120), (int(px - radius), top, int(width * share), 3))

                if creature.creature_id == self.selected_creature_id:
                    pygame.draw.circle(screen, TEXT_COLOUR, centre, max(radius + 3, int(creature.traits["vision"] * self.zoom)), 1)
        finally:
            screen.set_clip(previous_clip)

        if self.warning_timer > 0:
            text = self.status_font.render("WARNING: " + self.warning, True, (255, 120, 120))
            box = text.get_rect(topleft=(viewport.x + 10, viewport.y + 62)).inflate(12, 8)
            pygame.draw.rect(screen, (40, 15, 15), box)
            screen.blit(text, (viewport.x + 10, viewport.y + 62))

    def draw_creature_tooltip(self):
        layer = self.get_layer()
        screen = self.get_screen()
        position = pygame.mouse.get_pos()

        if self.panel_mode == "creatures" and self.get_panel_rect().collidepoint(position):
            self.creature_panel.tooltip(screen, position)

            return

        if layer is None or not self.get_map_viewport().collidepoint(position):
            return

        creature = self.creature_at(position)

        if creature is not None:
            traits = creature.traits
            tip = (
                f"{creature.species_name}, generation {creature.generation}. Energy {creature.energy:.0f}. "
                f"Speed {traits['speed']:.2f}, vision {traits['vision']:.2f}, "
                f"size {traits['size']:.2f}, efficiency {traits['efficiency']:.2f}."
            )
            draw_tooltip(screen, self.small_font, tip, position)

    def after_creature_update(self, delta_time):
        layer = self.get_layer()

        if self.warning_timer > 0:
            self.warning_timer -= delta_time

        if layer is None:
            return

        self.cache.update(layer.history)

        if len(layer.warnings) > self.warnings_shown:
            self.warning = layer.warnings[-1]
            self.warning_timer = 6.0
            self.warnings_shown = len(layer.warnings)


class RunListScreen(Screen):
    def __init__(self, app):
        super().__init__(app)

        self.runs = []
        self.selected = []
        self.message = ""
        self.folder_box = TextBox(max_length=60)
        self.view_button = Button("View run")
        self.compare_button = Button("Compare two")
        self.folder_button = Button("Load folder")
        self.back_button = Button("Back")

    def on_enter(self):
        self.reload()

    def on_resume(self):
        self.reload()

    def reload(self):
        try:
            connection = open_database(get_run_database_path(self.app.current_user))

            try:
                self.runs = list_runs(connection)
            finally:
                connection.close()
        except (OSError, sqlite3.Error) as error:
            self.runs = []
            self.message = f"Could not read saved runs: {error}"

        self.selected = [run_id for run_id in self.selected if any(run[0] == run_id for run in self.runs)]

    def row_rect(self, index):
        return pygame.Rect(40, 90 + index * 28, max(200, pygame.display.get_surface().get_width() - 80), 26)

    def place(self):
        width, height = pygame.display.get_surface().get_size()
        y = height - 110

        self.view_button.rect = pygame.Rect(40, y, 140, 36)
        self.compare_button.rect = pygame.Rect(190, y, 140, 36)
        self.back_button.rect = pygame.Rect(340, y, 140, 36)
        self.folder_box.rect = pygame.Rect(40, y + 46, max(200, width - 260), 34)
        self.folder_button.rect = pygame.Rect(width - 200, y + 46, 160, 34)

    def open_run(self, run_id):
        connection = open_database(get_run_database_path(self.app.current_user))

        try:
            return load_run(connection, run_id)
        finally:
            connection.close()

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.app.stack.pop()
            else:
                self.folder_box.handle_key(event)

            return

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        self.place()

        for index, run in enumerate(self.runs[:20]):
            if self.row_rect(index).collidepoint(event.pos):
                if run[0] in self.selected:
                    self.selected.remove(run[0])
                else:
                    self.selected = (self.selected + [run[0]])[-2:]

        try:
            if self.back_button.rect.collidepoint(event.pos):
                self.app.stack.pop()
            elif self.view_button.rect.collidepoint(event.pos):
                if len(self.selected) != 1:
                    raise ValueError("Select exactly one run to view.")

                self.app.stack.push(RunViewScreen(self.app, self.open_run(self.selected[0])))
            elif self.compare_button.rect.collidepoint(event.pos):
                if len(self.selected) != 2:
                    raise ValueError("Select exactly two runs to compare.")

                first = self.open_run(self.selected[0])
                second = self.open_run(self.selected[1])
                self.app.stack.push(ComparisonScreen(self.app, first, second, self.selected))
            elif self.folder_button.rect.collidepoint(event.pos):
                self.app.stack.push(RunViewScreen(self.app, exporter.load_run(self.folder_box.text.strip())))

            self.message = ""
        except (OSError, ValueError, KeyError, sqlite3.Error) as error:
            self.message = str(error)

    def draw(self, surface):
        self.place()
        surface.fill(BACKGROUND_COLOUR)
        font = self.app.font
        width = surface.get_width()

        title = font.render("Saved creature runs", True, TEXT_COLOUR)
        surface.blit(title, title.get_rect(center=(width // 2, 40)))

        if not self.runs:
            surface.blit(font.render("No runs saved yet. Press Save run or Esc in an arena.", True, HINT_COLOUR), (40, 90))

        for index, (run_id, name, started, ticks) in enumerate(self.runs[:20]):
            rect = self.row_rect(index)
            chosen = run_id in self.selected

            if chosen:
                pygame.draw.rect(surface, BUTTON_COLOUR, rect, border_radius=5)
            elif rect.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(surface, BUTTON_HOVER_COLOUR, rect, border_radius=5)

            mark = "[x]" if chosen else "[ ]"
            surface.blit(font.render(f"{mark} Run {run_id}: {name}   saved {started}   {ticks} ticks", True, TEXT_COLOUR), (rect.x + 8, rect.y + 5))

        for button in (self.view_button, self.compare_button, self.back_button, self.folder_button):
            button.draw(surface, font)

        self.folder_box.draw(surface, font, True)

        if self.folder_box.text == "":
            surface.blit(self.app.small_font.render("folder of an exported run", True, TEXT_OFF_COLOUR), (self.folder_box.rect.x + 12, self.folder_box.rect.y + 11))

        if self.message != "":
            surface.blit(font.render(self.message[:90], True, WARNING_COLOUR), (40, self.view_button.rect.y - 28))


class RunViewScreen(Screen):
    def __init__(self, app, data):
        super().__init__(app)

        self.data = data
        self.message = ""
        self.export_button = Button("Export")
        self.back_button = Button("Back")

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.stack.pop()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.back_button.rect.collidepoint(event.pos):
                self.app.stack.pop()
            elif self.export_button.rect.collidepoint(event.pos):
                folder = get_export_folder(self.app.current_user, self.data.name)

                try:
                    exporter.export_run(self.data, folder)
                    self.message = f"Exported to {folder}"
                except OSError as error:
                    self.message = f"Could not export: {error}"

    def draw(self, surface):
        surface.fill(BACKGROUND_COLOUR)
        font = self.app.font
        small = self.app.small_font
        width, height = surface.get_size()
        names = self.data.species_names()

        surface.blit(font.render(f"{self.data.name}: {self.data.tick} ticks", True, TEXT_COLOUR), (20, 14))

        self.export_button.rect = pygame.Rect(width - 260, 10, 110, 30)
        self.back_button.rect = pygame.Rect(width - 140, 10, 110, 30)
        self.export_button.draw(surface, font)
        self.back_button.draw(surface, font)

        chart_width = (width - 60) // 2
        chart_height = (height - 260) // 2
        fields = [
            ("population", "Population"),
            ("mean_speed", "Average speed"),
            ("mean_vision", "Average vision"),
            ("mean_efficiency", "Average efficiency")
        ]

        for index, (field, title) in enumerate(fields):
            rect = pygame.Rect(20 + (index % 2) * (chart_width + 20), 56 + (index // 2) * (chart_height + 10), chart_width, chart_height)
            series = []

            for number, name in enumerate(names):
                xs, ys = self.data.series(name, field)
                series.append((name, xs, ys, SPECIES_COLOURS[number % len(SPECIES_COLOURS)]))

            draw_line_chart(surface, rect, title, series, small)

        log_top = 56 + 2 * (chart_height + 10)
        surface.blit(font.render("Timeline", True, TEXT_COLOUR), (20, log_top))
        lines = max(1, (height - log_top - 50) // 16)

        for index, event in enumerate(self.data.events[-lines:]):
            text = f"{event['tick']}: {event['cause']} - {event['effect']}"
            surface.blit(small.render(text[:150], True, HINT_COLOUR), (20, log_top + 22 + index * 16))

        if self.message != "":
            surface.blit(small.render(self.message, True, (255, 255, 120)), (20, height - 22))


class ComparisonScreen(Screen):
    def __init__(self, app, first, second, run_ids):
        super().__init__(app)

        self.first = first
        self.second = second
        self.rows = exporter.compare_runs(first, second)
        self.sql_rows = []
        self.message = ""
        self.export_button = Button("Export")
        self.back_button = Button("Back")

        try:
            connection = open_database(get_run_database_path(app.current_user))

            try:
                self.sql_rows = compare_runs_sql(connection, run_ids[0], run_ids[1])
            finally:
                connection.close()
        except (OSError, sqlite3.Error):
            self.sql_rows = []

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.stack.pop()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.back_button.rect.collidepoint(event.pos):
                self.app.stack.pop()
            elif self.export_button.rect.collidepoint(event.pos):
                folder = get_export_folder(self.app.current_user, "comparison")

                try:
                    exporter.export_comparison(self.first, self.second, folder)
                    self.message = f"Exported to {folder}"
                except OSError as error:
                    self.message = f"Could not export: {error}"

    def draw_series(self, surface, rect, title, field):
        series = []
        number = 0

        for run in (self.first, self.second):
            for name in run.species_names():
                xs, ys = run.series(name, field)
                series.append((f"{run.name}: {name}", xs, ys, SPECIES_COLOURS[number % len(SPECIES_COLOURS)]))
                number += 1

        draw_line_chart(surface, rect, title, series, self.app.small_font)

    def draw(self, surface):
        surface.fill(BACKGROUND_COLOUR)
        font = self.app.font
        small = self.app.small_font
        width, height = surface.get_size()

        surface.blit(font.render(f"Comparing {self.first.name} with {self.second.name}", True, TEXT_COLOUR), (20, 14))

        self.export_button.rect = pygame.Rect(width - 260, 10, 110, 30)
        self.back_button.rect = pygame.Rect(width - 140, 10, 110, 30)
        self.export_button.draw(surface, font)
        self.back_button.draw(surface, font)

        chart_width = (width - 60) // 2
        self.draw_series(surface, pygame.Rect(20, 56, chart_width, 200), "Population", "population")
        self.draw_series(surface, pygame.Rect(40 + chart_width, 56, chart_width, 200), "Average speed", "mean_speed")

        top = 270
        surface.blit(font.render("Measure", True, TEXT_COLOUR), (20, top))
        surface.blit(font.render("Species", True, TEXT_COLOUR), (220, top))
        surface.blit(font.render("First run", True, TEXT_COLOUR), (380, top))
        surface.blit(font.render("Second run", True, TEXT_COLOUR), (500, top))
        surface.blit(font.render("Difference", True, TEXT_COLOUR), (630, top))

        lines = max(1, (height - top - 60) // 18)

        for index, (measure, species, value_a, value_b, difference) in enumerate(self.rows[:lines]):
            y = top + 24 + index * 18

            def show(value):
                return "-" if value is None else f"{value:.2f}"

            surface.blit(small.render(measure.replace("_", " "), True, HINT_COLOUR), (20, y))
            surface.blit(small.render(species, True, HINT_COLOUR), (220, y))
            surface.blit(small.render(show(value_a), True, HINT_COLOUR), (380, y))
            surface.blit(small.render(show(value_b), True, HINT_COLOUR), (500, y))
            surface.blit(small.render(show(difference), True, HINT_COLOUR), (630, y))

        if self.message != "":
            surface.blit(small.render(self.message, True, (255, 255, 120)), (20, height - 22))


MAP_WIDTH = 720
PANEL_WIDTH = SCREEN_WIDTH - MAP_WIDTH

# drawing and simulation have separate timers so camera movement does not
# require an environmental calculation on every frame
# these rates target 200 simulation ticks and 45 display frames per second
SIMULATION_TICKS_PER_SECOND = 200
MAX_UPDATES_PER_FRAME = 20

# fixed zoom choices make tile sizes predictable and keep selection simple
ZOOM_LEVELS = [
    1,
    2,
    4,
    8,
    16,
    24,
    32,
    64
]

# 64 makes the small test world visible without several manual zoom steps
# use a lower value when testing much larger worlds
START_ZOOM = 64

PAN_SPEED = 300.0

# share these values between the display and its scroll controls
# this avoids separate hard-coded limits disagreeing with each other
SPECIES_ROW_HEIGHT = 20
MAX_VISIBLE_SPECIES = 15

CONTROL_LINES = [
    "Controls:",
    "P / O / wheel: Zoom",
    "WASD/Arrows: Move",
    "Left click: Select",
    "Page Up/Down: Species",
    "Space: Pause",
    "R: Reset view   C: Chart",
    "0-5: Map overlays",
    "G: Creatures   V: Food view",
    "B: Add species   [ ]: Speed",
    "F11: Fullscreen",
    "F5: Save   F9: Load",
    "H: Help   Esc: Save, exit"
]

# keys 1 to 5 choose a map overlay and 0 goes back to the normal view
OVERLAY_KEYS = {
    pygame.K_1: "soil",
    pygame.K_2: "water",
    pygame.K_3: "light",
    pygame.K_4: "ph",
    pygame.K_5: "diversity"
}

CHART_WIDTH = 300
CHART_HEIGHT = 120

MESSAGE_SECONDS = 3.0


def get_next_zoom(current_zoom, direction):
    current_index = ZOOM_LEVELS.index(current_zoom)

    new_index = max(
        0,
        min(
            len(ZOOM_LEVELS) - 1,
            current_index + direction
        )
    )

    return ZOOM_LEVELS[new_index]


class SimulationScreen(CreatureSupport, Screen):
    def __init__(self, app, world):
        super().__init__(app)

        self.world = world

        self.status_font = pygame.font.Font(None, 20)
        self.small_font = pygame.font.Font(None, 16)
        self.help_title_font = pygame.font.Font(None, 40)
        self.help_font = pygame.font.Font(None, 24)

        self.simulation_timer = 0.0
        self.simulation_interval = 1 / SIMULATION_TICKS_PER_SECOND

        self.statistics_timer = 0.0
        self.statistics_interval = 0.5

        # these are tile coordinates rather than screen pixel coordinates
        self.camera_x = 0.0
        self.camera_y = 0.0
        self.zoom = START_ZOOM

        self.selected_position = None
        self.species_scroll = 0
        self.overlay = None
        self.show_chart = True
        self.show_help = False
        self.help_page = 0
        self.paused_before_help = False

        self.message = ""
        self.message_timer = 0.0

        self.init_creatures()

    def on_enter(self):
        self.world.update_statistics()
        self.world.update_community_stage()
        self.clamp_camera()

    def get_screen(self):
        return pygame.display.get_surface()

    def get_map_viewport(self):
        # read the current surface dimensions rather than the starting window size
        screen = self.get_screen()

        return pygame.Rect(
            0,
            0,
            max(1, screen.get_width() - PANEL_WIDTH),
            screen.get_height()
        )

    def get_panel_rect(self):
        # the panel stays the same width and follows the right window edge
        screen = self.get_screen()

        return pygame.Rect(
            screen.get_width() - PANEL_WIDTH,
            0,
            PANEL_WIDTH,
            screen.get_height()
        )

    def clamp_camera(self):
        viewport = self.get_map_viewport()

        # use the exact visible width in tile units rather than rounding down
        # this avoids a blank strip at the edge when a partial tile is visible
        visible_columns = viewport.width / self.zoom
        visible_rows = viewport.height / self.zoom

        max_camera_x = max(0.0, self.world.grid_width - visible_columns)
        max_camera_y = max(0.0, self.world.grid_height - visible_rows)

        self.camera_x = max(0.0, min(self.camera_x, max_camera_x))
        self.camera_y = max(0.0, min(self.camera_y, max_camera_y))

    def change_zoom(self, direction):
        old_zoom = self.zoom
        new_zoom = get_next_zoom(self.zoom, direction)

        if new_zoom == old_zoom:
            return

        viewport = self.get_map_viewport()

        # preserve the world point at the center of the view while changing scale
        # without this the view would zoom around its top left corner
        centre_x = self.camera_x + viewport.width / (2 * old_zoom)
        centre_y = self.camera_y + viewport.height / (2 * old_zoom)

        self.zoom = new_zoom

        self.camera_x = centre_x - viewport.width / (2 * self.zoom)
        self.camera_y = centre_y - viewport.height / (2 * self.zoom)

        # boundaries take priority if maintaining the center would leave the world
        self.clamp_camera()

    def reset_camera(self):
        self.camera_x = 0.0
        self.camera_y = 0.0
        self.zoom = START_ZOOM

        self.clamp_camera()

    def pan_camera(self, delta_time):
        # held-key checking is used for continuous movement
        # individual press events are used elsewhere for toggles and selection
        keys = pygame.key.get_pressed()

        horizontal = 0
        vertical = 0

        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            horizontal -= 1

        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            horizontal += 1

        if keys[pygame.K_w] or keys[pygame.K_UP]:
            vertical -= 1

        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            vertical += 1

        # opposite directions cancel out
        # elapsed seconds make movement independent of the number of drawn frames
        # dividing by zoom converts screen movement into world tile movement
        pan_amount = PAN_SPEED * delta_time / self.zoom

        self.camera_x += horizontal * pan_amount
        self.camera_y += vertical * pan_amount

        self.clamp_camera()

    def screen_to_tile(self, screen_position):
        viewport = self.get_map_viewport()
        mouse_x, mouse_y = screen_position

        if not viewport.collidepoint(mouse_x, mouse_y):
            return None

        # undo the viewport offset and zoom before applying the camera position
        column = int(
            self.camera_x + (mouse_x - viewport.x) / self.zoom
        )

        row = int(
            self.camera_y + (mouse_y - viewport.y) / self.zoom
        )

        # empty space can be visible when the world is smaller than the viewport
        if not (
            0 <= row < self.world.grid_height
            and 0 <= column < self.world.grid_width
        ):
            return None

        return row, column

    def get_selected_tile(self):
        if self.selected_position is None:
            return None

        row, column = self.selected_position
        return self.world.get_tile_at(row, column)

    def get_species_rows(self, tile):
        if tile is None:
            return []

        # filtering affects this display list rather than deleting populations
        species_rows = [
            (species_name, biomass)
            for species_name, biomass in tile.species_biomass.items()
            if biomass > 0.01
        ]

        # use the biomass part of each pair to put the largest population first
        species_rows.sort(
            key=lambda item: item[1],
            reverse=True
        )

        return species_rows

    def get_tile_information(self, tile):
        # water tiles still inherit rock fields from Tile internally
        # only show the fields that currently make sense for the chosen habitat
        information = [
            f"Position: ({tile.row}, {tile.column})",
            f"Water: {tile.water_content:.2f}",
            f"Nutrients: {tile.nutrient_content:.2f}",
            f"Organic matter: {tile.organic_matter:.2f}"
        ]

        if tile.tile_type == "rock":
            information.extend([
                f"Lithology: {tile.lithology}",
                f"UCS: {tile.ucs_mpa:.1f} MPa",
                f"Weathering: {tile.weathering_progress:.2f}",
                f"Soil: {tile.soil_depth:.2f}",
                f"Stage: {tile.get_succession_stage()}"
            ])

        return information

    def get_controls_top(self):
        return self.get_screen().get_height() - len(CONTROL_LINES) * 20 - 10

    def get_species_list_top(self, tile):
        # match the panel layout so scrolling and rendering use the same space
        # information lines use 21 pixels each followed by the species heading
        # heading, community, time and climax text finish at y 111
        return 111 + len(self.get_tile_information(tile)) * 21 + 40

    def get_species_page_size(self, tile):
        # fit species above the controls instead of always drawing 15 lines
        # otherwise the longer rock information panel can overlap the controls
        available_height = (
            self.get_controls_top()
            - self.get_species_list_top(tile)
            - 10
        )

        return min(
            MAX_VISIBLE_SPECIES,
            max(0, available_height // SPECIES_ROW_HEIGHT)
        )

    def clamp_species_scroll(self):
        tile = self.get_selected_tile()

        if tile is None:
            self.species_scroll = 0
            return

        page_size = self.get_species_page_size(tile)

        if page_size == 0:
            self.species_scroll = 0
            return

        species_count = len(self.get_species_rows(tile))

        # keep the final page filled where possible and handle populations vanishing
        maximum_scroll = max(0, species_count - page_size)
        self.species_scroll = max(0, min(self.species_scroll, maximum_scroll))

    def draw_map(self):
        screen = self.get_screen()
        viewport = self.get_map_viewport()

        self.world.draw_visible(
            screen,
            self.camera_x,
            self.camera_y,
            self.zoom,
            viewport,
            self.selected_position,
            self.overlay
        )

        self.draw_creature_layer()

        if self.overlay is not None:
            label, minimum, maximum = OVERLAY_SETTINGS[self.overlay]

            text = self.status_font.render(
                f"View: {label} (dark = {minimum:g}, yellow = {maximum:g})",
                True,
                (255, 255, 255)
            )

            screen.blit(text, (viewport.x + 10, viewport.y + 10))

        if self.show_chart:
            chart_rect = pygame.Rect(
                viewport.x + 10,
                viewport.bottom - CHART_HEIGHT - 10,
                CHART_WIDTH,
                CHART_HEIGHT
            )

            draw_chart(screen, chart_rect, self.world.history, self.small_font)

        if self.message_timer > 0:
            text = self.status_font.render(self.message, True, (255, 255, 120))
            screen.blit(text, (viewport.x + 10, viewport.y + 36))

    def draw_panel(self):
        screen = self.get_screen()
        panel = self.get_panel_rect()

        pygame.draw.rect(
            screen,
            (25, 25, 25),
            panel
        )

        # clip panel content above the controls so resizing cannot make text
        # from the two sections draw over one another
        previous_clip = screen.get_clip()

        content_rect = pygame.Rect(
            panel.x,
            panel.y,
            panel.width,
            max(0, self.get_controls_top() - 8)
        )

        screen.set_clip(content_rect)

        try:
            tile = self.get_selected_tile()

            x = panel.x + 12
            y = 12

            title = self.status_font.render(
                "Tile information",
                True,
                (255, 255, 255)
            )

            screen.blit(title, (x, y))
            y += 30

            # community state describes the world even when no tile is selected
            stage = self.small_font.render(
                f"Community: {self.world.community_stage}",
                True,
                (180, 255, 180)
            )
            screen.blit(stage, (x, y))
            y += 25

            years = self.small_font.render(
                f"Time: {self.world.get_years_elapsed():.1f} years",
                True,
                (180, 255, 180)
            )
            screen.blit(years, (x, y))
            y += 22

            climax = self.small_font.render(
                self.world.get_climax_summary(),
                True,
                (180, 255, 180)
            )
            screen.blit(climax, (x, y))
            y += 22

            if tile is None:
                lines = [
                    "Click a tile to inspect it.",
                    "",
                    f"Environment: {self.world.environment_type}",
                    "P: Zoom in",
                    "O: Zoom out",
                    "WASD/Arrows: Pan",
                    "R: Reset view"
                ]

                for line in lines:
                    text_surface = self.small_font.render(
                        line,
                        True,
                        (210, 210, 210)
                    )

                    screen.blit(text_surface, (x, y))
                    y += 22

                return

            for line in self.get_tile_information(tile):
                text_surface = self.small_font.render(
                    line,
                    True,
                    (220, 220, 220)
                )

                screen.blit(text_surface, (x, y))
                y += 21

            y += 10

            species_title = self.status_font.render(
                "Species populations",
                True,
                (180, 255, 180)
            )

            screen.blit(species_title, (x, y))
            y += 30

            species_rows = self.get_species_rows(tile)

            if not species_rows:
                text_surface = self.small_font.render(
                    "No species present.",
                    True,
                    (200, 200, 200)
                )

                screen.blit(text_surface, (x, y))
                return

            page_size = self.get_species_page_size(tile)

            visible_species = species_rows[
                self.species_scroll:
                self.species_scroll + page_size
            ]

            for species_name, biomass in visible_species:
                population = tile.populations.get(species_name)

                if population is None:
                    layer = 0
                    code = "-"
                else:
                    layer = population.species.height_layer
                    code = population.species.csr_code

                pygame.draw.rect(
                    screen,
                    LAYER_COLOURS[layer],
                    (x, y + 3, 9, 9)
                )

                text_surface = self.small_font.render(
                    f"{species_name[:18]} {code}: {biomass:.0f}",
                    True,
                    (210, 255, 210)
                )

                screen.blit(text_surface, (x + 14, y))
                y += SPECIES_ROW_HEIGHT
        finally:
            # restore even if an early return was used above
            screen.set_clip(previous_clip)

    def draw_controls(self):
        screen = self.get_screen()
        panel = self.get_panel_rect()
        y = self.get_controls_top()

        for line in CONTROL_LINES:
            text_surface = self.small_font.render(
                line,
                True,
                (180, 180, 180)
            )

            screen.blit(
                text_surface,
                (panel.x + 12, y)
            )

            y += 20

        if self.show_help:
            draw_help(
                screen,
                self.help_title_font,
                self.help_font,
                self.help_page
            )

    def draw(self, surface):
        surface.fill((15, 15, 15))

        # draw the interface after the world so it stays above the map
        self.draw_map()

        if self.panel_mode == "creatures":
            self.creature_panel.draw(surface, self.get_panel_rect())
        else:
            self.draw_panel()
            self.draw_controls()

        self.draw_panel_toggle()
        self.draw_creature_tooltip()

    def toggle_fullscreen(self):
        self.app.fullscreen = not self.app.fullscreen

        if self.app.fullscreen:
            pygame.display.set_mode(
                (0, 0),
                pygame.FULLSCREEN
            )
        else:
            # restore the configured size rather than remembering manual resizes
            pygame.display.set_mode(
                (SCREEN_WIDTH, SCREEN_HEIGHT),
                pygame.RESIZABLE
            )

        self.clamp_camera()
        self.clamp_species_scroll()

    def show_message(self, text):
        self.message = text
        self.message_timer = MESSAGE_SECONDS

    def save_current_world(self):
        try:
            save_world(self.world, get_save_file(self.app.current_user))
            self.save_layer()
            self.show_message("World saved (F9 loads it)")
            return True
        except OSError as error:
            self.show_message(f"Could not save: {error}")
            return False

    def load_saved_world(self):
        try:
            loaded_world = load_world(get_save_file(self.app.current_user))
        except (OSError, ValueError, KeyError) as error:
            self.show_message(f"Could not load: {error}")
            return

        self.world = loaded_world
        self.selected_position = None
        self.species_scroll = 0
        self.simulation_timer = 0.0
        self.statistics_timer = 0.0

        # old tile pictures belong to the old world
        tile_pictures.clear()

        self.load_layer()
        self.warnings_shown = 0

        self.world.update_statistics()
        self.clamp_camera()
        self.show_message("World loaded")

    def save_and_leave(self):
        # stay on this screen if the save failed so progress is not lost
        if self.save_current_world():
            self.app.stack.pop()

    def on_quit(self):
        self.save_current_world()

    def handle_event(self, event):
        if event.type == pygame.VIDEORESIZE:
            if not self.app.fullscreen:
                self.clamp_camera()
                self.clamp_species_scroll()

        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if self.handle_creature_click(event.pos):
                    return

                creature = self.creature_at(event.pos)
                self.selected_creature_id = None if creature is None else creature.creature_id
                self.selected_position = self.screen_to_tile(event.pos)
                self.species_scroll = 0

            elif event.button == 4:
                self.change_zoom(1)

            elif event.button == 5:
                self.change_zoom(-1)

        elif event.type == pygame.KEYDOWN:
            self.handle_key(event.key)

    def handle_key(self, key):
        if self.show_help:
            # while the help is open only these keys do anything
            if key == pygame.K_h or key == pygame.K_F1 or key == pygame.K_ESCAPE:
                self.show_help = False

                if not self.paused_before_help:
                    self.world.continue_world()

            elif key == pygame.K_RIGHT:
                self.help_page = min(len(HELP_PAGES) - 1, self.help_page + 1)

            elif key == pygame.K_LEFT:
                self.help_page = max(0, self.help_page - 1)

        elif key == pygame.K_h or key == pygame.K_F1:
            self.show_help = True
            self.help_page = 0
            self.paused_before_help = self.world.paused
            self.world.pause_world()

        elif key == pygame.K_ESCAPE:
            self.save_and_leave()

        elif key == pygame.K_p:
            self.change_zoom(1)

        elif key == pygame.K_o:
            self.change_zoom(-1)

        elif key == pygame.K_r:
            self.reset_camera()

        elif key in OVERLAY_KEYS:
            self.overlay = OVERLAY_KEYS[key]

        elif key == pygame.K_0:
            self.overlay = None

        elif key == pygame.K_c:
            self.show_chart = not self.show_chart

        elif key == pygame.K_g:
            self.toggle_panel_mode()

        elif key == pygame.K_b:
            self.open_design()

        elif key == pygame.K_v:
            self.show_food = not self.show_food

        elif key == pygame.K_t:
            self.creature_panel.trait_index = (self.creature_panel.trait_index + 1) % len(CreaturePanel.TRAIT_FIELDS)

        elif key == pygame.K_LEFTBRACKET:
            self.change_speed(-1)

        elif key == pygame.K_RIGHTBRACKET:
            self.change_speed(1)

        elif key == pygame.K_F5:
            self.save_current_world()

        elif key == pygame.K_F9:
            self.load_saved_world()

        elif key == pygame.K_SPACE:
            if self.world.paused:
                self.world.continue_world()
            else:
                self.world.pause_world()

        elif key == pygame.K_F11:
            self.toggle_fullscreen()

        elif key == pygame.K_PAGEUP:
            self.species_scroll -= 1
            self.clamp_species_scroll()

        elif key == pygame.K_PAGEDOWN:
            self.species_scroll += 1
            self.clamp_species_scroll()

    def update(self, delta_time):
        if self.message_timer > 0:
            self.message_timer -= delta_time

        # viewing controls remain usable while the simulation is paused
        if not self.show_help:
            self.pan_camera(delta_time)

        if not self.world.paused:
            layer = self.get_layer()
            interval = 1 / (SIMULATION_TICKS_PER_SECOND * self.get_speed())
            self.simulation_timer += delta_time
            updates_done = 0
            started = time.perf_counter()
            ran_out_of_time = False

            # stop after a set number of updates or a set time so a slow frame cannot freeze the program
            while self.simulation_timer >= interval and updates_done < MAX_UPDATES_PER_FRAME:
                self.world.update()

                if layer is not None:
                    layer.advance()

                self.simulation_timer -= interval
                updates_done += 1

                if time.perf_counter() - started > FRAME_TIME_BUDGET:
                    ran_out_of_time = True
                    break

            # throw away the backlog if a limit was hit
            if updates_done == MAX_UPDATES_PER_FRAME or ran_out_of_time:
                self.simulation_timer = 0.0

        self.after_creature_update(delta_time)

        self.statistics_timer += delta_time

        if self.statistics_timer >= self.statistics_interval:
            self.world.update_statistics()

            # only the most recent statistics are needed so missed refreshes
            # do not need to be calculated repeatedly after a slow frame
            self.statistics_timer %= self.statistics_interval

        # populations can disappear or the window can shrink after scrolling
        self.clamp_species_scroll()


class App:
    def __init__(self):
        pygame.init()
        pygame.font.init()

        pygame.display.set_mode(
            (SCREEN_WIDTH, SCREEN_HEIGHT),
            pygame.RESIZABLE
        )

        pygame.display.set_caption(SCREEN_TITLE)

        self.font = pygame.font.Font(None, 20)
        self.small_font = pygame.font.Font(None, 16)

        self.stack = ScreenStack()
        self.current_user = None
        self.fullscreen = False
        self.running = True


def main():
    app = App()
    app.stack.push(LoginScreen(app))

    clock = pygame.time.Clock()

    while app.running and not app.stack.is_empty():
        # tick limits drawing FPS and returns elapsed milliseconds
        delta_time = clock.tick(TARGET_FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                # lets the simulation save before the program closes
                if not app.stack.is_empty():
                    app.stack.current().on_quit()

                app.running = False

            elif not app.stack.is_empty():
                app.stack.current().handle_event(event)

        # stop before doing another update after a close request
        if not app.running or app.stack.is_empty():
            break

        screen = app.stack.current()
        screen.update(delta_time)
        screen.draw(pygame.display.get_surface())

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
