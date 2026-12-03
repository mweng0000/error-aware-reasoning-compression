import unittest

from discover_event_checkpoints import CONTEXTUAL_AUDIT, _find_event


class EventCheckpointDiscoveryTests(unittest.TestCase):
    def test_contextual_gate_has_only_defensible_saved_candidates(self):
        accepted = {problem_id for problem_id, (eligible, _) in CONTEXTUAL_AUDIT.items() if eligible}
        self.assertEqual(len(accepted), 9)
        self.assertIn("test/algebra/892.json", accepted)
        self.assertNotIn("test/algebra/1787.json", accepted)

    def test_substantive_same_span_correction_is_detected(self):
        trace = (
            "Start from $2x+4=14$.\n"
            "We have $x+2=7$.\n"
            "Thus $x=4$. Actually, subtracting 2 gives $x=5$.\n"
            "Next substitute $x=5$ into $y=2x+1$.\n"
        )
        event = _find_event("Solve for $x$ and $y$.", trace, 1, 1)
        self.assertIsNotNone(event)
        self.assertIn("Actually", event["event_text"])
        self.assertEqual(event["checkpoint_text"], trace[:event["cutoff_character"]])

    def test_method_choice_is_not_an_error_event(self):
        trace = (
            "We know $a^2+b^2=c^2$.\n"
            "Actually, I can use algebra or geometry; I will use algebra.\n"
            "Next compute $c^2=25$.\n"
        )
        self.assertIsNone(_find_event("Find $c$.", trace, 1, 1))


if __name__ == "__main__":
    unittest.main()
