from __future__ import annotations

from datetime import datetime
from pathlib import Path
import subprocess
from tempfile import TemporaryFile

from .index import ShardIndex, ShardRecord


def build_perf_script_command(perf_path: str, shard_path: Path) -> list[str]:
    return [perf_path, "script", "-i", str(shard_path)]


def default_pipeline_runner(commands: list[list[str]], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    script_commands = commands[:-2]
    collapse_command = commands[-2]
    flamegraph_command = commands[-1]

    with TemporaryFile() as script_output:
        script_return_codes = []
        for command in script_commands:
            proc = subprocess.run(command, stdout=script_output, check=False)
            script_return_codes.append(proc.returncode)
        script_output.seek(0)
        collapse = subprocess.Popen(
            collapse_command,
            stdin=script_output,
            stdout=subprocess.PIPE,
        )
        with destination.open("wb") as handle:
            flame = subprocess.Popen(
                flamegraph_command,
                stdin=collapse.stdout,
                stdout=handle,
            )
            if collapse.stdout is not None:
                collapse.stdout.close()
            return_codes = script_return_codes + [collapse.wait(), flame.wait()]
    if any(code != 0 for code in return_codes):
        raise RuntimeError(f"flamegraph pipeline failed: return_codes={return_codes}")


def generate_flamegraph(
    index: ShardIndex,
    *,
    at: datetime,
    output_path: Path,
    perf_path: str,
    stackcollapse_path: str,
    flamegraph_path: str,
    window_seconds: int = 0,
    pipeline_runner=default_pipeline_runner,
) -> list[ShardRecord]:
    selected = index.query(at, window_seconds=window_seconds)
    if not selected:
        raise LookupError(f"no profiling shard covers {at.isoformat()}")

    commands = [
        *(build_perf_script_command(perf_path, shard.path) for shard in selected),
        [stackcollapse_path],
        [flamegraph_path],
    ]
    pipeline_runner(commands, output_path)
    return selected
