#!/usr/bin/env python3
"""Run the FizMatMod API with the offline guard installed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import scripts.offline_guard as guard
guard.install()

import uvicorn
uvicorn.run("api.main:app", host="127.0.0.1", port=8765, log_level="warning")
