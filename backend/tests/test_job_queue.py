from redis import Redis

from app.config import get_settings

NO_WAIT = 0.05


def contents(queue):
    with Redis.from_url(get_settings().redis_url) as redis:
        return [[int(j) for j in redis.lrange(k, 0, -1)] for k in (queue.pending, queue.processing)]


def test_jobs_come_out_oldest_first(queue):
    for job in (1, 2, 3):
        queue.enqueue(job)
    assert [queue.claim(NO_WAIT) for _ in range(4)] == [1, 2, 3, None]


def test_claimed_job_is_kept_until_finished(queue):
    queue.enqueue(7)
    assert contents(queue) == [[7], []]
    queue.claim(NO_WAIT)
    assert contents(queue) == [[], [7]]  # if the worker dies now, the job isn't lost
    queue.finish(7)
    assert contents(queue) == [[], []]


def test_finishing_one_job_leaves_the_others(queue):
    for job in (1, 11, 2):
        queue.enqueue(job)
        queue.claim(NO_WAIT)
    queue.finish(1)
    assert sorted(contents(queue)[1]) == [2, 11]
