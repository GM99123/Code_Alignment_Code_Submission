"""Portable benchmark manifest loader. Resolves paths relative to the manifest file."""
from __future__ import annotations
import json
from pathlib import Path

def load_manifest(manifest_path: Path) -> list[dict]:
    manifest_path = Path(manifest_path).resolve()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("The benchmark manifest must contain a list of cases")
    for case in data:
        workspace = Path(case["workspace"])
        # Old records used host-specific absolute paths; forbid them in portable submissions.
        if workspace.is_absolute():
            raise ValueError(f"Non-portable absolute workspace path for {case.get('case_id')}")
        resolved = (manifest_path.parent / workspace).resolve()
        if manifest_path.parent not in resolved.parents:
            raise ValueError("Workspace path escapes the manifest directory")
        if not resolved.is_dir():
            raise FileNotFoundError(f"Workspace missing: {resolved}")
        case["workspace"] = str(resolved)
    return data
