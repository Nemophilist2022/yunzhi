from __future__ import annotations

from configparser import ConfigParser
from dataclasses import dataclass, field
from pathlib import Path
import shlex


DEFAULT_STORAGE_DIR = Path("/var/lib/contprof")
DEFAULT_MAX_BYTES = 20 * 1024 * 1024 * 1024


@dataclass(frozen=True)
class Config:
    storage_dir: Path = DEFAULT_STORAGE_DIR
    shard_duration_seconds: int = 60
    frequency_hz: int = 99
    call_graph: str = "fp"
    retention_hours: int = 24
    max_bytes: int = DEFAULT_MAX_BYTES
    perf_path: str = "perf"
    stackcollapse_path: str = "stackcollapse-perf.pl"
    flamegraph_path: str = "flamegraph.pl"
    extra_perf_args: list[str] = field(default_factory=list)
    backoff_seconds: int = 5

    @property
    def index_path(self) -> Path:
        return self.storage_dir / "index.jsonl"

    @classmethod
    def load(cls, path: str | Path | None) -> "Config":
        if path is None:
            return cls()

        parser = ConfigParser()
        read_files = parser.read(path)
        if not read_files:
            raise FileNotFoundError(f"config file not found: {path}")

        collector = parser["collector"] if parser.has_section("collector") else {}
        retention = parser["retention"] if parser.has_section("retention") else {}
        tools = parser["tools"] if parser.has_section("tools") else {}

        return cls(
            storage_dir=Path(collector.get("storage_dir", str(DEFAULT_STORAGE_DIR))),
            shard_duration_seconds=int(collector.get("shard_duration_seconds", "60")),
            frequency_hz=int(collector.get("frequency_hz", "99")),
            call_graph=collector.get("call_graph", "fp"),
            extra_perf_args=shlex.split(collector.get("extra_perf_args", "")),
            backoff_seconds=int(collector.get("backoff_seconds", "5")),
            retention_hours=int(retention.get("retention_hours", "24")),
            max_bytes=int(retention.get("max_bytes", str(DEFAULT_MAX_BYTES))),
            perf_path=tools.get("perf_path", "perf"),
            stackcollapse_path=tools.get("stackcollapse_path", "stackcollapse-perf.pl"),
            flamegraph_path=tools.get("flamegraph_path", "flamegraph.pl"),
        )
