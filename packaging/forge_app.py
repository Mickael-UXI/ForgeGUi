"""Entry point of the Forge Studio executable, which has no console."""

import sys

from forge_studio.studio.desktop import main

if __name__ == "__main__":
    sys.exit(main())
