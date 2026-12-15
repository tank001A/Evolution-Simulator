import heapq
import random

# how much a fully crowded tile slows seeds down
CROWDING_COST = 2.0


def get_crossing_cost(tile):
    crowding = 0.0

    for population in tile.populations.values():
        if population.alive:
            crowding += population.density / population.carrying_capacity

    return 1.0 + CROWDING_COST * min(crowding, 1.0)


# Dijkstra's algorithm: the cheapest cost from the start tile to every tile
# that can be reached without going over max_cost
def find_reachable_tiles(world, start_tile, max_cost, cost_function=get_crossing_cost):
    start = (start_tile.row, start_tile.column)

    best_cost = {start: 0.0}
    queue = [(0.0, start)]

    while len(queue) > 0:
        cost, position = heapq.heappop(queue)

        # a cheaper route to this tile was already found
        if cost > best_cost[position]:
            continue

        for neighbour in world.get_neighbouring_tiles(position[0], position[1]):
            new_cost = cost + cost_function(neighbour)

            if new_cost > max_cost:
                continue

            neighbour_position = (neighbour.row, neighbour.column)

            if (
                neighbour_position not in best_cost
                or new_cost < best_cost[neighbour_position]
            ):
                best_cost[neighbour_position] = new_cost
                heapq.heappush(queue, (new_cost, neighbour_position))

    return best_cost


def choose_landing_tile(world, species, start_tile):
    reachable = find_reachable_tiles(
        world,
        start_tile,
        species.spread_distance
    )

    # a seed has to land somewhere else
    del reachable[(start_tile.row, start_tile.column)]

    if len(reachable) == 0:
        return None

    positions = list(reachable.keys())
    weights = []

    # cheaper tiles are much more likely to be where the seed lands
    for position in positions:
        cost = reachable[position]
        weights.append(1.0 / (cost * cost))

    row, column = random.choices(positions, weights)[0]

    return world.get_tile_at(row, column)