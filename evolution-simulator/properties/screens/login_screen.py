import pygame

from account_handling.accounts import check_login, create_account
from screens.menu_screen import MenuScreen
from screens.screen_stack import Screen
from screens.widgets import Button, TextBox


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
        width, height = pygame.display.get_surface().get_size()
        left = width // 2 - 150
        top = height // 2 - 70

        self.username_box.rect = pygame.Rect(left, top, 300, 36)
        self.password_box.rect = pygame.Rect(left, top + 60, 300, 36)
        self.login_button.rect = pygame.Rect(left, top + 120, 140, 40)
        self.create_button.rect = pygame.Rect(left + 160, top + 120, 140, 40)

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
        surface.fill((20, 35, 20))

        width = surface.get_width()
        font = self.app.font

        title = self.app.big_font.render("Plant Succession Simulator", True, (240, 240, 240))
        surface.blit(title, title.get_rect(center=(width // 2, self.username_box.rect.y - 80)))

        surface.blit(font.render("Username", True, (200, 200, 200)), (self.username_box.rect.x, self.username_box.rect.y - 22))
        surface.blit(font.render("Password", True, (200, 200, 200)), (self.password_box.rect.x, self.password_box.rect.y - 22))

        self.username_box.draw(surface, font, self.active_box is self.username_box)
        self.password_box.draw(surface, font, self.active_box is self.password_box)

        self.login_button.draw(surface, font)
        self.create_button.draw(surface, font)

        message = font.render(self.message, True, (255, 200, 120))
        surface.blit(message, message.get_rect(center=(width // 2, self.login_button.rect.bottom + 30)))