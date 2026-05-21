# contprof 测试与可视化验收流程

这份流程用于证明 `contprof` 能经受生产环境考验。验收目标不是只看
“能跑”，而是留下可复核证据：单测结果、真实 `perf.data` 分片、索引、
火焰图 SVG、磁盘清理结果、systemd 保活日志、资源开销数据。

## 1. 准备测试机

建议使用一台非核心生产机或压测机，内核和业务机保持一致。

```bash
uname -a
python3 --version
perf --version
systemctl --version
cat /proc/sys/kernel/perf_event_paranoid
```

验收标准：
- Python 3.9+ 可用。
- `perf` 可用。
- 以 root 运行，或 `perf_event_paranoid <= 1`。
- FlameGraph 脚本可用：`stackcollapse-perf.pl`、`flamegraph.pl`。

## 2. 单元测试

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[test]"
python -m pytest -q
```

覆盖点：
- 默认配置是否保持低开销：99 Hz、60 秒分片、frame pointer。
- 索引 JSONL 是否可读写、按时间点命中。
- `--window-seconds` 是否能选中相邻分片。
- 清理逻辑是否同时按时间和磁盘上限删除旧分片。
- collector 是否生成正确的 `perf record` 命令。
- flamegraph pipeline 是否按预期拼装。
- CLI 的 `query`、`status`、`cleanup` 是否可用。

验收标准：`pytest` 全部通过。

## 3. 本机短采样冒烟

安装前先在源码目录做一次短采样。

```bash
sudo ./bin/contprof --config packaging/contprof.example.ini collect --once --duration 5
./bin/contprof --config packaging/contprof.example.ini status
./bin/contprof --config packaging/contprof.example.ini query --at "$(date --iso-8601=seconds)"
ls -lh /var/lib/contprof
tail -n 3 /var/lib/contprof/index.jsonl
```

验收标准：
- `/var/lib/contprof` 出现 `.perf.data` 文件。
- `index.jsonl` 有 `start_ts`、`end_ts`、`path`、`size_bytes`、`hostname`、
  `perf_args`、`status=ok`。
- `query` 能按当前时间命中分片。

## 4. 火焰图可视化

```bash
TS="$(date --iso-8601=seconds)"
sudo ./bin/contprof --config packaging/contprof.example.ini collect --once --duration 10
./bin/contprof --config packaging/contprof.example.ini flamegraph \
  --at "$TS" \
  --window-seconds 30 \
  --output /tmp/contprof-cpu.svg
ls -lh /tmp/contprof-cpu.svg
```

打开 `/tmp/contprof-cpu.svg`，检查：
- SVG 非空。
- 顶部有宽栈，能看到进程、函数或内核符号。
- 宽度最大的栈能对应当前压测负载。

若符号缺失：
- 检查业务二进制是否保留 frame pointer。
- 安装 debuginfo 或内核符号包。
- 只在临时诊断时考虑切换 DWARF，不能作为默认 7x24 配置。

## 5. systemd 保活验收

```bash
sudo ./scripts/install.sh
sudo systemctl enable --now contprof
sudo systemctl status contprof --no-pager
sudo journalctl -u contprof -n 50 --no-pager
sleep 130
sudo systemctl status contprof --no-pager
ls -lh /var/lib/contprof/*.perf.data | tail
```

故障恢复测试：

```bash
PID="$(systemctl show -p MainPID --value contprof)"
sudo kill -9 "$PID"
sleep 10
sudo systemctl status contprof --no-pager
sudo journalctl -u contprof -n 30 --no-pager
```

验收标准：
- `Active: active (running)`。
- kill 后 systemd 自动拉起。
- journal 中持续出现 `level=info msg=shard_collected status=ok`。
- 分片按配置持续产生。

## 6. 磁盘轮转验收

创建短保留配置验证清理，不要直接在正式配置上压极限。

```bash
sudo cp /etc/contprof/config.ini /tmp/contprof-retention.ini
sudo sed -i 's/shard_duration_seconds = .*/shard_duration_seconds = 5/' /tmp/contprof-retention.ini
sudo sed -i 's/retention_hours = .*/retention_hours = 1/' /tmp/contprof-retention.ini
sudo sed -i 's/max_bytes = .*/max_bytes = 10485760/' /tmp/contprof-retention.ini

sudo ./bin/contprof --config /tmp/contprof-retention.ini cleanup
du -sh /var/lib/contprof
./bin/contprof --config /tmp/contprof-retention.ini status
```

验收标准：
- `status` 中总 bytes 不超过配置上限。
- 最旧分片先被删除。
- `index.jsonl` 不再引用已删除文件。

## 7. 低开销压测验收

采样前记录基线：

```bash
pidstat -durh 1 60 > /tmp/baseline.pidstat
iostat -xz 1 60 > /tmp/baseline.iostat
```

启动 `contprof` 后记录：

```bash
sudo systemctl start contprof
pidstat -durh 1 300 > /tmp/contprof.pidstat
iostat -xz 1 300 > /tmp/contprof.iostat
ps -o pid,ppid,comm,%cpu,%mem,rss,vsz -C python3 -C perf
du -sh /var/lib/contprof
```

验收建议：
- `contprof` Python 进程常态 CPU 接近 0。
- `perf record` 开销在业务可接受范围内，通常应低于 1% CPU。
- IO 写入平稳，无明显队列堆积。
- RSS 稳定，无持续增长。
- 业务压测吞吐和 P99 延迟无不可接受劣化。

## 8. 事故回放演示

构造一个 CPU 热点：

```bash
python3 - <<'PY'
import time
end = time.time() + 120
while time.time() < end:
    sum(i * i for i in range(20000))
PY
```

记录热点发生时间：

```bash
HOT_TS="$(date --iso-8601=seconds)"
sleep 70
contprof query --at "$HOT_TS" --window-seconds 60
contprof flamegraph --at "$HOT_TS" --window-seconds 60 --output /tmp/incident.svg
```

验收标准：
- `query` 能找到热点时间附近分片。
- `/tmp/incident.svg` 中能看到 Python 计算热点或对应业务热点。
- 这证明“出问题后指定时间点回放 CPU 采样”的黑匣子能力。

## 9. 验收证据包

每次生产前演练保留以下文件：

```bash
mkdir -p /tmp/contprof-evidence
cp /etc/contprof/config.ini /tmp/contprof-evidence/
cp /tmp/contprof-cpu.svg /tmp/contprof-evidence/ 2>/dev/null || true
cp /tmp/incident.svg /tmp/contprof-evidence/ 2>/dev/null || true
cp /tmp/*.pidstat /tmp/contprof-evidence/ 2>/dev/null || true
cp /tmp/*.iostat /tmp/contprof-evidence/ 2>/dev/null || true
systemctl status contprof --no-pager > /tmp/contprof-evidence/systemd-status.txt
journalctl -u contprof -n 200 --no-pager > /tmp/contprof-evidence/journal.txt
contprof status > /tmp/contprof-evidence/contprof-status.txt
tail -n 20 /var/lib/contprof/index.jsonl > /tmp/contprof-evidence/index-tail.jsonl
du -sh /var/lib/contprof > /tmp/contprof-evidence/storage.txt
tar czf /tmp/contprof-evidence.tgz -C /tmp contprof-evidence
```

最终准入条件：
- 单元测试通过。
- 短采样能生成 `perf.data`。
- 指定时间点能查询历史分片。
- 能生成非空 SVG 火焰图。
- systemd kill 后能自动恢复。
- retention 能控制磁盘。
- 采集开销、IO、内存满足业务阈值。
- 证据包可复核。
