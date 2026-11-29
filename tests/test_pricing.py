"""Pricing models stay at least as good as when they were fitted.  python tests/test_pricing.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
import pricing  # noqa: E402

spell, cr = pricing.main()
assert spell["cv_within_1"] >= 0.50, spell["cv_within_1"]
assert cr["cv_within_1"] >= 0.72, cr["cv_within_1"]
print("OK: spell level %.0f%%, creature CR %.0f%% held-out within 1" % (100 * spell["cv_within_1"], 100 * cr["cv_within_1"]))
