import math

from properties.classes.speciesbehavior.organisms.creatures.traits import mutate_traits

# distance moved in tiles each tick by a creature with a speed of 1
MOVE_PER_SPEED = 0.05

START_ENERGY = 60.0
FOOD_ENERGY = 25.0
HAZARD_DAMAGE = 4.0
REPRODUCTION_THRESHOLD = 100.0
REPRODUCTION_COST = 50.0
CHILD_ENERGY = 45.0

BODY_RADIUS = 0.15
FOOD_RADIUS = 0.1
HAZARD_RADIUS = 0.5

# a creature only turns away from a hazard when it is this close and can see it
HAZARD_AVOID_RANGE = 0.9

# food closer to a hazard than this is not worth the risk
SAFE_FOOD_GAP = 1.3

# running costs per tick
BASE_COST = 0.04
SPEED_COST = 0.03
VISION_COST = 0.01
SIZE_COST = 0.03

# how often a wandering creature turns, and by how much
TURN_CHANCE = 0.1
TURN_SIZE = 0.8


def distance(x1, y1, x2, y2):
    return math.hypot(x2 - x1, y2 - y1)


class Creature:
    def __init__(self, creature_id, species_name, x, y, traits, energy=START_ENERGY, generation=0):
        self.creature_id = creature_id
        self.species_name = species_name
        self.x = x
        self.y = y
        self.traits = dict(traits)
        self.energy = energy
        self.generation = generation
        self.alive = True
        self.heading = 0.0
        self.side = 1 if creature_id % 2 == 0 else -1

    @property
    def radius(self):
        return BODY_RADIUS * self.traits["size"]

    def energy_cost(self, consumption):
        traits = self.traits

        running = (
            BASE_COST
            + SPEED_COST * traits["speed"] ** 2
            + VISION_COST * traits["vision"]
            + SIZE_COST * traits["size"] ** 2
        )

        return running * consumption / traits["efficiency"]

    def nearest(self, things):
        # things is a list of objects with x and y, only those inside the vision range count
        best = None
        best_distance = self.traits["vision"]

        for thing in things:
            gap = distance(self.x, self.y, thing.x, thing.y)

            if gap <= best_distance:
                best = thing
                best_distance = gap

        return best

    def choose_direction(self, world, rng):
        push_x = 0.0
        push_y = 0.0

        # a nearby hazard pushes the creature away from it
        hazard = self.nearest(world.hazards)

        if hazard is not None:
            gap = distance(self.x, self.y, hazard.x, hazard.y)

            if gap <= HAZARD_AVOID_RANGE and gap > 0:
                away_x = (self.x - hazard.x) / gap
                away_y = (self.y - hazard.y) / gap

                # part of the push is sideways so a creature slides round a hazard instead of getting stuck
                push_x += 1.5 * away_x - self.side * away_y
                push_y += 1.5 * away_y + self.side * away_x

        # food that sits next to a hazard is ignored because it is not safe to take
        food = self.nearest(world.safe_food)

        if food is not None:
            gap = distance(self.x, self.y, food.x, food.y)

            if gap > 0:
                push_x += (food.x - self.x) / gap
                push_y += (food.y - self.y) / gap

        if abs(push_x) > 1e-9 or abs(push_y) > 1e-9:
            return math.atan2(push_y, push_x)

        if rng.random() < TURN_CHANCE:
            self.heading += rng.uniform(-TURN_SIZE, TURN_SIZE)

        return self.heading

    def move(self, world, rng):
        direction = self.choose_direction(world, rng)
        step = self.traits["speed"] * MOVE_PER_SPEED

        new_x = self.x + math.cos(direction) * step
        new_y = self.y + math.sin(direction) * step

        # the arena has walls, so a creature that hits one turns round
        if new_x < 0 or new_x > world.width:
            direction = math.pi - direction
            new_x = min(max(new_x, 0.0), world.width)

        if new_y < 0 or new_y > world.height:
            direction = -direction
            new_y = min(max(new_y, 0.0), world.height)

        self.heading = direction
        self.x = new_x
        self.y = new_y

    def eat_and_collide(self, world):
        for food in list(world.food):
            if distance(self.x, self.y, food.x, food.y) <= self.radius + FOOD_RADIUS:
                world.food.remove(food)
                self.energy += FOOD_ENERGY

        for hazard in world.hazards:
            if distance(self.x, self.y, hazard.x, hazard.y) <= self.radius + HAZARD_RADIUS:
                self.energy -= HAZARD_DAMAGE

    def reproduce(self, world, rng):
        if self.energy < REPRODUCTION_THRESHOLD or len(world.creatures) + len(world.newborns) >= world.max_creatures:
            return None

        self.energy -= REPRODUCTION_COST

        traits, changes = mutate_traits(self.traits, world.settings["mutation_rate"], rng)

        child = type(self)(
            world.next_id(),
            self.species_name,
            min(max(self.x + rng.uniform(-0.3, 0.3), 0.0), world.width),
            min(max(self.y + rng.uniform(-0.3, 0.3), 0.0), world.height),
            traits,
            CHILD_ENERGY,
            self.generation + 1
        )

        world.record_mutations(child, changes)

        return child

    def update(self, world, rng):
        self.move(world, rng)
        self.eat_and_collide(world)
        self.energy -= self.energy_cost(world.settings["energy_consumption"])

        if self.energy <= 0:
            self.alive = False
            return None

        return self.reproduce(world, rng)
