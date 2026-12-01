import sys
from pathlib import Path

# Also support the pytest console script when launched from an uninstalled checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
