# contprof

`contprof` is a small production-oriented Linux CPU profiling black box. It keeps
`perf record` running in low-overhead time slices, stores historical `perf.data`
files with an index, rotates old data, and generates flame graphs for a given
incident timestamp.

## Defaults

- System-wide CPU samples: `perf record -a -F 99 -g --call-graph fp`
- Shard duration: 60 seconds
- Retention: 24 hours and 20 GiB, whichever limit is hit first
- Storage: `/var/lib/contprof`
- Config: `/etc/contprof/config.ini`
- Service manager: systemd

## Install

```bash
sudo ./scripts/install.sh
sudo systemctl enable --now contprof
sudo systemctl status contprof
```

Install Brendan Gregg's FlameGraph scripts and set absolute paths in
`/etc/contprof/config.ini` if they are not in `PATH`.

## Operate

```bash
contprof status
contprof query --at "2026-05-21T14:30:00+08:00"
contprof flamegraph --at "2026-05-21T14:30:00+08:00" --output /tmp/cpu.svg
contprof cleanup
```

For a short manual collection test:

```bash
sudo contprof collect --once --duration 5
```

If system-wide sampling is blocked, check:

```bash
cat /proc/sys/kernel/perf_event_paranoid
```

Values above `1` may require root or a lower paranoid setting.

## Production validation

Use [docs/testing-visualization.md](docs/testing-visualization.md) for the full
test and visualization flow: unit tests, short sampling, flame graph generation,
systemd restart validation, retention checks, overhead measurement, incident
replay, and an evidence bundle for production review.
