import pygame

from plant_data_handling.plant_data import load_species
from properties.utility_functions import clamp
from screens.screen_stack import Screen
from screens.simulation_screen import SimulationScreen
from screens.widgets import Button

ROW_HEIGHT = 26
LIST_TOP = 110
BOTTOM_SPACE = 90


class SpeciesScreen(Screen):
    def __init__(self, app, environment_type):
        super().__init__(app)

        self.environment_type = environment_type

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
            button.rect = pygame.Rect(20 + index * 140, 56, 130, 32)

        bottom = height - 60
        self.select_button.rect = pygame.Rect(20, bottom, 140, 40)
        self.clear_button.rect = pygame.Rect(170, bottom, 140, 40)
        self.back_button.rect = pygame.Rect(width - 300, bottom, 130, 40)
        self.start_button.rect = pygame.Rect(width - 160, bottom, 140, 40)

    def toggle_row_at(self, position):
        x, y = position
        rows = self.get_rows_per_page()

        if not (LIST_TOP <= y < LIST_TOP + rows * ROW_HEIGHT):
            return

        index = self.scroll + (y - LIST_TOP) // ROW_HEIGHT
        shown = self.get_shown_species()

        if index >= len(shown):
            return

        species_id = shown[index].id

        if species_id in self.chosen:
            self.chosen.remove(species_id)
        else:
            self.chosen.add(species_id)

    def start(self):
        if len(self.chosen) == 0:
            self.message = "Choose at least one plant first."
            return

        chosen_species = {}

        for species in self.all_species:
            if species.id in self.chosen:
                chosen_species[species.id] = species

        world = self.app.make_world(self.environment_type, chosen_species)

        # replace, so going back from the simulation returns to the menu
        self.app.stack.replace(SimulationScreen(self.app, world))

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
        surface.fill((20, 35, 20))

        font = self.app.font
        width = surface.get_width()

        title = f"Choose the plants that can arrive ({self.environment_type} world)"
        surface.blit(self.app.big_font.render(title, True, (240, 240, 240)), (20, 14))

        for index, button in enumerate(self.category_buttons):
            button.enabled = index != self.category_index
            button.draw(surface, font)

        shown = self.get_shown_species()
        rows = self.get_rows_per_page()

        for row in range(rows):
            index = self.scroll + row

            if index >= len(shown):
                break

            species = shown[index]
            y = LIST_TOP + row * ROW_HEIGHT

            if species.id in self.chosen:
                mark = "[x]"
                colour = (160, 255, 160)
            else:
                mark = "[ ]"
                colour = (220, 220, 220)

            surface.blit(font.render(f"{mark} {species.name}", True, colour), (20, y))
            surface.blit(font.render(species.category, True, (170, 170, 170)), (width - 420, y))

            values = f"L{species.light:.0f} M{species.moisture:.0f} F{species.soil_fertility:.0f}"
            surface.blit(font.render(values, True, (170, 170, 170)), (width - 250, y))

        counter = f"Chosen: {len(self.chosen)}  Showing: {len(shown)}"
        surface.blit(font.render(counter, True, (240, 240, 240)), (330, self.select_button.rect.y + 10))
        surface.blit(font.render(self.message, True, (255, 200, 120)), (330, self.select_button.rect.y - 24))

        self.select_button.draw(surface, font)
        self.clear_button.draw(surface, font)
        self.back_button.draw(surface, font)
        self.start_button.draw(surface, font)