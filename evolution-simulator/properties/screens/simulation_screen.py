import pygame

from account_handling.accounts import get_save_file
from properties.classes.worldbehavior.save_manager import load_world, save_world
from properties.screens.screen_stack import Screen


class SimulationScreen(Screen):
    def __init__(self, app, world):
        super().__init__(app)
        self.world = world

    def save(self):
        save_world(self.world, get_save_file(self.app.current_user))

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.save()
            self.app.stack.pop()
            return

        # move the key and mouse handling from your current main.py here

    def update(self, delta_time):
        # move the code that steps the world from your current main.py here
        pass

    def draw(self, surface):
        # move your current drawing code here
        pass