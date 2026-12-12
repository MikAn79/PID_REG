"""Проверки виртуального стенда Python, запуск из корня репозитория."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from model import DEFAULTS, Plant, calibrate, tune


class Bench(unittest.TestCase):
    def setUp(self):
        self.config = dict(DEFAULTS)
        self.plant = Plant(self.config)

    def advance(self, count=1, **changes):
        self.config.update(changes)
        for _ in range(count):
            row = self.plant.step(self.config)
            self.assertFalse(row["up"] and row["down"])
        return row

    def test_setpoints(self):
        self.assertEqual(self.advance(20)["cv"], 40)
        self.assertTrue(self.advance(sp=50)["up"])
        self.assertFalse(self.advance(sp=5)["up"])
        self.assertTrue(self.advance(100, sp=-50)["cv"] < 40)
        self.assertEqual(self.advance(sp=-316)["sp"], -50)
        for sp in (315, -315):
            self.assertEqual(self.advance(sp=sp)["sp"], sp)

    def test_manual(self):
        self.advance(12, manual=65)
        self.assertEqual(self.advance(manual=None)["cv"], 65)
        self.advance(100, manual=100)
        stopped = self.advance(enabled=False)
        self.assertEqual(stopped["up"] + stopped["down"], 0)
        self.assertFalse(self.advance(enabled=True)["up"])

    def test_limits(self):
        self.advance(30)
        for request, output in [(0, "down"), (100, "up")]:
            end = self.advance(1000, manual=request, pulse=2, positionTol=0)
            self.assertEqual(end["pos"], request)
            self.assertFalse(end[output])

    def test_drive(self):
        for times in [(40., 45., .6, .2), (20., 22., 0., 0.), (37.3, 29.7, .9, .4)]:
            desired = dict(zip(("openTime", "closeTime", "backlash", "coast"), times))
            self.assertEqual(calibrate(dict(self.config, **desired)), desired)

    def test_loop(self):
        for drain in (0, 1):
            measurements = tune(dict(self.config, drain=drain))
            before = measurements["before"]
            after = measurements["after"]
            self.assertLessEqual(after["iae"], before["iae"])
            if not drain:
                self.assertEqual(before["starts"], 37)
                self.assertAlmostEqual(before["final"], -1.86, delta=.02)
                self.assertLess(after["iae"], before["iae"])


if __name__ == "__main__":
    unittest.main()
