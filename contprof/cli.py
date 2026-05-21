from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

from .cleanup import cleanup_storage
from .collector import PerfCollector, require_perf, warn_perf_event_paranoid
from .config import Config
from .flamegraph import generate_flamegraph
from .index import ShardIndex, parse_timestamp


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="contprof")
    parser.add_argument("--config", default="/etc/contprof/config.ini")
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect")
    collect.add_argument("--once", action="store_true")
    collect.add_argument("--duration", type=int)

    query = sub.add_parser("query")
    query.add_argument("--at", required=True)
    query.add_argument("--window-seconds", type=int, default=0)

    flame = sub.add_parser("flamegraph")
    flame.add_argument("--at", required=True)
    flame.add_argument("--output", required=True)
    flame.add_argument("--window-seconds", type=int, default=0)

    sub.add_parser("status")
    sub.add_parser("cleanup")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = _load_config(args.config)
    index = ShardIndex(cfg.index_path)

    if args.command == "collect":
        require_perf(cfg)
        warn_perf_event_paranoid()
        if args.duration is not None:
            cfg = Config(
                storage_dir=cfg.storage_dir,
                shard_duration_seconds=args.duration,
                frequency_hz=cfg.frequency_hz,
                call_graph=cfg.call_graph,
                retention_hours=cfg.retention_hours,
                max_bytes=cfg.max_bytes,
                perf_path=cfg.perf_path,
                stackcollapse_path=cfg.stackcollapse_path,
                flamegraph_path=cfg.flamegraph_path,
                extra_perf_args=cfg.extra_perf_args,
                backoff_seconds=cfg.backoff_seconds,
            )
        collector = PerfCollector(cfg)
        if args.once:
            record = collector.collect_once()
            print(
                f"status={record.status} path={record.path} "
                f"start={record.start_ts.isoformat()} end={record.end_ts.isoformat()}"
            )
            return 0 if record.status == "ok" else 2
        collector.run_forever()
        return 0

    if args.command == "query":
        selected = index.query(
            parse_timestamp(args.at),
            window_seconds=args.window_seconds,
        )
        for item in selected:
            print(
                f"{item.start_ts.isoformat()} {item.end_ts.isoformat()} "
                f"{item.size_bytes} {item.path}"
            )
        return 0 if selected else 1

    if args.command == "flamegraph":
        selected = generate_flamegraph(
            index,
            at=parse_timestamp(args.at),
            output_path=Path(args.output),
            perf_path=cfg.perf_path,
            stackcollapse_path=cfg.stackcollapse_path,
            flamegraph_path=cfg.flamegraph_path,
            window_seconds=args.window_seconds,
        )
        first = selected[0]
        last = selected[-1]
        print(
            f"output={args.output} shards={len(selected)} "
            f"range={first.start_ts.isoformat()}..{last.end_ts.isoformat()}"
        )
        return 0

    if args.command == "status":
        records = index.read_all()
        total = sum(item.size_bytes for item in records)
        latest = max((item.end_ts for item in records), default=None)
        latest_text = latest.isoformat() if latest is not None else "none"
        print(f"storage={cfg.storage_dir} shards={len(records)} bytes={total} latest={latest_text}")
        return 0

    if args.command == "cleanup":
        removed = cleanup_storage(
            index,
            now=datetime.now(timezone.utc),
            retention_hours=cfg.retention_hours,
            max_bytes=cfg.max_bytes,
        )
        print(f"removed={len(removed)}")
        return 0

    return 2


def _load_config(path: str) -> Config:
    if path == "/etc/contprof/config.ini" and not Path(path).exists():
        return Config.load(None)
    return Config.load(path)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
