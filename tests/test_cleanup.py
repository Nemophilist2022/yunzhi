from datetime import datetime, timedelta, timezone

from contprof.cleanup import cleanup_storage
from contprof.index import ShardIndex, ShardRecord


def make_shard(tmp_path, name, start, size):
    path = tmp_path / name
    path.write_bytes(b"x" * size)
    return ShardRecord(
        start_ts=start,
        end_ts=start + timedelta(seconds=60),
        path=path,
        size_bytes=size,
        hostname="host-a",
        perf_args=["perf"],
        status="ok",
    )


def test_cleanup_removes_shards_older_than_retention(tmp_path):
    now = datetime(2026, 5, 21, 12, 0, tzinfo=timezone.utc)
    idx = ShardIndex(tmp_path / "index.jsonl")
    old = make_shard(tmp_path, "old.perf.data", now - timedelta(hours=3), 10)
    fresh = make_shard(tmp_path, "fresh.perf.data", now - timedelta(minutes=30), 10)
    idx.append(old)
    idx.append(fresh)

    removed = cleanup_storage(idx, now=now, retention_hours=1, max_bytes=1000)

    assert [item.path.name for item in removed] == ["old.perf.data"]
    assert not old.path.exists()
    assert fresh.path.exists()
    assert [item.path.name for item in idx.read_all()] == ["fresh.perf.data"]


def test_cleanup_enforces_disk_budget_by_oldest_first(tmp_path):
    now = datetime(2026, 5, 21, 12, 0, tzinfo=timezone.utc)
    idx = ShardIndex(tmp_path / "index.jsonl")
    first = make_shard(tmp_path, "first.perf.data", now - timedelta(minutes=3), 6)
    second = make_shard(tmp_path, "second.perf.data", now - timedelta(minutes=2), 6)
    third = make_shard(tmp_path, "third.perf.data", now - timedelta(minutes=1), 6)
    idx.append(first)
    idx.append(second)
    idx.append(third)

    removed = cleanup_storage(idx, now=now, retention_hours=24, max_bytes=12)

    assert [item.path.name for item in removed] == ["first.perf.data"]
    assert not first.path.exists()
    assert second.path.exists()
    assert third.path.exists()
