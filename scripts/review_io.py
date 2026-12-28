"""Shared command-line output for Blender review scripts. Library calls return plain data."""
import json
from pathlib import Path
import tempfile


def save_report(report, path, tag, summary, issues=()):
    """Keep full fidelity on disk, with short console output. --out - selects raw JSON."""
    data = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2)
    if str(path) == "-":
        print(data)
        return
    if path is None:
        out = tempfile.NamedTemporaryFile(prefix=f"blender-{tag}-", suffix=".json",
                                         mode="w", encoding="utf-8", delete=False)
    else:
        out = Path(path).open("x", encoding="utf-8")
    with out:
        out.write(data + "\n")
    print(f"{summary}  |  {Path(out.name).resolve()}")
    rows = list(issues)
    for row in rows[:5]:
        print(" ", row)
    if len(rows) > 5:
        print(f"  {len(rows)-5} more entries in the report")
