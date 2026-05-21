from datetime import datetime, timedelta, timezone

from contprof.cli import main
from contprof.index import ShardIndex, ShardRecord


def write_config(tmp_path):
    config = tmp_path / "contprof.ini"
    config.write_text(
        f"""
[collector]
storage_dir = {tmp_path}

[retention]
retention_hours = 24
max_bytes = 1048576
""".strip(),
        encoding="utf-8",
    )
    return config


def add_record(tmp_path):
    idx = ShardIndex(tmp_path / "index.jsonl")
    start = datetime(2026, 5, 21, 6, 0, tzinfo=timezone.utc)
    path = tmp_path / "a.perf.data"
    path.write_bytes(b"perf data")
    idx.append(
        ShardRecord(
            start_ts=start,
            end_ts=start + timedelta(seconds=60),
            path=path,
            size_bytes=9,
            hostname="host-a",
            perf_args=["perf"],
            status="ok",
        )
    )


def add_old_record(tmp_path):
    idx = ShardIndex(tmp_path / "index.jsonl")
    start = datetime(2000, 1, 1, 0, 0, tzinfo=timezone.utc)
    path = tmp_path / "old.perf.data"
    path.write_bytes(b"perf data")
    idx.append(
        ShardRecord(
            start_ts=start,
            end_ts=start + timedelta(seconds=60),
            path=path,
            size_bytes=9,
            hostname="host-a",
            perf_args=["perf"],
            status="ok",
        )
    )


def test_cli_query_prints_matching_shard(tmp_path, capsys):
    config = write_config(tmp_path)
    add_record(tmp_path)

    exit_code = main(
        [
            "--config",
            str(config),
            "query",
            "--at",
            "2026-05-21T06:00:30+00:00",
        ]
    )

    assert exit_code == 0
    assert "a.perf.data" in capsys.readouterr().out


def test_cli_status_prints_storage_summary(tmp_path, capsys):
    config = write_config(tmp_path)
    add_record(tmp_path)

    exit_code = main(["--config", str(config), "status"])

    assert exit_code == 0
    out = capsys.readouterr().out
    assert "shards=1" in out
    assert "bytes=9" in out


def test_cli_cleanup_removes_expired_shards(tmp_path, capsys):
    config = tmp_path / "contprof.ini"
    config.write_text(
        f"""
[collector]
storage_dir = {tmp_path}

[retention]
retention_hours = 0
max_bytes = 1048576
""".strip(),
        encoding="utf-8",
    )
    add_old_record(tmp_path)

    exit_code = main(["--config", str(config), "cleanup"])

    assert exit_code == 0
    assert "removed=1" in capsys.readouterr().out
