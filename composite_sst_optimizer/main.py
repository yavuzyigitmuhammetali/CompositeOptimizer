"""
Composite SST Optimizer - Main Entry Point.

Usage:
    python main.py optimize --panels 20,18,16,14,12 --generations 500
    python main.py quick --plies 16 --type qi
    python main.py validate output.json
"""
import sys
from src.cli.main import main

if __name__ == "__main__":
    sys.exit(main())
