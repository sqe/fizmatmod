import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Install the offline guard for every test: any non-loopback connection raises.
import scripts.offline_guard as _guard
_guard.install()
