"""FastRO POS launcher.

Usage:
    python main.py            # normal start
    python main.py --seed-demo  # start with sample data (for evaluation only)
"""
from __future__ import annotations

import sys

from fastro_pos.app import run_app

if __name__ == "__main__":
    sys.exit(run_app(seed_demo="--seed-demo" in sys.argv))
