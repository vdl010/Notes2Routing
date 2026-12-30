import unittest

from notes2routing.parse import alias_pattern, parse_note

ALIASES = {"SAW": alias_pattern(["saw", "cut"]), "DRAW": alias_pattern(["draw"])}


def only_step(line):
    steps, problems = parse_note(line, ALIASES)
    assert not problems, problems
    (step,) = steps
    return step


class ParseTest(unittest.TestCase):
    def test_time_formats(self):
        cases = {
            "saw setup 10 min, 30 s/pc": (10, 0.5),
            "saw 10 min setup 30 s/pc": (10, 0.5),
            "saw: 1h setup / 90 sec per piece": (60, 1.5),
            "draw 1,5 min pro Stk. 20min setup": (20, 1.5),
            "draw rüsten 5 min, 2 mins / Stück": (5, 2),
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                step = only_step(line)
                self.assertEqual((step.setup_min, step.run_min), expected)

    def test_missing_times_stay_empty(self):
        step = only_step("cut it, time ??")
        self.assertEqual((step.setup_min, step.run_min), (None, None))

    def test_chatter_is_ignored(self):
        self.assertEqual(parse_note("22er hart\n\nold file", ALIASES), ([], []))

    def test_unclear_lines_are_reported(self):
        steps, problems = parse_note("polish 1 min/pc\ndraw then saw 1 min/pc", ALIASES)
        self.assertEqual(steps, [])
        self.assertIn("line 1: unknown machine", problems[0])
        self.assertIn("line 2: two machines", problems[1])


if __name__ == "__main__":
    unittest.main()
