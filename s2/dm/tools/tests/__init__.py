"""Make sibling fixtures importable under python -m unittest as when run directly."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
