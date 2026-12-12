"""No network tests: all Cosa traffic uses a scripted fake session."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
