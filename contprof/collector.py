from __future__ import annotations

from datetime import datetime, timedelta, timezone
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

from .cleanup import cleanup_storage
from .config import Config
from .index import ShardIndex, ShardRecord

Runner = Callable[[list[str]], int]


def log(level: str, message: str, **fields: object) -> None:
    items = [f"level={level}", f"msg={message}"]
    items.extend(f"{key}={value}" for key, value in fields.items())
    print(" ".join(items), flush=True)


def build_perf_record_command(
    cfg: Config,
    output_path: Path,
    *,
    duration_seconds: int | None = None,
) -> list[str]:
    duration = duration_seconds or cfg.shard_duration_seconds
    command = [
        cfg.perf_path,
        "record",
        "-a",
        "-F",
        str(cfg.frequency_hz),
        "-g",
        "--call-graph",
        cfg.call_graph,
        "-o",
        str(output_path),
    ]
    command.extend(cfg.extra_perf_args)
    command.extend(["--", "sleep", str(duration)])
    return command


def make_shard_path(storage_dir: Path, start_time: datetime, *, tmp: bool) -> Path:
    utc = start_time.astimezone(timezone.utc)
    suffix = ".perf.data.tmp" if tmp else ".perf.data"
    return storage_dir / f"cpu-{utc.strftime('%Y%m%dT%H%M%SZ')}{suffix}"


def default_runner(command: list[str]) -> int:
    return subprocess.run(command, check=False).returncode


class PerfCollector:
    def __init__(
        self,
        cfg: Config,
        *,
        runner: Runner = default_runner,
        hostname: Callable[[], str] = socket.gethostname,
    ):
        self.cfg = cfg
        self.runner = runner
        self.hostname = hostname
        self.index = ShardIndex(cfg.index_path)

    def collect_once(self, *, start_time: datetime | None = None) -> ShardRecord:
        self.cfg.storage_dir.mkdir(parents=True, exist_ok=True)
        if start_time is None:
            start_time = datetime.now(timezone.utc)
        tmp_path = make_shard_path(self.cfg.storage_dir, start_time, tmp=True)
        final_path = make_shard_path(self.cfg.storage_dir, start_time, tmp=False)
        command = build_perf_record_command(self.cfg, tmp_path)
        exit_code = self.runner(command)
        end_time = datetime.now(timezone.utc)
        status = "ok" if exit_code == 0 and tmp_path.exists() else f"failed:{exit_code}"

        if status == "ok":
            tmp_path.replace(final_path)
            size = final_path.stat().st_size
            path = final_path
        else:
            size = tmp_path.stat().st_size if tmp_path.exists() else 0
            path = tmp_path

        record = ShardRecord(
            start_ts=start_time,
            end_ts=end_time,
            path=path,
            size_bytes=size,
            hostname=self.hostname(),
            perf_args=command,
            status=status,
        )
        self.index.append(record)
        if status == "ok":
            cleanup_storage(
                self.index,
                now=end_time,
                retention_hours=self.cfg.retention_hours,
                max_bytes=self.cfg.max_bytes,
            )
        return record

    def run_forever(self) -> None:
        self.cfg.storage_dir.mkdir(parents=True, exist_ok=True)
        cleanup_storage(
            self.index,
            now=datetime.now(timezone.utc),
            retention_hours=self.cfg.retention_hours,
            max_bytes=self.cfg.max_bytes,
        )
        while True:
            try:
                record = self.collect_once()
                log("info", "shard_collected", path=record.path, status=record.status)
                if record.status != "ok":
                    time.sleep(self.cfg.backoff_seconds)
            except KeyboardInterrupt:
                raise
            except Exception as exc:
                log("error", "collector_error", error=exc)
                time.sleep(self.cfg.backoff_seconds)


def require_perf(cfg: Config) -> None:
    if shutil.which(cfg.perf_path) is None and not Path(cfg.perf_path).exists():
        raise SystemExit(f"perf not found: {cfg.perf_path}")


def warn_perf_event_paranoid() -> None:
    path = Path("/proc/sys/kernel/perf_event_paranoid")
    if not path.exists():
        return
    try:
        value = int(path.read_text(encoding="utf-8").strip())
    except ValueError:
        return
    if value > 1:
        print(
            f"warning: kernel.perf_event_paranoid={value} may block system-wide perf sampling",
            file=sys.stderr,
        )
