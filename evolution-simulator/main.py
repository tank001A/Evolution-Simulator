import os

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
from properties.classes.worldbehavior.class_world import World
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

# window dimensions are pixels while grid dimensions count tiles
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700
SCREEN_TITLE = "Evolution Simulator"

GRID_WIDTH = 10
GRID_HEIGHT = 10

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
            ("Continue saved world", "continue", has_save),
            ("Log out", "logout", True)
        ]

    def on_choose(self, value):
        if value == "rock" or value == "water":
            self.app.stack.push(ColoniserScreen(self.app, value))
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
        self.app.stack.push(SimulationScreen(self.app, world))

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
    "P / O: Zoom in / out",
    "WASD/Arrows: Move",
    "Left click: Select",
    "Mouse wheel: Zoom",
    "Page Up/Down: Species",
    "Space: Pause",
    "R: Reset view",
    "0-5: Map overlays",
    "C: Chart on/off",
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


class SimulationScreen(Screen):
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
        self.draw_panel()
        self.draw_controls()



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
            self.simulation_timer += delta_time
            updates_done = 0

            # stop after a set number of updates so a slow frame cannot freeze the program
            while (
                self.simulation_timer >= self.simulation_interval
                and updates_done < MAX_UPDATES_PER_FRAME
            ):
                self.world.update()
                self.simulation_timer -= self.simulation_interval
                updates_done += 1

            # throw away the backlog if the cap was hit
            if updates_done == MAX_UPDATES_PER_FRAME:
                self.simulation_timer = 0.0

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