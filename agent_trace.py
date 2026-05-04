"""Per-agent I/O observability.

For every agent execution this module writes:
  output/<run_name>/trace/<agent_name>/input.txt   — what the agent received
  output/<run_name>/trace/<agent_name>/output.txt  — what the agent returned
  output/<run_name>/trace/<agent_name>/error.txt   — only if an error occurred

Call set_run_dir(path) once per pipeline run (before streaming) so that
every agent's trace lands in the correct run-scoped folder.

This is for debugging/observability only.
No shared state is written between agents via these files.
"""
import json
from pathlib import Path
import config

# Default trace root — overridden per-run via set_run_dir()
_TRACE_DIR: Path = Path(config.OUTPUT_DIR) / "trace"


def set_run_dir(run_dir: str | Path) -> None:
    """Point all subsequent record() calls at <run_dir>/trace/.

    Call this once at the start of each pipeline run, before invoking
    the graph, so that every agent's I/O trace lands in the correct
    run-scoped sub-folder.
    """
    global _TRACE_DIR
    _TRACE_DIR = Path(run_dir) / "trace"


def _dump(obj) -> str:
    """Serialize any value to a readable string."""
    if isinstance(obj, (dict, list)):
        return json.dumps(obj, indent=2, default=str)
    return str(obj)


def record(agent_name: str, input_data, output_data, error: str = "") -> None:
    """Write input/output/error trace files for one agent execution."""
    agent_dir = _TRACE_DIR / agent_name
    agent_dir.mkdir(parents=True, exist_ok=True)

    (agent_dir / "input.txt").write_text(_dump(input_data), encoding="utf-8")
    (agent_dir / "output.txt").write_text(_dump(output_data), encoding="utf-8")

    error_file = agent_dir / "error.txt"
    if error:
        error_file.write_text(error, encoding="utf-8")
    elif error_file.exists():
        error_file.unlink()  # remove stale error file from previous run
