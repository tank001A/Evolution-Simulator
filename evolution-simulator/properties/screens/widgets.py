import pygame

TEXT_COLOUR = (240, 240, 240)
BOX_COLOUR = (30, 40, 30)
BORDER_COLOUR = (200, 200, 200)
ACTIVE_COLOUR = (255, 220, 100)


class Button:
    def __init__(self, text):
        self.text = text
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.enabled = True

    def draw(self, surface, font):
        if self.enabled:
            colour = (60, 110, 60)
        else:
            colour = (60, 60, 60)

        pygame.draw.rect(surface, colour, self.rect)
        pygame.draw.rect(surface, BORDER_COLOUR, self.rect, 2)

        label = font.render(self.text, True, TEXT_COLOUR)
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
            border = ACTIVE_COLOUR
        else:
            border = BORDER_COLOUR

        pygame.draw.rect(surface, BOX_COLOUR, self.rect)
        pygame.draw.rect(surface, border, self.rect, 2)

        if self.hidden:
            shown_text = "*" * len(self.text)
        else:
            shown_text = self.text

        label = font.render(shown_text, True, TEXT_COLOUR)
        surface.blit(label, (self.rect.x + 8, self.rect.y + 6))