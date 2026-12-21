"""Optional jq-filter transform step for the JSON export screens and
export recipes.

Filters are tenant-supplied programs, so they run in a short-lived child
process instead of inside the web or worker process:

- The child gets an empty environment, so jq's `env` and `$ENV` see
  nothing (inside the parent they would expose APP_SECRET_KEY and the
  database URL).
- It runs in an empty temporary directory, so jq's module search
  (`import` / `include`) finds no files.
- A wall-clock timeout plus CPU-time and memory limits stop runaway
  filters such as `repeat(.)` or `[range(1e9)]`.

The calls block for the length of the child process, so async callers
should run them through asyncio.to_thread.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from typing import Any

# Wall-clock limit for one filter run, in seconds.
JQ_TIMEOUT_SECONDS = 15
# CPU-time limit for the child, in seconds.
JQ_CPU_SECONDS = 10
# Address-space limit for the child, in bytes (applied where the OS
# supports RLIMIT_AS; macOS does not).
JQ_MEMORY_BYTES = 1024 * 1024 * 1024

# Runs in the child: reads {"program": ..., "input": ...} on stdin and
# writes {"ok": [...results]} or {"error": "compile"|"run", "message": ...}.
_CHILD_SCRIPT = r"""
import json, resource, sys
cpu, mem = int(sys.argv[1]), int(sys.argv[2])
resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
try:
    resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
except (ValueError, OSError):
    pass
import jq
request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
try:
    program = jq.compile(request["program"])
except ValueError as exc:
    sys.stdout.buffer.write(json.dumps({"error": "compile", "message": str(exc)}).encode("utf-8"))
    sys.exit(0)
try:
    results = program.input_value(request["input"]).all()
except ValueError as exc:
    sys.stdout.buffer.write(json.dumps({"error": "run", "message": str(exc)}).encode("utf-8"))
    sys.exit(0)
sys.stdout.buffer.write(json.dumps({"ok": results}).encode("utf-8"))
"""


class JqTransformError(ValueError):
    """A filter failed to compile, failed while running, or hit a
    resource limit. The message says which, for the export form."""


def _run_sandboxed(value: Any, filter_program: str) -> list[Any]:
    request = json.dumps({"program": filter_program, "input": value}, default=str)
    with tempfile.TemporaryDirectory(prefix="rain-jq-") as workdir:
        try:
            completed = subprocess.run(
                [sys.executable, "-I", "-c", _CHILD_SCRIPT, str(JQ_CPU_SECONDS), str(JQ_MEMORY_BYTES)],
                input=request.encode("utf-8"),
                capture_output=True,
                env={},
                cwd=workdir,
                timeout=JQ_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise JqTransformError(
                f"jq filter took longer than {JQ_TIMEOUT_SECONDS} seconds and was stopped"
            ) from exc

    if completed.returncode != 0:
        raise JqTransformError("jq filter was stopped after exceeding its CPU or memory limit")
    try:
        reply = json.loads(completed.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise JqTransformError("jq filter produced no usable output") from exc
    if "error" in reply:
        if reply["error"] == "compile":
            raise JqTransformError(f"jq filter did not compile: {reply['message']}")
        raise JqTransformError(f"jq filter failed while running: {reply['message']}")
    return reply["ok"]


def apply_jq_filter_value(value: Any, filter_program: str) -> Any:
    """Runs `filter_program` against `value` as one JSON input document
    and returns the result as a plain Python value.

    A jq program can emit zero, one, or several outputs. One output is
    returned as-is, so a filter that reshapes the whole input returns
    that one document. Zero or several outputs come back as a list."""
    results = _run_sandboxed(value, filter_program)
    return results[0] if len(results) == 1 else results


def apply_jq_filter(rows: list[dict[str, Any]], filter_program: str) -> str:
    """Runs `filter_program` against `rows` and returns indented JSON
    text, the same shape exporter.render_json() produces unfiltered."""
    output = apply_jq_filter_value(rows, filter_program)
    return json.dumps(output, indent=2, default=str)
