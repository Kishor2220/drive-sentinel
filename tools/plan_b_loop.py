"""Repeat the focused Camera 2 suite in seeded orders, stopping on the first bad round."""
import argparse
import random
import unittest

MODULES = (
    "tests.test_cabin_tracking", "tests.test_cabin_pose", "tests.test_plan_b",
    "tests.test_demo", "tests.test_plan_b_integration", "tests.test_score_cabin", "tests.test_monitoring_zones",
    "tests.test_lighting.LightingIntegrationTests", "tests.test_physical_acceptance",
)


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", default=3, type=int)
    parser.add_argument("--seed", default=1, type=int)
    args = parser.parse_args(argv)
    if args.rounds < 1:
        parser.error("Provide at least one round.")
    for seed in range(args.seed, args.seed + args.rounds):
        tests = list(cases(unittest.defaultTestLoader.loadTestsFromNames(MODULES)))
        random.Random(seed).shuffle(tests)
        print(f"Camera 2 software checks, seed {seed}", flush=True)
        result = unittest.TextTestRunner().run(unittest.TestSuite(tests))
        if not result.testsRun or not result.wasSuccessful() or result.skipped:
            for test, reason in result.skipped:
                print(f"Skipped {test}: {reason}")
            print(f"Reproduce with python -m tools.plan_b_loop --rounds 1 --seed {seed}")
            return 1
    print("Focused software checks passed. Physical trials and full CI are separate.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
