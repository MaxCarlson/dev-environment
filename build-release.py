#!/usr/bin/env python3
"""Build the local Termux Lite distribution."""

from tools.release import ROOT, build

if __name__ == "__main__":
    print(build(ROOT / "dist"))
