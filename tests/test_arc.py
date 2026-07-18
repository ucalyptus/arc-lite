"""Tests for arc-lite — run via `python -m tests.test_arc` or `python tests/test_arc.py`."""

import sys
import os

# ensure the project root is on sys.path so `import arc` resolves
_this_dir = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(_this_dir)
if _root not in sys.path:
    sys.path.insert(0, _root)


def test_imports():
    """Test 1: modules import successfully."""
    import arc.pmc  # noqa: F401
    import arc.av   # noqa: F401
    print("  ✓ arc.pmc and arc.av imported")


def test_pmc_demo():
    """Test 2: arc.pmc.demo() runs without error."""
    import arc.pmc
    arc.pmc.demo()
    print("  ✓ arc.pmc.demo() passed")


def test_av_demo():
    """Test 3: arc.av.demo() runs without error."""
    import arc.av
    arc.av.demo()
    print("  ✓ arc.av.demo() passed")


if __name__ == "__main__":
    test_imports()
    test_pmc_demo()
    test_av_demo()
    print("PASS")
