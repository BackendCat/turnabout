"""Print a proposed review digest from a clean consumer checkout."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ci

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=ci.PROGRAMS)
    args = parser.parse_args()
    ci.dependencies()
    ci.script("erase.py", ci.PROGRAMS[args.app][0])
