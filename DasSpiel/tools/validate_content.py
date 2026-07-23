"""Content validation CLI entry-point.

Spec: GameOC-MVP-Phase-NEW-1.md §13.3

Usage:
    python -m DasSpiel.tools.validate_content

Returns exit code 0 when all currently registered content passes the static
validator, non-zero when any error is found. MUST NOT modify content files,
MUST NOT consume game RNG, MUST NOT touch save files or emit events.

The real validator lands in Batch 8. Until then this entry-point exists so
the acceptance script and CI can call it from day one; with no content
errors it reports success.
"""
from __future__ import annotations

import sys


def main() -> int:
    # Imported lazily so that simply invoking --help does not require the
    # full content stack to import cleanly during early Batch 0.
    try:
        from DasSpiel.data.content_validator import validate_all_content
    except ImportError:
        # Batch 0 placeholder: nothing to validate yet.
        print("[validate_content] no validator registered yet (Batch 0 placeholder)")
        return 0

    report = validate_all_content()
    if report.errors:
        for err in report.errors:
            print(f"ERROR  {err}")
        for warn in getattr(report, "warnings", []):
            print(f"WARN   {warn}")
        return 1
    for warn in getattr(report, "warnings", []):
        print(f"WARN   {warn}")
    print(f"[validate_content] OK — {len(getattr(report, 'warnings', []) or [])} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
