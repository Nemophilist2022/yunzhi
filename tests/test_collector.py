from datetime import datetime, timezone
from pathlib import Path

from contprof.collector import PerfCollector, build_perf_record_command, make_shard_path
from contprof.config import Config


def test_collector_builds_low_overhead_perf_record_command(tmp_path):
    cfg = Config(storage_dir=tmp_path, shard_duration_seconds=60, frequency_hz=99)
    output = tmp_path / "x.tmp"

    command = build_perf_record_command(cfg, output, duration_seconds=60)

    assert command == [
        "perf",
        "record",
        "-a",
        "-F",
        "99",
        "-g",
        "--call-graph",
        "fp",
        "-o",
        str(output),
        "--",
        "sleep",
        "60",
    ]


def test_make_shard_path_uses_utc_timestamp_and_tmp_suffix(tmp_path):
    start = datetime(2026, 5, 21, 6, 0, 1, tzinfo=timezone.utc)

    path = make_shard_path(tmp_path, start, tmp=True)

    assert path == tmp_path / "cpu-20260521T060001Z.perf.data.tmp"


def test_collect_once_records_success_metadata_with_mock_runner(tmp_path):
    cfg = Config(storage_dir=tmp_path, shard_duration_seconds=5, frequency_hz=49)
    calls = []

    def runner(command):
        calls.append(command)
        Path(command[command.index("-o") + 1]).write_bytes(b"perf data")
        return 0

    collector = PerfCollector(cfg, runner=runner, hostname=lambda: "unit-host")
    record = collector.collect_once(
        start_time=datetime(2026, 5, 21, 6, 0, tzinfo=timezone.utc)
    )

    assert record.status == "ok"
    assert record.hostname == "unit-host"
    assert record.path.name == "cpu-20260521T060000Z.perf.data"
    assert record.path.exists()
    assert calls[0][:4] == ["perf", "record", "-a", "-F"]
