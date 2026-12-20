"""Runs every test in the tests folder (same as: python -m unittest discover -s tests -t . -v)."""
import os
import sys
import unittest

if __name__ == "__main__":
    root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(root)
    sys.path.insert(0, root)
    suite = unittest.defaultTestLoader.discover("tests", pattern="test_*.py", top_level_dir=root)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
