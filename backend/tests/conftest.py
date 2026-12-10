"""Keep unit tests independent of paid model credentials."""

import os

os.environ.setdefault("AI_PROVIDER", "demo")
