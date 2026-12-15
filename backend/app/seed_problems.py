"""Ten starter problems, loaded with `make seed`.

Each problem has a reference solution, and the expected output of every test is worked out by
running it. tests/test_seed_problems.py checks those solutions against simpler, slower ones.

A solution takes the input text and returns the output text. It imports what it needs itself,
so its source can also be submitted to the judge as it is.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from random import Random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Difficulty, Problem, TestCase
from app.schemas import TestCaseCreate


@dataclass(frozen=True)
class Seed:
    slug: str
    title: str
    difficulty: Difficulty
    tags: tuple[str, ...]
    statement: str
    solve: Callable[[str], str]
    samples: tuple[str, ...]
    hidden: Callable[[Random], Iterator[str]]
    time_limit_ms: int = 2000
    memory_limit_mb: int = 256


def join(*lines: object) -> str:
    """Lines of input. A list becomes one line with spaces between its items."""
    return "".join(
        (" ".join(map(str, line)) if isinstance(line, list | tuple) else str(line)) + "\n"
        for line in lines
    )


# --- Easy ---


def solve_bus(text: str) -> str:
    numbers = list(map(int, text.split()))[1:]
    on_board = most = 0
    for off, on in zip(numbers[::2], numbers[1::2], strict=True):
        on_board += on - off
        most = max(most, on_board)
    return str(most)


def hidden_bus(rng: Random) -> Iterator[str]:
    def route(stops: int, biggest: int) -> str:
        lines, on_board = [], 0
        for _ in range(stops):
            off, on = rng.randint(0, on_board), rng.randint(0, biggest)
            on_board += on - off
            lines.append((off, on))
        return join(stops, *lines)

    yield join(1, (0, 0))
    yield join(3, (0, 10), (10, 0), (0, 9))
    yield join(4, (0, 5), (0, 5), (0, 5), (15, 0))
    yield route(50, 20)
    yield route(1000, 1000)


def solve_missing_page(text: str) -> str:
    n, *pages = map(int, text.split())
    return str(n * (n + 1) // 2 - sum(pages))


def hidden_missing_page(rng: Random) -> Iterator[str]:
    def book(n: int, missing: int) -> str:
        pages = [page for page in range(1, n + 1) if page != missing]
        rng.shuffle(pages)
        return join(n, pages)

    yield book(2, 1)
    yield book(2, 2)
    yield book(10, 10)
    yield book(1000, 1)
    yield book(100_000, 73_313)


def solve_warm_spell(text: str) -> str:
    _, *days = map(int, text.split())
    best = run = 1
    for before, today in zip(days, days[1:], strict=False):
        run = run + 1 if today > before else 1
        best = max(best, run)
    return str(best)


def hidden_warm_spell(rng: Random) -> Iterator[str]:
    yield join(1, [-5])
    yield join(5, [3, 3, 3, 3, 3])
    yield join(6, [-3, -2, -1, 0, 1, 2])
    yield join(6, [6, 5, 4, 1, 2, 3])
    yield join(1000, [rng.randint(-50, 50) for _ in range(1000)])
    days = [rng.randint(-1000, 1000) for _ in range(100_000)]
    days[60_000:60_500] = range(-250, 250)
    yield join(100_000, days)


# --- Medium ---


def solve_boxes(text: str) -> str:
    row = text.strip()
    partner = {")": "(", "]": "[", "}": "{"}
    still_open = []
    for position, char in enumerate(row, start=1):
        if char not in partner:
            still_open.append(char)
        elif not still_open or still_open.pop() != partner[char]:
            return str(position)
    return str(len(row) + 1) if still_open else "OK"


def hidden_boxes(rng: Random) -> Iterator[str]:
    def packed(pairs: int) -> str:
        row, closing = [], []
        while pairs or closing:
            if pairs and (not closing or rng.random() < 0.55):
                opened, closed = rng.choice(("()", "[]", "{}"))
                row.append(opened)
                closing.append(closed)
                pairs -= 1
            else:
                row.append(closing.pop())
        return "".join(row)

    yield join("}")
    yield join("(((")
    yield join("([)]")
    yield join("()[]{}")
    yield join(packed(50_000))
    broken = list(packed(50_000))
    broken[90_000] = {"(": "]", "[": "}", "{": ")", ")": "]", "]": "}", "}": ")"}[broken[90_000]]
    yield join("".join(broken))
    yield join("[" * 50_000 + "]" * 49_999)


def solve_coffee(text: str) -> str:
    _, budget, *prices = map(int, text.split())
    best = start = total = 0
    for end, price in enumerate(prices):
        total += price
        while total > budget:
            total -= prices[start]
            start += 1
        best = max(best, end - start + 1)
    return str(best)


def hidden_coffee(rng: Random) -> Iterator[str]:
    yield join((1, 5), [6])
    yield join((1, 5), [5])
    yield join((5, 100), [1, 2, 3, 4, 5])
    yield join((6, 7), [8, 1, 2, 4, 9, 7])
    yield join((1000, 5000), [rng.randint(1, 1000) for _ in range(1000)])
    yield join((100_000, 10**9), [rng.randint(1, 10_000) for _ in range(100_000)])
    yield join((100_000, 250_000_000), [rng.randint(1, 10_000) for _ in range(100_000)])


def solve_rooms(text: str) -> str:
    numbers = list(map(int, text.split()))[1:]
    # At equal times -1 sorts before +1: a room is free again before the next booking starts.
    events = sorted([(t, 1) for t in numbers[::2]] + [(t, -1) for t in numbers[1::2]])
    used = most = 0
    for _, change in events:
        used += change
        most = max(most, used)
    return str(most)


def hidden_rooms(rng: Random) -> Iterator[str]:
    def bookings(n: int, last: int, longest: int) -> str:
        starts = [rng.randint(0, last - longest) for _ in range(n)]
        return join(n, *((start, start + rng.randint(1, longest)) for start in starts))

    yield join(1, (0, 1))
    yield join(3, (1, 2), (2, 3), (3, 4))
    yield join(3, (5, 9), (5, 9), (5, 9))
    yield join(4, (1, 10), (2, 3), (4, 5), (6, 7))
    yield bookings(1000, 1000, 100)
    yield bookings(50_000, 1_000_000, 500)
    yield bookings(50_000, 1_000_000, 900_000)


def solve_islands(text: str) -> str:
    rows = text.split()[2:]
    height, width = len(rows), len(rows[0])
    land = [[char == "#" for char in row] for row in rows]
    count = largest = 0
    for top in range(height):
        for left in range(width):
            if not land[top][left]:
                continue
            count += 1
            size = 0
            land[top][left] = False
            waiting = [(top, left)]
            while waiting:
                y, x = waiting.pop()
                size += 1
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < height and 0 <= nx < width and land[ny][nx]:
                        land[ny][nx] = False
                        waiting.append((ny, nx))
            largest = max(largest, size)
    return f"{count} {largest}"


def hidden_islands(rng: Random) -> Iterator[str]:
    def sea(height: int, width: int, land: float) -> str:
        rows = ("".join("#" if rng.random() < land else "." for _ in range(width))
                for _ in range(height))  # fmt: skip
        return join((height, width), *rows)

    yield join((1, 1), ".")
    yield join((1, 1), "#")
    yield join((3, 3), "#.#", ".#.", "#.#")
    yield join((1, 8), "##.###.#")
    yield sea(50, 70, 0.5)
    yield sea(500, 500, 0.6)
    yield join((500, 500), *["#" * 500] * 500)  # one huge island


# --- Hard ---


def solve_free_road(text: str) -> str:
    import heapq

    numbers = list(map(int, text.split()))
    n, m = numbers[:2]
    roads: list[list[tuple[int, int]]] = [[] for _ in range(n + 1)]
    for i in range(2, 2 + 3 * m, 3):
        a, b, toll = numbers[i : i + 3]
        roads[a].append((b, toll))
        roads[b].append((a, toll))

    # Two copies of the map: town + 0 before using the voucher, town + (n + 1) after it.
    shift = n + 1
    infinity = float("inf")
    cost = [infinity] * (2 * shift)
    cost[1] = 0
    heap = [(0, 1)]
    while heap:
        paid, place = heapq.heappop(heap)
        if paid > cost[place]:
            continue
        used = place >= shift
        town = place - shift if used else place
        if town == n:
            return str(paid)
        for other, toll in roads[town]:
            options = [(other + shift * used, paid + toll)]
            if not used:
                options.append((other + shift, paid))
            for target, total in options:
                if total < cost[target]:
                    cost[target] = total
                    heapq.heappush(heap, (total, target))
    return "-1"


def hidden_free_road(rng: Random) -> Iterator[str]:
    def country(n: int, m: int, highest: int) -> str:
        # A random tree keeps every town reachable; the remaining roads are extra.
        roads = [(rng.randint(max(1, town - 5), town - 1), town) for town in range(2, n + 1)]
        roads += [tuple(rng.sample(range(1, n + 1), 2)) for _ in range(m - len(roads))]
        rng.shuffle(roads)
        return join((n, m), *((a, b, rng.randint(1, highest)) for a, b in roads))

    yield join((2, 1), (1, 2, 1000))
    yield join((3, 1), (1, 2, 5))
    # The cheapest normal route (3 + 3) isn't the best one to use the voucher on (1 + 100).
    yield join((4, 4), (1, 2, 3), (2, 4, 3), (1, 3, 1), (3, 4, 100))
    yield join((2, 3), (1, 2, 9), (1, 2, 4), (2, 1, 7))
    yield country(100, 300, 100)
    yield country(20_000, 20_500, 1000)
    yield country(20_000, 50_000, 1000)


def solve_festival(text: str) -> str:
    from bisect import bisect_right

    numbers = list(map(int, text.split()))[1:]
    shows = sorted(zip(numbers[1::3], numbers[::3], numbers[2::3], strict=True))  # by end
    ends = [end for end, _, _ in shows]
    best = [0]  # best[i] is the most joy possible with only the first i shows
    for index, (_, start, joy) in enumerate(shows):
        compatible = bisect_right(ends, start, 0, index)
        best.append(max(best[-1], best[compatible] + joy))
    return str(best[-1])


def hidden_festival(rng: Random) -> Iterator[str]:
    def programme(n: int, last: int, longest: int) -> str:
        lines = []
        for _ in range(n):
            start = rng.randint(0, last - longest)
            lines.append((start, start + rng.randint(1, longest), rng.randint(1, 1000)))
        return join(n, *lines)

    yield join(1, (0, 1, 7))
    yield join(3, (0, 5, 4), (5, 9, 4), (4, 6, 7))
    yield join(3, (0, 5, 4), (5, 9, 4), (4, 6, 9))
    yield join(4, (1, 100, 50), (1, 2, 20), (2, 3, 20), (3, 4, 20))
    yield programme(1000, 10_000, 500)
    yield programme(50_000, 99_999, 50)
    yield programme(50_000, 99_999, 90_000)


def solve_photo(text: str) -> str:
    _, *line = map(int, text.split())
    swaps = 0
    # Merge sort, counting how many people each one has to step past.
    width = 1
    while width < len(line):
        merged = []
        for start in range(0, len(line), 2 * width):
            left, right = line[start : start + width], line[start + width : start + 2 * width]
            i = j = 0
            while i < len(left) and j < len(right):
                if left[i] <= right[j]:
                    merged.append(left[i])
                    i += 1
                else:
                    merged.append(right[j])
                    j += 1
                    swaps += len(left) - i
            merged += left[i:] or right[j:]
        line = merged
        width *= 2
    return str(swaps)


def hidden_photo(rng: Random) -> Iterator[str]:
    yield join(1, [170])
    yield join(5, [150, 150, 150, 150, 150])
    yield join(5, [5, 4, 3, 2, 1])
    yield join(1000, [rng.randint(1, 20) for _ in range(1000)])
    yield join(100_000, [rng.randint(1, 1_000_000) for _ in range(100_000)])
    yield join(100_000, list(range(100_000, 0, -1)))


SEEDS = [
    Seed(
        slug="the-busiest-moment",
        title="The Busiest Moment",
        difficulty=Difficulty.EASY,
        tags=("simulation",),
        statement="""A bus starts its route empty. At each stop some people get off, and then some people get on.

What is the largest number of people on the bus at any moment between stops?

## Input

The first line has one integer `n`, the number of stops.

Each of the next `n` lines has two integers `off` and `on`: how many people get off and how many get on at that stop.

- `1 <= n <= 1000`
- `0 <= off, on`, and `on <= 1000`
- Nobody gets off who wasn't on the bus.

## Output

Print one integer: the largest number of people on the bus.
""",
        solve=solve_bus,
        samples=("4\n0 3\n1 5\n4 2\n5 0\n", "2\n0 8\n8 8\n"),
        hidden=hidden_bus,
    ),
    Seed(
        slug="the-missing-page",
        title="The Missing Page",
        difficulty=Difficulty.EASY,
        tags=("maths",),
        statement="""An old notebook had `n` pages, numbered from `1` to `n`. It fell apart, and one page is gone. The others were picked up in no particular order.

Which page is missing?

## Input

The first line has one integer `n`, the number of pages the notebook used to have.

The second line has `n - 1` different integers: the pages that were found.

- `2 <= n <= 100000`

## Output

Print the number of the missing page.
""",
        solve=solve_missing_page,
        samples=("5\n2 5 1 4\n", "3\n3 2\n"),
        hidden=hidden_missing_page,
    ),
    Seed(
        slug="warm-spell",
        title="Warm Spell",
        difficulty=Difficulty.EASY,
        tags=("arrays",),
        statement="""A weather station records one temperature per day. A *warm spell* is a run of days in a row where each day is strictly warmer than the day before it. A single day counts as a spell of length 1.

How long is the longest warm spell?

## Input

The first line has one integer `n`, the number of days.

The second line has `n` integers: the temperatures, in order.

- `1 <= n <= 100000`
- Every temperature is between `-1000` and `1000`.

## Output

Print the length of the longest warm spell.
""",
        solve=solve_warm_spell,
        samples=("8\n3 5 4 6 9 12 12 13\n", "4\n9 7 5 3\n"),
        hidden=hidden_warm_spell,
    ),
    Seed(
        slug="boxes-in-boxes",
        title="Boxes in Boxes",
        difficulty=Difficulty.MEDIUM,
        tags=("stack",),
        statement="""A packing robot writes down what it does. It has three kinds of boxes, and writes `(`, `[` or `{` when it opens one, and `)`, `]` or `}` when it closes one.

Boxes go inside each other, so the robot may only close the box it opened most recently among those that are still open. The closing sign must be of the same kind.

Find the first mistake in its notes.

## Input

One line with the notes: between `1` and `100000` characters, each one of `()[]{}`.

## Output

- If there is no mistake, print `OK`.
- If a closing sign is wrong, print the position of the first wrong one, counting from `1`.
- If every closing sign is right but some boxes are never closed, print the length of the notes plus `1`.
""",
        solve=solve_boxes,
        samples=("{[]()}\n", "([)]\n", "[()\n"),
        hidden=hidden_boxes,
    ),
    Seed(
        slug="coffee-budget",
        title="Coffee Budget",
        difficulty=Difficulty.MEDIUM,
        tags=("two pointers", "arrays"),
        statement="""Mira knows what a coffee will cost on each of the next `n` days. She wants to pick some days in a row and buy a coffee on every one of them, without spending more than `b` in total.

What is the largest number of days she can pick?

## Input

The first line has two integers `n` and `b`.

The second line has `n` integers: the price on each day.

- `1 <= n <= 100000`
- `1 <= b <= 1000000000`
- Every price is between `1` and `10000`.

## Output

Print the largest number of days in a row. Print `0` if she can't afford a coffee on any day.
""",
        solve=solve_coffee,
        samples=("6 10\n4 3 2 5 1 1\n", "3 2\n5 3 9\n"),
        hidden=hidden_coffee,
    ),
    Seed(
        slug="enough-rooms",
        title="Enough Rooms",
        difficulty=Difficulty.MEDIUM,
        tags=("sorting",),
        statement="""A school has received `n` room bookings for one day. Each booking has a start and an end time, and needs a room of its own for that time. A room can be used again at once: if one booking ends at the moment another starts, they can share a room.

What is the smallest number of rooms that is enough for all bookings?

## Input

The first line has one integer `n`.

Each of the next `n` lines has two integers `start` and `end`.

- `1 <= n <= 50000`
- `0 <= start < end <= 1000000`

## Output

Print the smallest number of rooms.
""",
        solve=solve_rooms,
        samples=("4\n1 4\n2 5\n4 6\n5 8\n", "3\n0 10\n1 9\n2 8\n"),
        hidden=hidden_rooms,
    ),
    Seed(
        slug="island-survey",
        title="Island Survey",
        difficulty=Difficulty.MEDIUM,
        tags=("graphs", "grids"),
        statement="""A satellite photo of the sea is divided into squares. Each square is land (`#`) or water (`.`). Land squares that share a side belong to the same island. Touching only at a corner doesn't count.

Count the islands, and find the size of the largest one.

## Input

The first line has two integers `h` and `w`, the height and width of the photo.

Each of the next `h` lines has `w` characters, each `#` or `.`.

- `1 <= h, w <= 500`

## Output

Print two integers: the number of islands, and the number of squares in the largest one. If there is no land, print `0 0`.
""",
        solve=solve_islands,
        samples=("4 5\n##..#\n#...#\n..#..\n.##..\n", "2 2\n..\n..\n"),
        hidden=hidden_islands,
        time_limit_ms=3000,
    ),
    Seed(
        slug="one-free-road",
        title="One Free Road",
        difficulty=Difficulty.HARD,
        tags=("graphs", "shortest paths"),
        statement="""A country has `n` towns and `m` roads. Every road connects two towns, can be used in both directions, and has a toll that must be paid each time.

You want to travel from town `1` to town `n`. You also have one voucher: it lets you use one road, once, without paying its toll.

What is the least you have to pay?

## Input

The first line has two integers `n` and `m`.

Each of the next `m` lines has three integers `a`, `b` and `toll`: a road between towns `a` and `b`. There can be several roads between the same two towns.

- `2 <= n <= 20000`
- `1 <= m <= 50000`
- `1 <= a, b <= n` and `a` is not equal to `b`
- `1 <= toll <= 1000`

## Output

Print the least total toll, or `-1` if town `n` can't be reached.
""",
        solve=solve_free_road,
        samples=("4 4\n1 2 5\n2 4 6\n1 3 2\n3 4 20\n", "3 1\n1 2 4\n"),
        hidden=hidden_free_road,
        time_limit_ms=3000,
    ),
    Seed(
        slug="festival-plan",
        title="Festival Plan",
        difficulty=Difficulty.HARD,
        tags=("dynamic programming", "binary search"),
        statement="""A music festival has `n` shows. For each one you know when it starts, when it ends, and how much joy it would bring you.

You can only be at one show at a time, and you always stay from the start to the end. You can go from one show straight to another that starts at the moment the first one ends.

What is the most joy you can get in total?

## Input

The first line has one integer `n`.

Each of the next `n` lines has three integers `start`, `end` and `joy`.

- `1 <= n <= 50000`
- `0 <= start < end <= 99999`
- `1 <= joy <= 1000`

## Output

Print the largest possible total joy.
""",
        solve=solve_festival,
        samples=("4\n1 4 30\n3 5 50\n4 7 40\n6 8 10\n", "3\n0 9 10\n1 2 4\n2 8 5\n"),
        hidden=hidden_festival,
        time_limit_ms=3000,
    ),
    Seed(
        slug="class-photo",
        title="Class Photo",
        difficulty=Difficulty.HARD,
        tags=("sorting", "divide and conquer"),
        statement="""For a class photo, `n` students stand in a row. The photographer wants them ordered by height, shortest first. In one step, two students standing next to each other can swap places.

What is the smallest number of steps that puts the row in order? Students of the same height can stand in any order among themselves.

## Input

The first line has one integer `n`.

The second line has `n` integers: the heights, in the order the students are standing now.

- `1 <= n <= 100000`
- Every height is between `1` and `1000000`.

## Output

Print the smallest number of steps. It can be larger than a 32-bit integer can hold.
""",
        solve=solve_photo,
        samples=("5\n3 1 4 1 5\n", "4\n150 150 160 170\n"),
        hidden=hidden_photo,
        time_limit_ms=3000,
    ),
]


def all_tests(seed: Seed) -> Iterator[TestCaseCreate]:
    """Samples, then hidden tests. The fixed random seed makes them the same every time."""
    hidden = seed.hidden(Random(seed.slug))
    for is_sample, inputs in ((True, seed.samples), (False, hidden)):
        for text in inputs:
            yield TestCaseCreate(
                input=text, expected_output=seed.solve(text) + "\n", is_sample=is_sample
            )


def add_seed_problems(db: Session) -> list[str]:
    """Adds the problems that aren't there yet, already published. Returns their titles.
    Running it again leaves existing problems alone, so edits are safe. The one exception:
    missing tags are filled in, for problems loaded before tags existed."""
    existing = {problem.slug: problem for problem in db.scalars(select(Problem))}
    added = []
    for seed in SEEDS:
        if problem := existing.get(seed.slug):
            problem.tags = problem.tags or list(seed.tags)
            continue
        problem = Problem(
            slug=seed.slug,
            title=seed.title,
            statement=seed.statement,
            difficulty=seed.difficulty,
            tags=list(seed.tags),
            time_limit_ms=seed.time_limit_ms,
            memory_limit_mb=seed.memory_limit_mb,
            is_published=True,
        )
        db.add(problem)
        db.flush()  # gives the problem its id
        db.add_all(
            TestCase(problem_id=problem.id, **test.model_dump()) for test in all_tests(seed)
        )
        added.append(seed.title)
    db.commit()
    return added
