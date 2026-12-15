import os

import pygame

from account_handling.accounts import get_save_file
from properties.classes.worldbehavior.save_manager import load_world
from screens.screen_stack import Screen
from screens.simulation_screen import SimulationScreen
from screens.species_screen import SpeciesScreen
from screens.widgets import Button


class MenuScreen(Screen):
    def __init__(self, app):
        super().__init__(app)

        self.rock_button = Button("New rock world")
        self.water_button = Button("New water world")
        self.continue_button = Button("Continue saved world")
        self.logout_button = Button("Log out")

        self.message = ""
        self.check_for_save()

    def check_for_save(self):
        save_file = get_save_file(self.app.current_user)
        self.continue_button.enabled = os.path.exists(save_file)

    def on_resume(self):
        self.check_for_save()

    def place(self):
        width, height = pygame.display.get_surface().get_size()
        left = width // 2 - 140
        top = height // 2 - 100

        self.rock_button.rect = pygame.Rect(left, top, 280, 44)
        self.water_button.rect = pygame.Rect(left, top + 60, 280, 44)
        self.continue_button.rect = pygame.Rect(left, top + 120, 280, 44)
        self.logout_button.rect = pygame.Rect(left, top + 180, 280, 44)

    def continue_world(self):
        try:
            world = load_world(get_save_file(self.app.current_user))
        except (OSError, ValueError, KeyError) as error:
            self.message = f"Could not load: {error}"
            return

        self.app.stack.push(SimulationScreen(self.app, world))

    def log_out(self):
        self.app.current_user = None
        self.app.stack.pop()

    def handle_event(self, event):
        self.place()

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.log_out()
        elif self.rock_button.is_clicked(event):
            self.app.stack.push(SpeciesScreen(self.app, "rock"))
        elif self.water_button.is_clicked(event):
            self.app.stack.push(SpeciesScreen(self.app, "water"))
        elif self.continue_button.is_clicked(event):
            self.continue_world()
        elif self.logout_button.is_clicked(event):
            self.log_out()

    def draw(self, surface):
        self.place()
        surface.fill((20, 35, 20))

        font = self.app.font
        width = surface.get_width()

        title = self.app.big_font.render(f"Welcome, {self.app.current_user}", True, (240, 240, 240))
        surface.blit(title, title.get_rect(center=(width // 2, self.rock_button.rect.y - 50)))

        self.rock_button.draw(surface, font)
        self.water_button.draw(surface, font)
        self.continue_button.draw(surface, font)
        self.logout_button.draw(surface, font)

        message = font.render(self.message, True, (255, 200, 120))
        surface.blit(message, message.get_rect(center=(width // 2, self.logout_button.rect.bottom + 30)))