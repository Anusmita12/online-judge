"""Checks the reference solutions of the starter problems against a second solution each:
slower, but so simple that it is easy to see it is right."""

from itertools import combinations, permutations
from random import Random

import pytest
from sqlalchemy import func, select

from app import models
from app.schemas import ProblemCreate
from app.seed_problems import SEEDS, add_seed_problems, all_tests, join

BY_SLUG = {seed.slug: seed for seed in SEEDS}


def numbers(text):
    return list(map(int, text.split()))


def groups(values, size):
    return [tuple(values[i : i + size]) for i in range(0, len(values), size)]


# Each entry: a generator of small random inputs, and the simple solution.


def random_bus(rng):
    lines, on_board = [], 0
    for _ in range(rng.randint(1, 6)):
        off, on = rng.randint(0, on_board), rng.randint(0, 5)
        on_board += on - off
        lines.append((off, on))
    return join(len(lines), *lines)


def simple_bus(text):
    stops = groups(numbers(text)[1:], 2)
    return max(sum(on - off for off, on in stops[: i + 1]) for i in range(len(stops)))


def random_pages(rng):
    n = rng.randint(2, 8)
    return join(n, rng.sample(range(1, n + 1), n - 1) if n > 2 else [rng.randint(1, 2)])


def simple_pages(text):
    n, *pages = numbers(text)
    return next(page for page in range(1, n + 1) if page not in pages)


def random_row(low, high):
    def make(rng):
        n = rng.randint(1, 7)
        return join(n, [rng.randint(low, high) for _ in range(n)])

    return make


def simple_warm(text):
    n, *days = numbers(text)
    return max(
        j - i for i in range(n) for j in range(i + 1, n + 1)
        if all(days[k] < days[k + 1] for k in range(i, j - 1))
    )  # fmt: skip


def random_boxes(rng):
    return join("".join(rng.choice("()[]{}" if rng.random() < 0.5 else "()") for _ in range(rng.randint(1, 8))))


def can_be_finished(row):
    """Remove matching pairs until nothing changes; what is left must be only opening signs."""
    before = None
    while before != row:
        before = row
        for pair in ("()", "[]", "{}"):
            row = row.replace(pair, "")
    return row, not set(row) & set(")]}")


def simple_boxes(text):
    row = text.strip()
    for length in range(1, len(row) + 1):
        if not can_be_finished(row[:length])[1]:
            return length
    return len(row) + 1 if can_be_finished(row)[0] else "OK"


def random_coffee(rng):
    n = rng.randint(1, 7)
    return join((n, rng.randint(1, 20)), [rng.randint(1, 10) for _ in range(n)])


def simple_coffee(text):
    n, budget, *prices = numbers(text)
    return max(j - i for i in range(n + 1) for j in range(i, n + 1) if sum(prices[i:j]) <= budget)


def random_spans(extra):
    def make(rng):
        lines = []
        for _ in range(rng.randint(1, 7)):
            start = rng.randint(0, 8)
            joy = [rng.randint(1, 9)] if extra else []
            lines.append([start, start + rng.randint(1, 5), *joy])
        return join(len(lines), *lines)

    return make


def simple_rooms(text):
    spans = groups(numbers(text)[1:], 2)
    return max(sum(start <= t < end for start, end in spans) for t in range(15))


def simple_festival(text):
    shows = groups(numbers(text)[1:], 3)
    return max(
        sum(show[2] for show in chosen)
        for size in range(len(shows) + 1)
        for chosen in combinations(shows, size)
        if all(a[1] <= b[0] or b[1] <= a[0] for a, b in combinations(chosen, 2))
    )


def random_sea(rng):
    h, w = rng.randint(1, 5), rng.randint(1, 5)
    return join((h, w), *("".join(rng.choice("#.") for _ in range(w)) for _ in range(h)))


def simple_islands(text):
    rows = text.split()[2:]
    island = {(y, x): (y, x) for y, row in enumerate(rows) for x, c in enumerate(row) if c == "#"}
    for _ in island:  # spread the smallest name to neighbours, often enough to reach everyone
        for y, x in island:
            near = [(y, x), (y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)]
            island[y, x] = min(island[p] for p in near if p in island)
    names = list(island.values())
    return f"{len(set(names))} {max((names.count(n) for n in names), default=0)}"


def random_roads(rng):
    n = rng.randint(2, 6)
    roads = [(*rng.sample(range(1, n + 1), 2), rng.randint(1, 9)) for _ in range(rng.randint(1, 8))]
    return join((n, len(roads)), *roads)


def simple_roads(text):
    (n, _), roads = numbers(text)[:2], groups(numbers(text)[2:], 3)
    best = None
    for free in range(len(roads)):  # try the voucher on every road
        # Making a road free altogether is the same: no best route uses a road twice.
        cost = {1: 0}
        for _ in range(n):  # Bellman-Ford
            for index, (a, b, toll) in enumerate(roads):
                price = 0 if index == free else toll
                for x, y in ((a, b), (b, a)):
                    if x in cost and cost[x] + price < cost.get(y, 10**9):
                        cost[y] = cost[x] + price
        if n in cost and (best is None or cost[n] < best):
            best = cost[n]
    return -1 if best is None else best


def simple_photo(text):
    _, *row = numbers(text)
    return sum(a > b for a, b in combinations(row, 2))


CHECKS = {
    "the-busiest-moment": (random_bus, simple_bus),
    "the-missing-page": (random_pages, simple_pages),
    "warm-spell": (random_row(-3, 3), simple_warm),
    "boxes-in-boxes": (random_boxes, simple_boxes),
    "coffee-budget": (random_coffee, simple_coffee),
    "enough-rooms": (random_spans(extra=False), simple_rooms),
    "island-survey": (random_sea, simple_islands),
    "one-free-road": (random_roads, simple_roads),
    "festival-plan": (random_spans(extra=True), simple_festival),
    "class-photo": (random_row(1, 4), simple_photo),
}


def test_every_problem_has_a_check():
    assert set(CHECKS) == set(BY_SLUG)


@pytest.mark.parametrize("slug", CHECKS)
def test_reference_solution_agrees_with_a_simple_one(slug):
    make, simple = CHECKS[slug]
    rng = Random(slug)
    answers = set()
    for _ in range(300):
        text = make(rng)
        answer = BY_SLUG[slug].solve(text)
        assert answer == str(simple(text)), text
        answers.add(answer)
    assert len(answers) > 1  # otherwise this would prove little


def test_class_photo_counts_the_fewest_swaps():
    """Counting pairs is itself a shortcut, so check that against really swapping."""
    for row in set(permutations([1, 2, 2, 3])):
        steps, seen, current = 0, {row}, {row}
        while tuple(sorted(row)) not in current:
            current = {
                (*r[:i], r[i + 1], r[i], *r[i + 2 :]) for r in current for i in range(len(r) - 1)
            } - seen
            seen |= current
            steps += 1
        assert BY_SLUG["class-photo"].solve(join(4, row)) == str(steps)


def test_loading_twice_adds_everything_once(db, client):
    assert len(add_seed_problems(db)) == len(SEEDS)
    assert add_seed_problems(db) == []
    tests = db.scalar(select(func.count()).select_from(models.TestCase))
    assert tests == sum(len(list(all_tests(seed))) for seed in SEEDS)
    listed = client.get("/problems").json()
    assert listed["total"] == len(SEEDS)
    for seed in SEEDS:
        detail = client.get(f"/problems/{seed.slug}").json()
        assert [s["input"] for s in detail["samples"]] == list(seed.samples)


@pytest.mark.parametrize("seed", SEEDS, ids=lambda seed: seed.slug)
def test_problem_follows_the_same_rules_as_the_admin_form(seed):
    ProblemCreate(
        title=seed.title, slug=seed.slug, statement=seed.statement, difficulty=seed.difficulty,
        time_limit_ms=seed.time_limit_ms, memory_limit_mb=seed.memory_limit_mb,
    )  # fmt: skip
