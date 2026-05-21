from datetime import datetime, timezone, timedelta
from pathlib import Path

from contprof.index import ShardIndex, ShardRecord, parse_timestamp


def record(start, end, path):
    return ShardRecord(
        start_ts=start,
        end_ts=end,
        path=Path(path),
        size_bytes=123,
        hostname="host-a",
        perf_args=["perf", "record"],
        status="ok",
    )


def test_index_append_read_and_query_exact_time(tmp_path):
    index_path = tmp_path / "index.jsonl"
    idx = ShardIndex(index_path)
    start = datetime(2026, 5, 21, 6, 0, tzinfo=timezone.utc)
    end = start + timedelta(seconds=60)

    idx.append(record(start, end, tmp_path / "a.perf.data"))

    loaded = ShardIndex(index_path).read_all()
    assert len(loaded) == 1
    assert loaded[0].start_ts == start
    assert loaded[0].end_ts == end
    assert loaded[0].path == tmp_path / "a.perf.data"

    selected = ShardIndex(index_path).query(parse_timestamp("2026-05-21T06:00:30+00:00"))
    assert [item.path.name for item in selected] == ["a.perf.data"]


def test_query_window_includes_adjacent_shards(tmp_path):
    idx = ShardIndex(tmp_path / "index.jsonl")
    base = datetime(2026, 5, 21, 6, 0, tzinfo=timezone.utc)
    idx.append(record(base, base + timedelta(seconds=60), tmp_path / "a.perf.data"))
    idx.append(record(base + timedelta(seconds=60), base + timedelta(seconds=120), tmp_path / "b.perf.data"))
    idx.append(record(base + timedelta(seconds=120), base + timedelta(seconds=180), tmp_path / "c.perf.data"))

    selected = idx.query(parse_timestamp("2026-05-21T06:01:05+00:00"), window_seconds=70)

    assert [item.path.name for item in selected] == [
        "a.perf.data",
        "b.perf.data",
        "c.perf.data",
    ]


def test_shard_records_round_trip_iso_timestamps(tmp_path):
    start = datetime(2026, 5, 21, 14, 30, tzinfo=timezone(timedelta(hours=8)))
    item = record(start, start + timedelta(seconds=60), "/var/lib/contprof/x.perf.data")

    restored = ShardRecord.from_json_line(item.to_json_line())

    assert restored.start_ts == start
    assert restored.end_ts == start + timedelta(seconds=60)
    assert restored.path == Path("/var/lib/contprof/x.perf.data")
