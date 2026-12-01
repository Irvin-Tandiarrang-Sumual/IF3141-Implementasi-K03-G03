#!/usr/bin/env python3

import argparse
import os
import sys
import time
import unittest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, '..'))
STUBS_DIR = os.path.join(REPO_DIR, 'stubs')
ADDONS_DIR = os.path.join(REPO_DIR, 'custom_addons')
TESTS_DIR = os.path.join(ADDONS_DIR, 'brocode_barbershop', 'tests')

for p in (STUBS_DIR, ADDONS_DIR, REPO_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)


def run_test_directory(target_dir: str, title: str) -> tuple[bool, int, float]:
    print("\n" + "=" * 70)
    print(f" RUNNING {title.upper()}")
    print("=" * 70)
    start_time = time.time()

    loader = unittest.TestLoader()
    suite = loader.discover(target_dir, pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    elapsed = time.time() - start_time
    print("-" * 70)
    print(f"Executed: {result.testsRun} tests in {elapsed:.3f}s | Failures: {len(result.failures)} | Errors: {len(result.errors)}")
    return result.wasSuccessful(), result.testsRun, elapsed


def main():
    parser = argparse.ArgumentParser(description="Brocode Barbershop Authentic Test Suite Runner")
    parser.add_argument(
        "--suite",
        choices=["all", "unit", "integration", "e2e"],
        default="all",
        help="Specify which test tier to execute (default: all)",
    )
    args = parser.parse_args()

    results = {}
    total_tests = 0
    total_time = 0.0

    if args.suite in ("all", "unit"):
        unit_dir = os.path.join(TESTS_DIR, "unit")
        passed, count, elapsed = run_test_directory(unit_dir, "Unit Tests (Domain & Invariants)")
        results["Unit Tests"] = (passed, count)
        total_tests += count
        total_time += elapsed

    if args.suite in ("all", "integration"):
        int_dir = os.path.join(TESTS_DIR, "integration")
        passed, count, elapsed = run_test_directory(int_dir, "Integration Tests (Cross-Model Workflows)")
        results["Integration Tests"] = (passed, count)
        total_tests += count
        total_time += elapsed

    if args.suite in ("all", "e2e"):
        e2e_dir = os.path.join(TESTS_DIR, "e2e")
        passed, count, elapsed = run_test_directory(e2e_dir, "End-to-End (E2E) Tests (Operational Lifecycles)")
        results["End-to-End (E2E) Tests"] = (passed, count)
        total_tests += count
        total_time += elapsed

    print("\n" + "=" * 70)
    print(" EXECUTIVE TEST SUITE SUMMARY")
    print("=" * 70)
    print(f"{'Test Tier':<35} | {'Count':<8} | {'Status':<15}")
    print("-" * 65)
    all_ok = True
    for tier, (passed, count) in results.items():
        status_str = "SUCCESS [OK]" if passed else "FAILED [ERR]"
        print(f"{tier:<35} | {count:<8} | {status_str:<15}")
        if not passed:
            all_ok = False
    print("-" * 65)
    print(f"Total Meaningful Tests Executed: {total_tests} in {total_time:.3f}s")
    print("=" * 70)

    if not all_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
