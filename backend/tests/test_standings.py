"""The ranking rules on their own: no database."""

from datetime import UTC, datetime, timedelta

from app.standings import Attempt, compute_standings

START = datetime(2026, 1, 1, 12, tzinfo=UTC)
ADA, BOB, CYD = 1, 2, 3
NAMES = {ADA: "ada", BOB: "Bob", CYD: "cyd"}
P, Q = 10, 20


def standings(*attempts, names=NAMES):
    """Each attempt is (user, problem, minutes after the start, verdict)."""
    ordered = [
        Attempt(user, problem, START + timedelta(minutes=minute), verdict)
        for user, problem, minute, verdict in attempts
    ]
    return compute_standings(START, names, ordered)


def summary(rows):
    return [(r.rank, r.username, r.solved, r.penalty) for r in rows]


def test_more_solved_beats_lower_penalty():
    rows = standings(
        (ADA, P, 5, "accepted"), (BOB, P, 100, "accepted"), (BOB, Q, 110, "accepted")
    )
    assert summary(rows)[:2] == [(1, "Bob", 2, 210), (2, "ada", 1, 5)]


def test_penalty_breaks_ties():
    rows = standings((ADA, P, 30, "accepted"), (BOB, P, 29, "accepted"))
    assert summary(rows)[:2] == [(1, "Bob", 1, 29), (2, "ada", 1, 30)]


def test_wrong_tries_cost_20_minutes_only_once_solved():
    tries = [(ADA, P, 1, "wrong_answer"), (ADA, P, 2, "time_limit_exceeded")]
    [row] = standings(*tries, names={ADA: "ada"})
    assert (row.solved, row.penalty, row.cells[P].wrong_tries) == (0, 0, 2)
    [row] = standings(*tries, (ADA, P, 10, "accepted"), names={ADA: "ada"})
    assert (row.solved, row.penalty) == (1, 10 + 2 * 20)


def test_compilation_and_judge_errors_are_free():
    [row] = standings(
        (ADA, P, 1, "compilation_error"),
        (ADA, P, 2, "internal_error"),
        (ADA, P, 10, "accepted"),
        names={ADA: "ada"},
    )
    assert row.penalty == 10


def test_nothing_changes_after_solving():
    [row] = standings(
        (ADA, P, 10, "accepted"),
        (ADA, P, 11, "wrong_answer"),
        (ADA, P, 12, "accepted"),
        (ADA, P, 13, None),
        names={ADA: "ada"},
    )
    assert (row.solved, row.penalty, row.cells[P].pending) == (1, 10, 0)


def test_verdicts_arriving_out_of_order_give_the_same_final_result():
    # The second submission is judged first...
    [early] = standings((ADA, P, 5, None), (ADA, P, 9, "accepted"), names={ADA: "ada"})
    assert (early.penalty, early.cells[P].pending) == (9, 1)
    # ...and then the first one turns out to be accepted, or wrong.
    [row] = standings((ADA, P, 5, "accepted"), (ADA, P, 9, "accepted"), names={ADA: "ada"})
    assert row.penalty == 5
    [row] = standings((ADA, P, 5, "wrong_answer"), (ADA, P, 9, "accepted"), names={ADA: "ada"})
    assert row.penalty == 29


def test_ties_share_a_rank_and_the_next_rank_is_skipped():
    rows = standings((BOB, P, 7, "accepted"), (ADA, P, 7, "accepted"), (CYD, P, 8, "accepted"))
    assert summary(rows) == [(1, "ada", 1, 7), (1, "Bob", 1, 7), (3, "cyd", 1, 8)]


def test_everyone_who_joined_is_listed():
    assert summary(standings()) == [(1, "ada", 0, 0), (1, "Bob", 0, 0), (1, "cyd", 0, 0)]


def test_part_minutes_are_rounded_down():
    attempt = Attempt(ADA, P, START + timedelta(minutes=3, seconds=59), "accepted")
    [row] = compute_standings(START, {ADA: "ada"}, [attempt])
    assert row.penalty == 3
