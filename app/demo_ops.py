"""Demo-only maintenance helper for the STO security scenario.

Not routed by the API and never imported by the application. It exists only so that
source scanning has a deliberate finding to report.
"""

import subprocess


def run_report(report_name: str) -> str:
    # DEMO ONLY: unsafe pattern (shell=True with externally controlled input).
    result = subprocess.run(
        f"cat reports/{report_name}.txt",
        shell=True,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout
