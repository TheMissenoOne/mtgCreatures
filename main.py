"""Entry point: python main.py [--fixture | --all | --wiki | --selfcheck]. See backend/main.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "backend"))

from main import main  # noqa: E402  (backend/main.py, found via the path above)

if __name__ == "__main__":
    sys.exit(main())
