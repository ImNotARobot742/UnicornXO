import sys
from pathlib import Path

# Ensure the backend package root is on sys.path during tests
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
