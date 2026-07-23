"""Character creation UI mappings."""
import io
import unittest
from contextlib import redirect_stdout

from DasSpiel.engine.game_state import GameState
from DasSpiel.systems.controller import (
    ATTRIBUTE_LABELS, ATTRIBUTE_OPTIONS, parse_attribute_choice,
)
from DasSpiel.ui.display import show_character_status


class TestCharacterCreationAttributes(unittest.TestCase):
    def test_all_attribute_labels_are_chinese(self):
        self.assertEqual(
            ATTRIBUTE_OPTIONS,
            (
                ("STR", "战技"), ("DEX", "敏捷"), ("CON", "体质"),
                ("INT", "智力"), ("WIS", "感知"), ("CHA", "魅力"),
            ),
        )
        self.assertEqual(ATTRIBUTE_LABELS["CHA"], "魅力")

    def test_numeric_choices_map_to_internal_attributes(self):
        expected = ["STR", "DEX", "CON", "INT", "WIS", "CHA"]
        self.assertEqual(
            [parse_attribute_choice(str(i)) for i in range(1, 7)],
            expected,
        )

    def test_invalid_attribute_choices_are_rejected(self):
        for value in ("", "0", "7", "战技", "STR", "1 2", "-1"):
            self.assertIsNone(parse_attribute_choice(value))

    def test_character_status_uses_chinese_attribute_labels(self):
        state = GameState()
        state.new_game("Test", 20, "human")
        output = io.StringIO()
        with redirect_stdout(output):
            show_character_status(state, full=True)
        text = output.getvalue()
        for label in ("战技", "敏捷", "体质", "智力", "感知", "魅力"):
            self.assertIn(label, text)
        self.assertNotIn("STR:", text)
        self.assertNotIn("力量", text)


if __name__ == "__main__":
    unittest.main()
