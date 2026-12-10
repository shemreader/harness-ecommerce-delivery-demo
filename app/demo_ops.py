"""Demo-only maintenance helper for the STO security scenario.

Not routed by the API and never imported by the application. Reads a report file directly
instead of starting a shell, so no external input reaches a command line.
"""

from pathlib import Path

REPORTS_DIR = Path("reports")


def run_report(report_name: str) -> str:
    # Keep only the file name so input cannot leave the reports directory.
    path = REPORTS_DIR / f"{Path(report_name).name}.txt"
    return path.read_text() if path.is_file() else ""
