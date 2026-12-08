import unittest

from card_selection import DECK, Phase, Selection, SelectionError, advance_selection


class SelectionFlowTests(unittest.TestCase):
    def setUp(self):
        self.cards = ("6 ♠", "7 ♥", "8 ♦", "9 ♣", "10 ♠")

    def test_truth_choice_declares_the_real_card(self):
        state = advance_selection(Selection(), self.cards, "select", 1)
        self.assertEqual(state.phase, Phase.INTENT)
        state = advance_selection(state, self.cards, "truth")
        self.assertEqual(state.phase, Phase.REVIEW)
        self.assertEqual(state.intent, "truth")
        move = advance_selection(state, self.cards, "confirm").confirmed
        self.assertEqual(move.real_card, "7 ♥")
        self.assertEqual(move.declared_card, "7 ♥")
        self.assertTrue(move.is_truth)

    def test_bluff_requires_a_different_declared_card(self):
        state = advance_selection(Selection(), self.cards, "select", 1)
        state = advance_selection(state, self.cards, "bluff")
        self.assertEqual(state.phase, Phase.DECLARE)
        different = DECK.index("A ♣")
        state = advance_selection(state, self.cards, "claim", different)
        self.assertEqual(state.phase, Phase.REVIEW)
        move = advance_selection(state, self.cards, "confirm").confirmed
        self.assertEqual(move.real_card, "7 ♥")
        self.assertEqual(move.declared_card, "A ♣")
        self.assertFalse(move.is_truth)

    def test_bluff_cannot_declare_the_real_card(self):
        state = advance_selection(Selection(), self.cards, "select", 1)
        state = advance_selection(state, self.cards, "bluff")
        with self.assertRaises(SelectionError):
            advance_selection(state, self.cards, "claim", DECK.index("7 ♥"))

    def test_truth_and_bluff_are_explicit_separate_choices(self):
        state = advance_selection(Selection(), self.cards, "select", 0)
        with self.assertRaises(SelectionError):
            advance_selection(state, self.cards, "confirm")
        with self.assertRaises(SelectionError):
            advance_selection(state, self.cards, "claim", DECK.index("A ♣"))

    def test_back_from_bluff_card_selection_returns_to_intent(self):
        state = advance_selection(Selection(), self.cards, "select", 2)
        state = advance_selection(state, self.cards, "bluff")
        state = advance_selection(state, self.cards, "change_claim")
        self.assertEqual(state.phase, Phase.INTENT)
        self.assertIsNone(state.intent)
        state = advance_selection(state, self.cards, "truth")
        self.assertEqual(state.phase, Phase.REVIEW)
        self.assertEqual(state.confirmed, None)

    def test_change_real_card_clears_previous_choices(self):
        state = advance_selection(Selection(), self.cards, "select", 2)
        state = advance_selection(state, self.cards, "bluff")
        state = advance_selection(state, self.cards, "claim", DECK.index("A ♣"))
        state = advance_selection(state, self.cards, "change_real")
        self.assertEqual(state, Selection())

    def test_bluff_must_remain_different_at_confirmation(self):
        state = Selection(phase=Phase.REVIEW, real_index=0,
                          declared_index=DECK.index("6 ♠"), intent="bluff")
        with self.assertRaises(SelectionError):
            advance_selection(state, self.cards, "confirm")


if __name__ == "__main__":
    unittest.main()
