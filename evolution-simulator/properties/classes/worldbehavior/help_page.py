import pygame

# each page is a title and a list of short paragraphs
HELP_PAGES = [
    (
        "What is this program?",
        [
            "This program shows how nature slowly takes over bare rock or open water. Scientists call this succession.",
            "Imagine a bare rock, or a brand new pond. At first nothing lives there. Over many years living things arrive one group at a time, and each group makes life easier for the next one.",
            "The program speeds time up so you can watch it happen. One tick of the simulation is one day, and at normal speed about one year passes every two seconds. The Time line in the side panel counts the years.",
            "You do not control the plants. You are watching what happens when the rules of nature are left to run, so you can see what a bare world turns into."
        ]
    ),
    (
        "The story of a rock and a pond",
        [
            "On rock: moss or lichen arrives first because it is tough and needs very little. When it dies it rots into a thin layer of soil.",
            "With a little soil, grasses and flowers can grow, and they make the soil richer. Later come bushes (shrubs), and finally trees.",
            "Tall trees block the light, so the small plants underneath slowly disappear. That is how one group replaces another.",
            "In water: reeds and tiny floating plankton start in open water. When they die they sink and pile up on the bottom, so the pond gets shallower. It turns into marsh, then into land where bushes and trees can grow.",
            "The program does not force this order. Seeds of many kinds of plants land at random, and only the ones that suit the conditions at that moment take root. The order comes from the rules."
        ]
    ),
    (
        "How plants choose where to live",
        [
            "Every plant has favourite conditions: how much light, how wet, how acidic the soil is, how rich the soil is, and how much salt it can cope with. These come from a real list of British plants called PLANTATT.",
            "For each condition the program gives the plant a score from 0 to 1. A perfect match scores 1, and the further the square is from the plant's favourite, the lower the score. The scores are multiplied together, so one really bad condition pulls the whole result down. Salt only counts against a plant when the square is saltier than it can take.",
            "Tough, slow plants (the S plants) forgive a bigger mismatch than other plants do.",
            "A seed also has to pass a size test. Trees need soil at least 50 deep, shrubs 20, small shrubs 10, and herbs 5. Marsh plants need the water level at 70 or more, and water plants 90 or more.",
            "If a seed passes the test it still has to win a dice roll. The better the square suits the plant, the better its chance."
        ]
    ),
    (
        "What happens every moment",
        [
            "Growing: a group of plants grows quickly when it is small and slows down as it fills the square, because a square can only hold so much. The better the square suits the plant, the faster it grows.",
            "Dying: a few plants die all the time. Dead plants turn into organic matter and nutrients, which slowly build the soil. If a square stops suiting a plant, its health drops and the group dies out.",
            "Spreading: plants that have grown well send seeds to nearby squares. Fast, short-lived plants (R) send them further.",
            "Competing: one square holds at most 8 kinds of plant. A newcomer can only push in if it suits the square better than the weakest plant already there.",
            "Shading: tall plants block light for short ones, and bossy competitor plants (C) shade the most. Moss and lichen need light, so they fade out under other plants.",
            "Ponds: dead plants sink and add mud to the bottom. More mud means shallower water, until the pond is marsh and then land."
        ]
    ),
    (
        "Reading the map",
        [
            "Each square is a patch of ground or water. Click one to see what lives there in the side panel.",
            "Zoomed out, a square is coloured by whichever group has the most plant material in it, and the more there is the stronger the colour. Grey-green is moss, lichen, reeds or plankton. Light green is herbs and water plants. Yellow-green is small shrubs and marsh plants. Mid green is shrubs. Dark green is trees.",
            "Water squares start blue. As mud fills them in they turn teal and then olive.",
            "Zoom in to see the plants as little shapes: short lines for annual plants, tall lines for marsh plants, dots for herbs and bushes, and circles with trunks for trees. More shapes means more plants.",
            "Keys 1 to 5 change the map to show one hidden thing at a time: soil depth, water, light at the ground, soil acidity or the number of species. Dark blue means low, yellow means high, and the name of the view shows at the top left. Press 0 to go back."
        ]
    ),
    (
        "The side panel",
        [
            "Tile information shows the square you clicked: its position, how much water, nutrients and rotting plant matter it has, and for rock squares the type of rock, how weathered it is and how deep the soil is.",
                        "Community is the stage the whole world has reached, such as Grassland, Scrub or Woodland. It is named after the tallest kind of plant that makes up a good share of everything growing. Climax tells you whether the world has settled yet. Time is how many years have passed.",
            "Under Species populations, each line is one kind of plant or pioneer growing on that square. The coloured square shows its group (the same colours as the map and chart). Then comes its name, a code, and how much of it there is.",
            "The code uses the letters C, S and R, which come from a real plant classification. C is a competitor: big, and it shades others. S is a stress-tolerator: slow but tough. R is a ruderal: fast, spreads far, short-lived. A code like SC means a bit of both. A dash means a pioneer with no code.",
            "If there are too many to fit, use Page Up and Page Down to scroll the list."
        ]
    ),
    (
        "The chart: what it shows",
        [
            "The chart in the bottom left shows how much living material there is in the whole world, split into five groups, as time goes by. Press C to hide or show it.",
            "Going left to right is time. The left end is the oldest point and the right end is now. The labels under it give the year at each end, with the biggest total in the middle.",
            "Going up is amount. The chart always stretches so its tallest moment reaches the top, so look at the shape and not the exact height. The amounts are in the program's own units and not real kilograms.",
            "The colours are stacked like layers of a cake. At the bottom is P (pioneers), then H (herbs), L (small shrubs and marsh plants), S (shrubs), and T (trees) at the top. The thickness of a band is how much that group has. The height of the whole stack is the total of everything."
        ]
    ),
    (
        "The chart: how it works",
        [
            "About twice a second the program adds up the living material in each group across every square and saves one point. The chart joins those points up into coloured bands.",
            "It keeps the latest 600 points, which is roughly the last 160 years at normal speed. After that the oldest points drop off the left side. It does not save points while the simulation is paused.",
            "How to read it: a band getting thicker means that group is growing. A band getting thinner while the one above it grows means it is being replaced, for example herbs shrinking while trees grow tall.",
            "On a rock, a healthy run looks like a staircase: a thin band of pioneers first, then herbs, then shrubs, and a big band of trees at the end. In water the same thing happens but with reeds and marsh plants first.",
            "When the bands stop changing for a long time, the community has settled. Ecologists call that a climax community."
        ]
    ),
    (
        "Controls",
        [
            "Move around: W A S D or the arrow keys",
            "Zoom: P and O, or the mouse wheel",
            "Select a square: left click",
            "Pause or play: Space",
            "Reset the view: R",
            "Fullscreen: F11",
            "Scroll the plant list: Page Up and Page Down",
            "Map views: 1 soil depth, 2 water, 3 light, 4 acidity (pH), 5 number of species, 0 back to normal",
            "Show or hide the chart: C",
            "Save the world to a file: F5, load it back: F9",
            "Open or close this help: H"
        ]
    )
]


def wrap_text(text, font, max_width):
    # splits a long sentence into lines that fit in max_width pixels
    words = text.split(" ")
    lines = []
    current = ""

    for word in words:
        if current == "":
            test = word
        else:
            test = current + " " + word

        if font.size(test)[0] <= max_width:
            current = test
        else:
            if current != "":
                lines.append(current)
            current = word

    if current != "":
        lines.append(current)

    return lines


def draw_help(surface, title_font, text_font, page_number):
    width = surface.get_width()
    height = surface.get_height()

    # darken everything behind the help box
    shade = pygame.Surface((width, height))
    shade.set_alpha(220)
    shade.fill((10, 15, 10))
    surface.blit(shade, (0, 0))

    margin = 50
    box = pygame.Rect(margin, margin, width - 2 * margin, height - 2 * margin)

    pygame.draw.rect(surface, (30, 42, 32), box)
    pygame.draw.rect(surface, (120, 170, 120), box, 2)

    title, paragraphs = HELP_PAGES[page_number]

    x = box.x + 25
    y = box.y + 20

    title_text = title_font.render(title, True, (200, 255, 200))
    surface.blit(title_text, (x, y))
    y += title_font.get_linesize() + 15

    line_height = text_font.get_linesize()
    text_width = box.width - 50
    bottom_limit = box.bottom - 50

    for paragraph in paragraphs:
        for line in wrap_text(paragraph, text_font, text_width):
            if y + line_height > bottom_limit:
                break

            line_surface = text_font.render(line, True, (230, 230, 230))
            surface.blit(line_surface, (x, y))
            y += line_height

        # a small gap between paragraphs
        y += line_height // 2

    footer = text_font.render(
        f"Page {page_number + 1} of {len(HELP_PAGES)}     "
        "Left / Right: change page     H or Esc: close",
        True,
        (170, 200, 170)
    )

    surface.blit(footer, (x, box.bottom - 35))