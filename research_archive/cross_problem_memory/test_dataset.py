"""Verification and isolation checks for the frozen pilot cohort."""
from __future__ import annotations

import itertools
import json
import math
import unittest
from fractions import Fraction

from .build_dataset import HERE, FAMILIES, make, rows


class DatasetTests(unittest.TestCase):
    def test_frozen_files_and_partition(self):
        calibration, evaluation = rows()
        self.assertEqual(calibration, json.loads((HERE / "calibration.json").read_text(encoding="utf-8")))
        self.assertEqual(evaluation, json.loads((HERE / "evaluation.json").read_text(encoding="utf-8")))
        self.assertEqual((len(calibration), len(evaluation)), (24, 40))
        self.assertFalse({r["id"] for r in calibration} & {r["id"] for r in evaluation})
        self.assertFalse({r["question"] for r in calibration} & {r["question"] for r in evaluation})
        for family in FAMILIES:
            self.assertEqual(sum(r["family"] == family for r in calibration), 3)
            self.assertEqual(sum(r["family"] == family for r in evaluation), 5)

    def test_all_exact_answers(self):
        for split in rows():
            for row in split:
                _, answer, independent = make(row["family"], tuple(row["parameters"]))
                self.assertEqual(answer, independent)
                self.assertEqual(answer, Fraction(row["answer"]))

    def test_circular_count_by_enumeration(self):
        enumerated = {}
        for n in (6, 7, 8):
            count = 0
            # Fix person zero to remove rotational duplicates.
            for seating in itertools.permutations(range(1, n)):
                positions = {person: (seating.index(person) + 1) % n for person in (1, 2)}
                occupied = {0, *positions.values()}
                if any({i % n, (i+1) % n, (i+2) % n} == occupied for i in range(n)):
                    count += 1
            self.assertEqual(count, make("circular_block", (n,))[1])
            enumerated[n] = count
        # Inserting a new named person into an arrangement leaves the three-person
        # block intact in exactly old_n-2 exterior gaps when going from old_n to old_n+1.
        count = enumerated[8]
        for n in range(9, 14):
            count *= n - 3
            self.assertEqual(count, make("circular_block", (n,))[1])

    def test_conditional_urn_by_ordered_draws(self):
        for red, blue in FAMILIES["conditional_urn"]["parameters"]:
            colors = [1] * red + [0] * blue
            eligible = successes = 0
            for i in range(len(colors)):
                for j in range(len(colors)):
                    if i == j:
                        continue
                    if colors[i] or colors[j]:
                        eligible += 1
                        successes += colors[i] and colors[j]
            self.assertEqual(Fraction(successes, eligible), make("conditional_urn", (red, blue))[1])

    def test_no_answer_repetition_in_evaluation_family(self):
        evaluation = rows()[1]
        for family in FAMILIES:
            answers = [r["answer"] for r in evaluation if r["family"] == family]
            self.assertEqual(len(answers), len(set(answers)))


if __name__ == "__main__":
    unittest.main()
