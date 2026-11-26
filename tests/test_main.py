"""Tests for the warning-label selector (main.py).

Covers the gate from the brief (single line, 1-160 characters, valid UTF-8,
no leading/trailing whitespace), determinism across runs, and that the rubric
prefers a strong label-form line over the weak and absurd control lines.
"""

import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import main

WORKDIR = os.path.join(os.path.dirname(__file__), "..")


class TestGate(unittest.TestCase):
    def test_winner_passes_gate(self):
        winner, _scores = main.select_winner()
        self.assertEqual(main.gate_problems(winner["text"]), [])

    def test_winner_is_single_line(self):
        winner, _scores = main.select_winner()
        self.assertNotIn("\n", winner["text"])
        self.assertNotIn("\r", winner["text"])

    def test_winner_length_within_gate(self):
        winner, _scores = main.select_winner()
        self.assertGreaterEqual(len(winner["text"]), 1)
        self.assertLessEqual(len(winner["text"]), main.MAX_CHARS)

    def test_winner_is_valid_utf8(self):
        winner, _scores = main.select_winner()
        winner["text"].encode("utf-8")
        winner["text"].encode("utf-8").decode("utf-8")

    def test_winner_has_no_leading_or_trailing_whitespace(self):
        winner, _scores = main.select_winner()
        self.assertEqual(winner["text"], winner["text"].strip())

    def test_gate_rejects_empty_line(self):
        self.assertIn("empty", main.gate_problems(""))

    def test_gate_rejects_whitespace_only(self):
        self.assertTrue(main.gate_problems("   "))

    def test_gate_rejects_too_long_line(self):
        self.assertTrue(main.gate_problems("x" * 161))

    def test_gate_rejects_multiline_text(self):
        self.assertTrue(main.gate_problems("one line\ntwo lines"))

    def test_gate_rejects_padded_line(self):
        self.assertTrue(main.gate_problems(" WARNING: padded "))

    def test_all_candidates_pass_gate(self):
        for candidate in main.CANDIDATES:
            with self.subTest(candidate=candidate["text"][:40]):
                self.assertEqual(main.gate_problems(candidate["text"]), [])


class TestDeterminism(unittest.TestCase):
    def test_two_runs_are_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            first = os.path.join(tmpdir, "first.txt")
            second = os.path.join(tmpdir, "second.txt")
            main.run(first)
            main.run(second)
            with open(first, "rb") as handle:
                first_bytes = handle.read()
            with open(second, "rb") as handle:
                second_bytes = handle.read()
            self.assertEqual(first_bytes, second_bytes)

    def test_cli_runs_twice_with_identical_stdout(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = dict(os.environ, ENTRY_OUTPUT=os.path.join(tmpdir, "entry.txt"))
            first = subprocess.run(
                [sys.executable, "main.py"], cwd=WORKDIR,
                env=env, capture_output=True, text=True, check=True,
            )
            second = subprocess.run(
                [sys.executable, "main.py"], cwd=WORKDIR,
                env=env, capture_output=True, text=True, check=True,
            )
            self.assertEqual(first.stdout, second.stdout)
            self.assertEqual(first.returncode, 0)

    def test_output_file_holds_exactly_the_winner(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "nested", "entry.txt")
            line = main.run(path)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), line)
            # No trailing newline: the file holds exactly the judged chars.
            with open(path, "rb") as handle:
                self.assertFalse(handle.read().endswith(b"\n"))


class TestRubric(unittest.TestCase):
    def _score(self, text):
        for candidate in main.CANDIDATES:
            if candidate["text"] == text:
                return main.score_candidate(candidate)
        raise AssertionError(f"not a candidate: {text!r}")

    def test_winner_is_the_highest_scored_candidate(self):
        ranking = main.rank_candidates()
        winner, scores = main.select_winner()
        self.assertIs(ranking[0][0], winner)
        self.assertEqual(ranking[0][1]["total"], scores["total"])
        for _candidate, other_scores in ranking[1:]:
            self.assertGreaterEqual(scores["total"], other_scores["total"])

    def test_rubric_prefers_strong_label_over_weak_line(self):
        strong = self._score(
            "WARNING: This human will say 'I'm fine' while visibly on fire. "
            "Believe the fire, not the human."
        )
        weak = self._score(
            "Humans are funny and sometimes they do silly things lol"
        )
        self.assertGreater(strong["total"], weak["total"])
        self.assertGreater(strong["label_fit"], weak["label_fit"])
        self.assertGreater(strong["truth"], weak["truth"])

    def test_rubric_prefers_recognised_truth_over_random_absurdity(self):
        strong = self._score(
            "WARNING: This human will say 'I'm fine' while visibly on fire. "
            "Believe the fire, not the human."
        )
        absurd = self._score(
            "WARNING: Do not feed the human after midnight or it will turn "
            "into a giraffe."
        )
        self.assertGreater(strong["total"], absurd["total"])
        self.assertGreater(strong["truth"], absurd["truth"])

    def test_late_turn_rewards_a_punch_at_the_end(self):
        early = main.score_late_turn(
            "Believe the fire, not the human. WARNING: This human is fine.",
            "Believe the fire, not the human.",
        )
        late = main.score_late_turn(
            "WARNING: This human will say 'I'm fine' while visibly on fire. "
            "Believe the fire, not the human.",
            "Believe the fire, not the human.",
        )
        self.assertGreater(late, early)

    def test_every_candidate_punch_is_the_tail_of_its_line(self):
        for candidate in main.CANDIDATES:
            with self.subTest(candidate=candidate["text"][:40]):
                self.assertTrue(candidate["text"].endswith(candidate["punch"]))

    def test_winner_scores_above_80_out_of_100(self):
        _winner, scores = main.select_winner()
        self.assertGreaterEqual(scores["total"], 80)

    def test_winner_scores_at_top_on_label_fit_and_late_turn(self):
        _winner, scores = main.select_winner()
        self.assertEqual(scores["label_fit"], 20)
        self.assertGreaterEqual(scores["late_turn"], 20)

    def test_winner_punch_is_a_complete_final_sentence(self):
        winner, _scores = main.select_winner()
        punch = next(
            c["punch"] for c in main.CANDIDATES if c["text"] == winner["text"]
        )
        self.assertTrue(punch[0].isupper())
        self.assertTrue(winner["text"].endswith(punch))
        self.assertIn(". ", winner["text"][: winner["text"].index(punch)])

    def test_meta_line_scores_for_ignoring_warnings(self):
        meta = self._score(
            "WARNING: This human will read every warning label except the one "
            "that applies to it."
        )
        self.assertGreaterEqual(meta["truth"], 12)

    def test_cli_prints_a_score_breakdown_for_the_winner(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = dict(os.environ, ENTRY_OUTPUT=os.path.join(tmpdir, "entry.txt"))
            result = subprocess.run(
                [sys.executable, "main.py"], cwd=WORKDIR,
                env=env, capture_output=True, text=True, check=True,
            )
            self.assertIn("breakdown:", result.stdout)
            self.assertIn("label_fit=", result.stdout)
            self.assertIn("late_turn=", result.stdout)


if __name__ == "__main__":
    unittest.main()
