"""Fast, dependency-free documentation smoke checks used by the example policy."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["README.md", "LICENSE", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "SECURITY.md", "CHANGELOG.md"]


def main() -> int:
    missing = [path for path in REQUIRED if not (ROOT / path).is_file()]
    if missing:
        print("Missing documentation files: " + ", ".join(missing))
        return 1
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    required_sections = ["## Quick start", "## Policy", "## Security posture", "## Contributing"]
    missing_sections = [section for section in required_sections if section not in readme]
    if missing_sections:
        print("README is missing sections: " + ", ".join(missing_sections))
        return 1
    print("Documentation smoke checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
