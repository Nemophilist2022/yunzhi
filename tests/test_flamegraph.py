from datetime import datetime, timedelta, timezone

from contprof.flamegraph import build_perf_script_command, generate_flamegraph
from contprof.index import ShardIndex, ShardRecord


def add_record(idx, tmp_path):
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


def test_perf_script_command_uses_configured_perf_path(tmp_path):
    assert build_perf_script_command("/usr/bin/perf", tmp_path / "a.perf.data") == [
        "/usr/bin/perf",
        "script",
        "-i",
        str(tmp_path / "a.perf.data"),
    ]


def test_generate_flamegraph_runs_expected_pipeline(tmp_path):
    idx = ShardIndex(tmp_path / "index.jsonl")
    add_record(idx, tmp_path)
    output = tmp_path / "out.svg"
    calls = []

    def runner(commands, destination):
        calls.append((commands, destination))
        destination.write_text("<svg></svg>", encoding="utf-8")

    selected = generate_flamegraph(
        idx,
        at=datetime(2026, 5, 21, 6, 0, 30, tzinfo=timezone.utc),
        output_path=output,
        perf_path="/usr/bin/perf",
        stackcollapse_path="/opt/FlameGraph/stackcollapse-perf.pl",
        flamegraph_path="/opt/FlameGraph/flamegraph.pl",
        pipeline_runner=runner,
    )

    assert output.read_text(encoding="utf-8") == "<svg></svg>"
    assert [item.path.name for item in selected] == ["a.perf.data"]
    assert calls[0][0] == [
        ["/usr/bin/perf", "script", "-i", str(tmp_path / "a.perf.data")],
        ["/opt/FlameGraph/stackcollapse-perf.pl"],
        ["/opt/FlameGraph/flamegraph.pl"],
    ]


def test_generate_flamegraph_includes_all_window_shards(tmp_path):
    idx = ShardIndex(tmp_path / "index.jsonl")
    base = datetime(2026, 5, 21, 6, 0, tzinfo=timezone.utc)
    for offset, name in [(0, "a.perf.data"), (60, "b.perf.data")]:
        path = tmp_path / name
        path.write_bytes(b"perf data")
        idx.append(
            ShardRecord(
                start_ts=base + timedelta(seconds=offset),
                end_ts=base + timedelta(seconds=offset + 60),
                path=path,
                size_bytes=9,
                hostname="host-a",
                perf_args=["perf"],
                status="ok",
            )
        )
    calls = []

    def runner(commands, destination):
        calls.append(commands)
        destination.write_text("<svg></svg>", encoding="utf-8")

    selected = generate_flamegraph(
        idx,
        at=base + timedelta(seconds=59),
        output_path=tmp_path / "out.svg",
        perf_path="perf",
        stackcollapse_path="stackcollapse-perf.pl",
        flamegraph_path="flamegraph.pl",
        window_seconds=2,
        pipeline_runner=runner,
    )

    assert [item.path.name for item in selected] == ["a.perf.data", "b.perf.data"]
    assert calls[0] == [
        ["perf", "script", "-i", str(tmp_path / "a.perf.data")],
        ["perf", "script", "-i", str(tmp_path / "b.perf.data")],
        ["stackcollapse-perf.pl"],
        ["flamegraph.pl"],
    ]
