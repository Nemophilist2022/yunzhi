from pathlib import Path

from contprof.config import Config


def test_config_defaults_are_production_safe():
    cfg = Config.load(None)

    assert cfg.storage_dir.as_posix() == "/var/lib/contprof"
    assert cfg.index_path.as_posix() == "/var/lib/contprof/index.jsonl"
    assert cfg.shard_duration_seconds == 60
    assert cfg.frequency_hz == 99
    assert cfg.call_graph == "fp"
    assert cfg.retention_hours == 24
    assert cfg.max_bytes == 20 * 1024 * 1024 * 1024
    assert cfg.perf_path == "perf"
    assert cfg.stackcollapse_path == "stackcollapse-perf.pl"
    assert cfg.flamegraph_path == "flamegraph.pl"


def test_config_file_overrides_defaults(tmp_path):
    config_path = tmp_path / "contprof.ini"
    config_path.write_text(
        """
[collector]
storage_dir = /tmp/profiles
shard_duration_seconds = 15
frequency_hz = 49
call_graph = dwarf
extra_perf_args = --all-user

[retention]
retention_hours = 2
max_bytes = 1048576

[tools]
perf_path = /usr/bin/perf
stackcollapse_path = /opt/FlameGraph/stackcollapse-perf.pl
flamegraph_path = /opt/FlameGraph/flamegraph.pl
""".strip(),
        encoding="utf-8",
    )

    cfg = Config.load(config_path)

    assert cfg.storage_dir == Path("/tmp/profiles")
    assert cfg.index_path == Path("/tmp/profiles/index.jsonl")
    assert cfg.shard_duration_seconds == 15
    assert cfg.frequency_hz == 49
    assert cfg.call_graph == "dwarf"
    assert cfg.extra_perf_args == ["--all-user"]
    assert cfg.retention_hours == 2
    assert cfg.max_bytes == 1048576
    assert cfg.perf_path == "/usr/bin/perf"
    assert cfg.stackcollapse_path == "/opt/FlameGraph/stackcollapse-perf.pl"
    assert cfg.flamegraph_path == "/opt/FlameGraph/flamegraph.pl"
