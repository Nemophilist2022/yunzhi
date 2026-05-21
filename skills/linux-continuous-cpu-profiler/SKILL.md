---
name: linux-continuous-cpu-profiler
description: Build, debug, extend, or operate production Linux continuous CPU profiling tools around perf, systemd, retention-managed perf.data shards, historical lookup, and flamegraph generation.
---

# Linux Continuous CPU Profiler

Use this skill when working on a 7x24 Linux CPU profiling black box: a low-overhead
`perf record` collector that stores time-sliced `perf.data` files, rotates them,
and generates flame graphs for incident timestamps.

## Workflow

1. Confirm the target is Linux with `systemd`, `perf`, Python 3, and enough
   privilege for system-wide sampling.
2. Inspect `/etc/contprof/config.ini`, `systemctl status contprof`, and
   `/var/lib/contprof/index.jsonl` before changing behavior.
3. Preserve low-overhead defaults unless the user explicitly requests otherwise:
   `perf record -a -F 99 -g --call-graph fp`.
4. Keep collection, indexing, cleanup, and flamegraph generation independently
   testable. Mock subprocess calls in tests; do not require real `perf` in unit tests.
5. Verify retention by both age and total bytes. Cleanup must remove oldest
   shards first and rewrite the index.
6. For flame graphs, query by timestamp, optionally widen with
   `--window-seconds`, then run:
   `perf script -i shard.perf.data | stackcollapse-perf.pl | flamegraph.pl > out.svg`.

## Production Checklist

- Sampling frequency is low enough for 7x24 use; default 99 Hz.
- Call graph mode defaults to frame pointer (`fp`), not DWARF.
- Shards are written as `.tmp` and atomically renamed to `.perf.data`.
- Index rows include `start_ts`, `end_ts`, `path`, `size_bytes`, `hostname`,
  `perf_args`, and `status`.
- Disk retention enforces both time and byte caps.
- systemd has `Restart=always`, conservative IO priority, and writable state paths.
- Collector treats failed shards as recoverable and backs off before retrying.
- Logs go to stdout/stderr for journald; avoid custom unbounded log files.
- Warn when `/proc/sys/kernel/perf_event_paranoid` may block system-wide capture.
- FlameGraph script paths are configured or available in `PATH`.

## Common Commands

```bash
contprof status
contprof query --at "2026-05-21T14:30:00+08:00"
contprof flamegraph --at "2026-05-21T14:30:00+08:00" --output /tmp/cpu.svg
contprof cleanup
sudo contprof collect --once --duration 5
sudo systemctl enable --now contprof
sudo journalctl -u contprof -f
```

## Expected Signals

- `status` prints `storage=... shards=N bytes=N latest=...`.
- `query` prints matching shard time ranges and paths.
- `flamegraph` prints output path, selected shard count, and time range.
- Repeated `failed:<code>` shard statuses usually indicate perf permissions,
  missing kernel symbols, or invalid perf arguments.

Prefer native `perf` plus systemd for v1. Reach for eBPF, per-container
attribution, or DWARF unwinding only when requirements clearly need them and the
extra overhead is accepted.
