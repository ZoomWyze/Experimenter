"""Run explicit test layers; CPU success never certifies the kernel boundary."""
import argparse
import unittest
from pathlib import Path


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layer", choices=("all", "cpu", "isolation"), default="all")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    tests = list(flatten(unittest.defaultTestLoader.discover(str(root / "tests/unit"))))
    def selected(test):
        isolation = test.id().startswith("test_numerical_isolation.")
        kernel = ".NumericalKernelIsolationTests." in test.id()
        return args.layer == "all" or args.layer == "isolation" and isolation or args.layer == "cpu" and not kernel
    included = [test for test in tests if selected(test)]
    print(f"Test layer={args.layer}, selected={len(included)}, excluded={len(tests)-len(included)}", flush=True)
    if not included:
        return 2
    return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(included)).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
