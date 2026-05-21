from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .index import ShardIndex, ShardRecord


def cleanup_storage(
    index: ShardIndex,
    *,
    now: datetime | None,
    retention_hours: int,
    max_bytes: int,
) -> list[ShardRecord]:
    if now is None:
        now = datetime.now(timezone.utc)

    cutoff = now - timedelta(hours=retention_hours)
    records = sorted(index.read_all(), key=lambda item: item.start_ts)
    kept: list[ShardRecord] = []
    removed: list[ShardRecord] = []

    for item in records:
        if item.end_ts < cutoff:
            _remove_file(item)
            removed.append(item)
        elif item.path.exists():
            current_size = item.path.stat().st_size
            kept.append(
                ShardRecord(
                    start_ts=item.start_ts,
                    end_ts=item.end_ts,
                    path=item.path,
                    size_bytes=current_size,
                    hostname=item.hostname,
                    perf_args=item.perf_args,
                    status=item.status,
                )
            )
        else:
            removed.append(item)

    while sum(item.size_bytes for item in kept) > max_bytes and kept:
        victim = kept.pop(0)
        _remove_file(victim)
        removed.append(victim)

    index.rewrite(kept)
    return removed


def _remove_file(item: ShardRecord) -> None:
    try:
        item.path.unlink(missing_ok=True)
    except OSError:
        pass
