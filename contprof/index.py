from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def parse_timestamp(value: str) -> datetime:
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


@dataclass(frozen=True)
class ShardRecord:
    start_ts: datetime
    end_ts: datetime
    path: Path
    size_bytes: int
    hostname: str
    perf_args: list[str]
    status: str

    def to_dict(self) -> dict:
        return {
            "start_ts": self.start_ts.isoformat(),
            "end_ts": self.end_ts.isoformat(),
            "path": str(self.path),
            "size_bytes": self.size_bytes,
            "hostname": self.hostname,
            "perf_args": self.perf_args,
            "status": self.status,
        }

    def to_json_line(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True) + "\n"

    @classmethod
    def from_json_line(cls, line: str) -> "ShardRecord":
        data = json.loads(line)
        return cls(
            start_ts=parse_timestamp(data["start_ts"]),
            end_ts=parse_timestamp(data["end_ts"]),
            path=Path(data["path"]),
            size_bytes=int(data["size_bytes"]),
            hostname=data["hostname"],
            perf_args=list(data["perf_args"]),
            status=data["status"],
        )


class ShardIndex:
    def __init__(self, path: Path):
        self.path = Path(path)

    def append(self, record: ShardRecord) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(record.to_json_line())

    def read_all(self) -> list[ShardRecord]:
        if not self.path.exists():
            return []
        records: list[ShardRecord] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    records.append(ShardRecord.from_json_line(line))
        return records

    def rewrite(self, records: list[ShardRecord]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=str(self.path.parent),
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            for item in records:
                handle.write(item.to_json_line())
        tmp_path.replace(self.path)

    def query(self, at: datetime, window_seconds: int = 0) -> list[ShardRecord]:
        start = at - timedelta(seconds=window_seconds)
        end = at + timedelta(seconds=window_seconds)
        selected = [
            item
            for item in self.read_all()
            if item.status == "ok" and item.start_ts <= end and item.end_ts >= start
        ]
        return sorted(selected, key=lambda item: item.start_ts)
