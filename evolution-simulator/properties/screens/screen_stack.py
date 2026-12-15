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

    # swaps the top screen without going back through the one below
    def replace(self, screen):
        self.screens.pop()
        self.push(screen)

    def current(self):
        return self.screens.peek()

    def is_empty(self):
        return self.screens.is_empty()

    def size(self):
        return self.screens.size()