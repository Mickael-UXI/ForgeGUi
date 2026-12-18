"""Allow ``python -m forge_studio`` (the form used in Claude Desktop configs)."""

from __future__ import annotations

import sys

from forge_studio.cli import main

if __name__ == "__main__":
    sys.exit(main())
